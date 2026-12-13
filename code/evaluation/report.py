"""Writes evaluation/evaluation.md: summary, failure taxonomy, consensus and judge stats, one verdict per case."""
import collections
import json

from evaluation.checks import sub_verdicts, verdict


def _steps(trace):
    tools = [c.get("tool") for c in trace.get("tool_calls", [])]
    if tools:
        return " → ".join(dict.fromkeys(tools))
    return trace.get("mode", "unknown") + " pipeline"


def write_report(path, store, ids, ours, results, judge, taxonomy, trace_dir):
    traces = {}
    for cid in ids:
        p = trace_dir / f"{cid}.json"
        traces[cid] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    final = {}
    for cid in ids:
        v = verdict(results[cid])
        j = (judge.get(cid) or {}).get("overall")
        if j == "FAIL" and v == "PASS":
            v = "WARN"  # the judge can downgrade but never fail a plan the deterministic checks pass
        final[cid] = v
    counts = collections.Counter(final.values())
    modes = collections.Counter(t.get("mode", "?") for t in traces.values())
    cons = [t.get("consensus") for t in traces.values() if t.get("consensus")]
    disagree = sum(1 for c in cons if c.get("agreed") is False)
    fallback = sum(1 for c in cons if c.get("resolution") == "solver_fallback")
    lines = ["# Evaluation report", "",
             f"Cases evaluated: {len(ids)}. Verdicts: " + ", ".join(f"{k} {counts.get(k, 0)}" for k in ("PASS", "WARN", "FAIL")) + ".",
             f"Run modes: {dict(modes)}.", "",
             "Layer 1 (deterministic, every case) re-runs the planner's validator, recomputes every metric from the store, "
             "checks that every citation exists, is dated on or before `as_of` and was returned by a tool in that case's trace, "
             "checks budget reconciliation, test-feasibility arithmetic, grounding of numbers quoted in the rationale, compliance "
             "verdicts for conditional sign-offs, and that requested outputs (tests, creative details) are present. "
             "Layer 3 (LLM judge) grades Evidence, Reasoning and Decision; it can downgrade a PASS to WARN but cannot overturn a "
             "deterministic FAIL.", "",
             "## Consensus between the agent and the deterministic solver", ""]
    if cons:
        lines += [f"- Cases with a consensus check: {len(cons)}; agent and solver disagreed on money in {disagree} "
                  f"({100 * disagree / len(cons):.1f}%); solver fallback used in {fallback}."]
    else:
        lines += ["- No agent traces in this run (solver mode): the plan is the solver's by construction."]
    if judge.get("_summary"):
        lines += ["", "## Judge calibration", "", judge["_summary"]]
    elif not judge:
        lines += ["", "Layer 3 was not run for this report (`--judge` not set); verdicts below are from the deterministic layer."]
    lines += ["", "## Failure-mode taxonomy (layer 1 findings, ids and numbers masked)", ""]
    if taxonomy:
        lines += [f"- {c} × {k}" for k, c in taxonomy.most_common(20)]
    else:
        lines += ["- none"]
    lines += ["", "## Per-case verdicts", "",
              "| case_id | verdict | Evidence | Reasoning | Decision | reason | key steps |", "|---|---|---|---|---|---|---|"]
    for cid in ids:
        f = results[cid]
        sv = sub_verdicts(f)
        jd = judge.get(cid) or {}
        for d in sv:
            if jd.get(d) == "FAIL" and sv[d] == "PASS":
                sv[d] = "WARN"
        reason = "; ".join(m for _, s, m in f if s != "PASS")[:300] or jd.get("reason", "") or "All deterministic checks pass."
        if jd.get("ask_coverage") is not None:
            reason += f" (judge: {100 * jd['ask_coverage']:.0f}% of the question's asks answered)"
        row = ours.get(cid, {})
        n_alloc = len(json.loads(row["allocations_json"])) if row else 0
        steps = f"{_steps(traces[cid])}; {n_alloc} allocation(s), unallocated {row.get('unallocated_budget_usd', '?')}"
        lines.append(f"| {cid} | {final[cid]} | {sv['Evidence']} | {sv['Reasoning']} | {sv['Decision']} | "
                     f"{reason.replace('|', '/')} | {steps.replace('|', '/')} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
