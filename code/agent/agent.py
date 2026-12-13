"""Plan assembly. `solver_plan` is the deterministic plan (also the consensus baseline and the fallback);
the LLM tool loop lives in loop.py and returns the same plan shape."""
from .finalize import analyzed_comparisons, draft_keep_rec, draft_test, draft_video_rec, fallback_rationale, required_refs
from .intent_rules import read_asks
from .limits import limit_in_force
from .metrics import candidate_metrics
from .planner import norm_intent, solve, validate


def solver_plan(view, intent=None, compliance=None):
    intent = norm_intent(intent)
    metrics = candidate_metrics(view, intent)
    allocs, unalloc, ranked, excluded = solve(view, metrics, intent, compliance)
    violations = validate(view, metrics, allocs, intent, compliance)
    assert not violations, violations  # the solver must always satisfy its own validator
    comps = analyzed_comparisons(view, metrics)
    asks = read_asks(view, [limit_in_force(view, a["scope"]["scope_id"], a["ad_variant_id"]) for a in allocs])
    test = draft_test(view, allocs, asks, metrics) if asks["proposed_test"] else None
    rec = draft_video_rec(view, metrics, allocs) if asks["video_edit"] else None
    rec = rec or (draft_keep_rec(view, allocs, compliance) if asks["keep"] else None)
    comps += [test] if test else []
    return {
        "case_id": view.case_id,
        "allocations": allocs,
        "unallocated_budget_usd": unalloc,
        "decision_metrics": metrics,
        "creative_recommendations": [rec] if rec else [],
        "comparisons": comps,
        "evidence_refs": required_refs(view, metrics, allocs, comps,
                                       [{"source_id": rec["source_id"], "detail": rec.get("reason") or rec["proposed_change"]}] if rec else []),
        "rationale": fallback_rationale(view, metrics, allocs, unalloc, excluded),
        "_trace": {"mode": "solver", "intent": intent, "excluded": {f"{a}@{s}": w for (a, s), w in excluded.items()},
                   "ranked": [f"{m['ad_variant_id']}@{m['scope']['scope_id']}" for m in ranked],
                   "validator": violations, "retrieved_ids": sorted(view.seen)},
    }
