"""The agent loop: Claude tool use -> record_intent / evidence / compliance -> submit_plan -> consensus with the
deterministic solver -> validator -> finalizer. Money only ever comes out of planner.solve()/validate()."""
import copy
import json
from pathlib import Path

from . import llm
from .agent import solver_plan
from .contract import clean
from .intent_rules import diff as intent_diff, read_intent
from .finalize import analyzed_comparisons, draft_keep_rec, draft_test, draft_video_rec, fallback_rationale, required_refs
from .intent_rules import read_asks
from .limits import limit_in_force
from .metrics import candidate_metrics
from .planner import solve, validate
from .tools import TOOLS, Ctx, run_tool

SYSTEM = (Path(__file__).parent / "prompts" / "system.md").read_text(encoding="utf-8")
MAX_TURNS = 14


def _tools_cached():
    t = copy.deepcopy(TOOLS)
    t[-1]["cache_control"] = {"type": "ephemeral"}
    return t


def _with_cache_point(messages):
    """Mark the newest user turn as a cache breakpoint so every earlier turn is read from the prompt cache."""
    msgs = copy.deepcopy(messages)
    last = msgs[-1]
    if isinstance(last["content"], str):
        last["content"] = [{"type": "text", "text": last["content"]}]
    last["content"][-1]["cache_control"] = {"type": "ephemeral"}
    return msgs


def _key(allocs):
    return sorted((a["ad_variant_id"], (a.get("scope") or {}).get("scope_id", a.get("scope_id")), round(float(a["allocation_usd"]), 2))
                  for a in allocs)


def _as_alloc(p):
    return {"ad_variant_id": p["ad_variant_id"], "scope": {"scope_id": p.get("scope_id") or (p.get("scope") or {}).get("scope_id")},
            "allocation_usd": int(p["allocation_usd"]) if float(p["allocation_usd"]).is_integer() else p["allocation_usd"]}


def _strs(x):
    return [str(i) for i in x] if isinstance(x, list) else ([str(x)] if x else [])


def _sanitize_comparisons(view, comps, rollout, metrics):
    """Keep model comparisons that reference real tests; recompute money fields from the final rollout."""
    visible = view.ab_tests_for([d for m in metrics for d in m["_deliveries"]])
    out, covered = [], set()
    for c in comps or []:
        if not isinstance(c, dict):
            continue
        c = dict(c)
        for f in ("arms", "varied", "held_fixed"):
            c[f] = _strs(c.get(f))
        if c.get("status") == "analyzed":
            cid = c.get("comparison_id")
            if cid not in visible:
                continue
            c["arms"] = sorted({r["arm_id"] for r in visible[cid]})
            covered.add(cid)
        else:
            c["status"] = "proposed"
            c["comparison_id"] = None
            if c.get("estimated_cost_usd") is not None:
                c["available_for_test_usd"] = round(float(view.req["budget_usd"]) - rollout, 2)
                c["fits_budget"] = float(c["estimated_cost_usd"]) <= c["available_for_test_usd"] + 1e-9
        out.append(c)
    det = [c for c in analyzed_comparisons(view, metrics) if c["comparison_id"] not in covered]
    return det + out


def _finalize(ctx, sub, allocs, consensus):
    view = ctx.view
    metrics = candidate_metrics(view, ctx.intent)
    _, _, _, excluded = solve(view, metrics, ctx.intent, ctx.compliance)  # attaches projections to metric rows
    rollout = sum(a["allocation_usd"] for a in allocs)
    comps = _sanitize_comparisons(view, sub.get("comparisons"), rollout, metrics)
    model_refs = [r for r in (sub.get("evidence_refs") or []) if isinstance(r, dict) and r.get("source_id") in view.seen]
    dropped = [r.get("source_id") for r in (sub.get("evidence_refs") or []) if isinstance(r, dict) and r.get("source_id") not in view.seen]
    refs = required_refs(view, metrics, allocs, comps)
    detail = {r["source_id"]: r["detail"] for r in model_refs}
    refs = [{"source_id": r["source_id"], "detail": detail.pop(r["source_id"], r["detail"])} for r in refs]
    refs += [{"source_id": k, "detail": v} for k, v in detail.items()]
    crs = [c for c in (sub.get("creative_recommendations") or []) if isinstance(c, dict)]
    # Backfill a requested output the model left out, from the deterministic drafts (logged in the trace).
    asks = read_asks(view, [limit_in_force(view, a["scope"]["scope_id"], a["ad_variant_id"]) for a in allocs])
    req_out = set(ctx.required_outputs or [])
    asks["proposed_test"] |= bool(req_out & {"proposed_test", "test_pricing", "test_deadline"})
    asks["video_edit"] |= "timestamp" in req_out
    asks["keep"] |= bool(req_out & {"image_detail", "copy_line", "creative_recommendation"})
    backfilled = []
    if asks["proposed_test"] and not any(c.get("status") == "proposed" for c in comps):
        t = draft_test(view, allocs, asks, metrics)
        if t:
            comps.append(t)
            backfilled.append("proposed_test")
    if asks["video_edit"] and not crs:
        r = draft_video_rec(view, metrics, allocs)
        if r:
            crs.append(r)
            backfilled.append("video_rec")
    if asks["keep"] and not crs:
        r = draft_keep_rec(view, allocs, ctx.compliance)
        if r:
            crs.append(r)
            backfilled.append("keep_rec")
    for c in crs:
        if c.get("source_id") and c["source_id"] not in view.seen:
            c.pop("source_id")
    rationale = (sub.get("rationale") or "").strip() or fallback_rationale(view, metrics, allocs, float(view.req["budget_usd"]) - rollout, excluded)
    return {
        "case_id": view.case_id, "allocations": allocs,
        "unallocated_budget_usd": round(float(view.req["budget_usd"] or 0) - rollout, 2),
        "decision_metrics": metrics, "creative_recommendations": crs, "comparisons": comps,
        "evidence_refs": refs, "rationale": rationale,
        "_trace": {"mode": "agent", "intent": ctx.intent, "required_outputs": ctx.required_outputs,
                   "excluded": {f"{a}@{s}": w for (a, s), w in excluded.items()},
                   "compliance": {f"{a}@{s}": v for (a, s), v in ctx.compliance.items()},
                   "rules_intent_diff": intent_diff(
                       ctx.intent, read_intent(view)),
                   "consensus": consensus, "validator": validate(view, metrics, allocs, ctx.intent, ctx.compliance),
                   "dropped_unretrieved_refs": dropped, "backfilled": backfilled, "tool_calls": ctx.calls, "retrieved_ids": sorted(view.seen)},
    }


_DATES = {}


def _findings(plan, view):
    """Layer-1 evaluator checks on a draft plan (the same checks the evaluator runs after the run)."""
    from evaluation.checks import Dates, check_case  # local import: the evaluator depends on the agent, not the reverse
    from .contract import to_row
    if "d" not in _DATES:
        _DATES["d"] = Dates(view.s)
    found = check_case(view.s, _DATES["d"], to_row(plan), plan["_trace"])
    return [f"[{sev}] {msg}" for _, sev, msg in found if "candidate pairs not reported" not in msg]


def _accept(ctx, sub, allocs, consensus):
    """Finalize; the first time the draft has evaluator findings, send them back once for a repair turn."""
    plan = _finalize(ctx, sub, allocs, consensus)
    found = _findings(plan, ctx.view)
    if found and not ctx.repair:
        ctx.repair = {"before": found}
        return None, ("Evaluator findings on your draft plan (same checks the grader-side evaluator runs): " + json.dumps(found[:12]) +
                      " Fix what you can (comparisons, creative recommendations, citations, numbers in the text) and call submit_plan "
                      "again with the same allocations.")
    if ctx.repair:
        ctx.repair.setdefault("after", found)
    plan["_trace"]["repair"] = ctx.repair
    return plan, None


def _review(ctx, sub, attempt):
    """Consensus check. Returns (plan | None, feedback)."""
    view = ctx.view
    metrics = candidate_metrics(view, ctx.intent)
    s_allocs, _, _, _ = solve(view, metrics, ctx.intent, ctx.compliance)
    try:
        p_allocs = [_as_alloc(p) for p in sub.get("proposed_allocations") or []]
    except (KeyError, TypeError, ValueError) as e:
        return None, f"proposed_allocations malformed ({e}); resubmit."
    v = validate(view, metrics, p_allocs, ctx.intent, ctx.compliance)
    gaps = intent_diff(ctx.intent, read_intent(view))
    if attempt == 1 and gaps:
        return None, (f"Before finalizing: an independent pattern reader found constraints your recorded intent lacks or states "
                      f"differently: {json.dumps(gaps)}. Verify them against the question and records; record them with "
                      f"record_intent if they apply (then resubmit), or resubmit unchanged with justification_if_different "
                      f"explaining why they do not apply.")
    if _key(p_allocs) == _key(s_allocs):
        return _accept(ctx, sub, s_allocs, {"agreed": True, "attempt": attempt})
    solver_txt = json.dumps([[a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]] for a in s_allocs])
    if attempt >= 2 and not v and (sub.get("justification_if_different") or "").strip():
        return _accept(ctx, sub, p_allocs, {"agreed": False, "resolution": "agent_justified", "solver": solver_txt,
                                            "justification": sub["justification_if_different"], "attempt": attempt})
    if attempt >= 3 + bool(ctx.repair):
        plan = _finalize(ctx, sub, s_allocs, {"agreed": False, "resolution": "solver_fallback", "solver": solver_txt,
                                              "agent_violations": v, "attempt": attempt})
        plan["_trace"]["repair"] = ctx.repair
        return plan, None
    return None, (f"Consensus check failed. Solver under your recorded intent and compliance verdicts: {solver_txt}. "
                  f"Yours: {json.dumps([[a['ad_variant_id'], a['scope']['scope_id'], a['allocation_usd']] for a in p_allocs])}. "
                  f"Validator on yours: {v or 'passes'}. If a constraint is missing, call record_intent (or check_compliance) and "
                  f"resubmit with the solver's allocations; if you are certain, resubmit the same allocations with "
                  f"justification_if_different. A plan that fails the validator is replaced by the solver plan.")


def agent_plan(view, model=None, escalated=False):
    model = model or llm.AGENT_MODEL
    ctx = Ctx(view)
    overview = run_tool(ctx, "get_case_overview", {})
    system = [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]
    messages = [{"role": "user", "content": "Plan this request. The case overview from get_case_overview:\n" + overview}]
    turns, attempt = [], 0
    for _ in range(MAX_TURNS):
        resp = llm.call("agent", view.case_id, model=model, max_tokens=6000, system=system, tools=_tools_cached(),
                        messages=_with_cache_point(messages))
        messages.append({"role": "assistant", "content": resp["content"]})
        turns.append({"text": llm.text_of(resp)[:1500], "tools": [b["name"] for b in resp["content"] if b.get("type") == "tool_use"],
                      "usage": resp.get("usage")})
        uses = [b for b in resp["content"] if b.get("type") == "tool_use"]
        if not uses:
            messages.append({"role": "user", "content": "Finish by calling submit_plan."})
            continue
        results = []
        for u in uses:
            if u["name"] == "submit_plan":
                attempt += 1
                plan, feedback = _review(ctx, u["input"], attempt)
                ctx.calls.append({"tool": "submit_plan", "args": {"proposed_allocations": u["input"].get("proposed_allocations")},
                                  "returned_ids": [], "accepted": plan is not None})
                if plan:
                    plan["_trace"].update({"model": model, "turns": turns, "escalated": escalated})
                    return plan
                results.append({"type": "tool_result", "tool_use_id": u["id"], "content": feedback, "is_error": True})
            else:
                results.append({"type": "tool_result", "tool_use_id": u["id"], "content": run_tool(ctx, u["name"], u["input"])})
        messages.append({"role": "user", "content": results})
    if not escalated and model != llm.ESCALATION_MODEL:
        return agent_plan(view, llm.ESCALATION_MODEL, escalated=True)
    plan = solver_plan(view, ctx.intent, ctx.compliance)
    plan["_trace"].update({"mode": "agent_fallback", "model": model, "turns": turns, "tool_calls": ctx.calls,
                           "consensus": {"agreed": False, "resolution": "solver_fallback_no_submission"},
                           "compliance": {f"{a}@{s}": v for (a, s), v in ctx.compliance.items()}})
    return plan


def debug_dump(plan):
    return json.dumps(clean(plan), ensure_ascii=False, indent=1)
