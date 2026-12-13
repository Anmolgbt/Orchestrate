"""Layer 1: deterministic checks on one generated plan, using the same functions as the agent's validator.

Each check returns (dimension, severity, message). Severity FAIL breaks the plan; WARN flags a weakness.
Dimensions follow the problem statement: Evidence, Reasoning, Decision.
"""
import json
import re

from agent.finalize import arm_diff
from agent.intent_rules import read_intent, read_packages
from agent.limits import has_creative_conditions, limit_in_force
from agent.media import duration_ms, kind
from agent.metrics import candidate_metrics
from agent.planner import norm_intent, package_subsets, validate
from agent.store import DATA_DIR

CREDIT = re.compile(r"credit(?:ed)? (?:to|the)|can be credited|caused|drove the (?:lift|gain)", re.I)
NO_CREDIT = re.compile(r"whole ads?|more than one|cannot be credited|no single element|not isolated|clean rerun", re.I)
STAMP = re.compile(r"(\d{2}):(\d{2}(?:\.\d)?)\s*[–-]\s*(\d{2}):(\d{2}(?:\.\d)?)")

ASKS_TEST = re.compile(r"\b(test|A/B|comparison|experiment|arm)\b", re.I)
ASKS_CREATIVE = re.compile(r"\b(timestamp|image detail|line of copy|creative brief|new creative|idea from the peer|"
                           r"opening|edit|keep visible|crop|cut)\b", re.I)


class Dates:
    """Publication/effective date of every citable record, for cutoff checks."""

    def __init__(self, store):
        t = store.t
        self.d = {}
        for r in t["delivery_report"]:
            self.d[r["delivery_id"]] = r["delivery_date"]
        for r in t["outcome_reports"] + t["secondary_reports"]:
            self.d[r["report_id"]] = r["reported_on"]
        for r in t["ad_limits"]:
            self.d[r["limit_id"]] = max(r["effective_on"], r["reported_on"])
        for r in t["ab_tests"]:
            self.d[r["comparison_id"]] = max(self.d.get(r["comparison_id"], ""), r["reported_on"])
        for r in t["video_segment_metrics"]:
            self.d[r["segment_report_id"]] = r["reported_on"]
        self.static = set(store.scope) | set(store.ad) | set(store.requests)


def numbers_in(text):
    return {float(x.replace(",", "")) for x in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text or "")}


def known_numbers(view, plan_cells, metrics, trace):
    """Numbers a rationale may quote: anything in the plan's cells, recomputed metrics, request fields, and
    derived per-100/percentage-point figures. Model-quoted numbers outside this set are ungrounded."""
    nums = set()
    blob = json.dumps([plan_cells[k] for k in plan_cells if k != "rationale"], default=str)
    blob += json.dumps(trace.get("tool_outputs", []), default=str)
    nums |= numbers_in(blob)
    for k in ("budget_usd", "outcome_value_usd", "incentive_cost_usd", "secondary_limit_pct"):
        if view.req.get(k) is not None:
            nums.add(float(view.req[k]))
    nums |= numbers_in(view.req["question"]) | numbers_in(view.req["as_of"]) | numbers_in(view.req["decision_deadline"])
    for m in metrics:
        for v in (m["spend_usd"], m["qualifying_outcomes"], m["primary"]["value"], m["secondary"]["value"],
                  m.get("_num"), m.get("_den")):
            if v is not None:
                nums.add(round(float(v), 2))
        if m["secondary"]["value"] is not None:
            nums.add(round(abs(m["secondary"]["value"] - m["secondary"]["limit"]), 2))
        if m["qualifying_outcomes"] and m["spend_usd"]:
            nums.add(round(100 * m["qualifying_outcomes"] / m["spend_usd"], 2))
    nums |= {float(i) for i in range(0, 32)}  # small counts, days and ordinals are not treated as claims
    return nums


def check_case(store, dates, row, trace):
    view = store.view(row["case_id"])
    out = []
    add = lambda dim, sev, msg: out.append((dim, sev, msg))
    cells = {k: (json.loads(row[k]) if k.endswith("_json") else row[k]) for k in row}
    allocs, mets_out = cells["allocations_json"], cells["decision_metrics_json"]
    intent = trace.get("intent") or read_intent(view)  # no trace: use the pattern reader's intent, as solver mode does
    compliance = {tuple(k.split("@")): v for k, v in (trace.get("compliance") or {}).items()}
    metrics = candidate_metrics(view, intent)

    # Decision: budget reconciliation and the validator's hard rules
    total = sum(a.get("allocation_usd", 0) for a in allocs)
    budget = float(view.req["budget_usd"] or 0)
    if abs(budget - total - float(row["unallocated_budget_usd"])) > 0.005:
        add("Decision", "FAIL", f"unallocated {row['unallocated_budget_usd']} != budget {budget:g} - allocations {total:g}")
    for v in validate(view, metrics, allocs, intent, compliance):
        add("Decision", "FAIL", "validator: " + v)
    for a in allocs:
        lim = limit_in_force(view, a["scope"]["scope_id"], a["ad_variant_id"])
        key = (a["ad_variant_id"], a["scope"]["scope_id"])
        if has_creative_conditions(lim) and key not in compliance:
            add("Decision", "WARN", f"{key[0]}@{key[1]}: conditional sign-off {lim['limit_id']} funded without a compliance verdict")

    # Reasoning: metrics recompute from the store
    rec = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in metrics}
    for m in mets_out:
        k = (m.get("ad_variant_id"), (m.get("scope") or {}).get("scope_id"))
        r = rec.get(k)
        if r is None:
            add("Reasoning", "FAIL", f"{k}: metric row for a pair that is not a candidate at the cutoff")
            continue
        for side in ("primary", "secondary"):
            a, b = m[side], r[side]
            if a.get("status") != b["status"] or (a.get("value") is None) != (b["value"] is None) or (
                    b["value"] is not None and abs(a["value"] - b["value"]) > 0.006):
                add("Reasoning", "FAIL", f"{k} {side}: reported {a.get('value')}/{a.get('status')}, recomputed {b['value']}/{b['status']}")
        if m["secondary"].get("meets_limit") != r["secondary"]["meets_limit"]:
            add("Reasoning", "FAIL", f"{k}: meets_limit mismatch")
    missing = set(rec) - {(m.get("ad_variant_id"), (m.get("scope") or {}).get("scope_id")) for m in mets_out}
    if missing:
        add("Reasoning", "WARN", f"{len(missing)} candidate pairs not reported in decision_metrics_json")

    # Reasoning: numbers quoted in rationale/findings must be grounded
    known = known_numbers(view, cells, metrics, trace)
    texts = [row["rationale"]] + [c.get("finding", "") + " " + c.get("decision_rule", "") for c in cells["comparisons_json"]]
    loose = sorted({n for t in texts for n in numbers_in(t) if not any(abs(n - k) < 0.011 for k in known)})
    if loose:
        add("Reasoning", "WARN", f"ungrounded numbers in rationale/findings: {loose[:6]}")
    for c in cells["comparisons_json"]:
        if c.get("status") == "proposed" and not c.get("decision_rule"):
            add("Reasoning", "WARN", "proposed comparison without a decision_rule")
        if c.get("status") == "proposed" and "estimated_cost_usd" in c and c.get("available_for_test_usd") is not None:
            if abs(c["available_for_test_usd"] - (budget - total)) > 0.005:
                add("Reasoning", "FAIL", "available_for_test_usd != budget - rollout")
            if c.get("fits_budget") is not None and c["fits_budget"] != (c["estimated_cost_usd"] <= c["available_for_test_usd"] + 1e-9):
                add("Reasoning", "FAIL", "fits_budget inconsistent with estimated cost and available money")

    # Reasoning: an analyzed comparison may credit one element only if the arms differ in exactly one thing
    for c in cells["comparisons_json"]:
        cid = c.get("comparison_id")
        if c.get("status") == "analyzed" and cid in store.ab_by_id:
            d = arm_diff(view, store.ab_by_id[cid])
            text = c.get("finding", "")
            if len(d) != 1 and CREDIT.search(text) and not NO_CREDIT.search(text):
                add("Reasoning", "FAIL", f"{cid}: credits one element but the arms differ in {[x['element'] for x in d]}")

    # Decision: fixed, non-proratable packages must be booked as one feasible combination of the signed options
    pk = read_packages(view)
    if pk:
        it = norm_intent(pk)
        ok = [m for m in metrics if m["primary"]["status"] == "confirmed" and m["secondary"]["meets_limit"]]
        feas = package_subsets(view, ok, it, budget, {x["scope_id"]: (x["max_spend_usd"] if x["max_spend_usd"] is not None else 1e18)
                                                      for x in view.eligible_scopes()})
        mine = {(a["ad_variant_id"], a["scope"]["scope_id"]): float(a["allocation_usd"]) for a in allocs}
        if allocs and not any(sp == mine for _, sp, _, _ in feas):
            add("Decision", "FAIL", "fixed packages: allocations are not one feasible combination of the signed options")
        elif feas and mine != feas[0][1]:
            add("Decision", "WARN", f"fixed packages: a feasible combination with more projected outcomes exists ({feas[0][2]})")

    # Reasoning: creative references point at real timestamps and verbatim copy
    for r in cells["creative_recommendations_json"]:
        ad = view.ad(r.get("ad_variant_id") or "") if r.get("ad_variant_id") else None
        ref = str(r.get("reference") or "")
        m = STAMP.search(ref)
        if ad and m and kind(ad) == "video":
            start = (int(m.group(1)) * 60 + float(m.group(2))) * 1000
            end = (int(m.group(3)) * 60 + float(m.group(4))) * 1000
            dur = duration_ms(DATA_DIR / ad["media_path"])
            spans = [(min(x["segment_start_ms"] for x in sg), max(x["segment_end_ms"] for x in sg))
                     for sg in (view.segments(d["delivery_id"]) for d in view.deliveries(ad_id=ad["ad_id"])) if sg]
            if end > dur + 100 or start >= end:
                add("Reasoning", "FAIL", f"{ad['ad_id']}: reference {m.group(0)} is outside the {dur / 1000:.1f}s video")
            elif spans and not any(s0 - 500 <= start and end <= s1 + 500 for s0, s1 in spans):
                add("Reasoning", "WARN", f"{ad['ad_id']}: reference {m.group(0)} lies outside every reported playback window")
        quoted = re.findall(r"[“\"]([^”\"]{12,})[”\"]", ref)
        if ad and quoted and not any(q.strip() in (ad["ad_copy"] or "") for q in quoted):
            add("Reasoning", "WARN", f"{ad['ad_id']}: quoted copy line not found verbatim in the ad copy")

    # Evidence: cutoff and retrieval of every citation
    seen = set(trace.get("retrieved_ids") or [])
    for e in cells["evidence_refs_json"]:
        sid = e.get("source_id")
        if sid in dates.static:
            pass
        elif sid not in dates.d:
            add("Evidence", "FAIL", f"cited id {sid} does not exist")
            continue
        elif dates.d[sid] > view.as_of:
            add("Evidence", "FAIL", f"cited {sid} is dated {dates.d[sid]}, after the cutoff {view.as_of}")
        if seen and sid not in seen:
            add("Evidence", "WARN", f"cited {sid} was never returned by a tool in this case")
    cited = {e.get("source_id") for e in cells["evidence_refs_json"]}
    for m in metrics:
        if any(r not in cited for r in m["_outcome_reports"] + m["_secondary_reports"]):
            add("Evidence", "WARN", f"latest reports for {m['ad_variant_id']}@{m['scope']['scope_id']} not all cited")
            break

    # Decision: requested outputs are present
    q = view.req["question"]
    if ASKS_TEST.search(q) and not cells["comparisons_json"]:
        add("Decision", "WARN", "question asks about a test/comparison but comparisons_json is empty")
    if ASKS_CREATIVE.search(q) and not cells["creative_recommendations_json"]:
        add("Decision", "WARN", "question asks about a creative detail but creative_recommendations_json is empty")
    return out


def verdict(findings):
    sev = {s for _, s, _ in findings}
    return "FAIL" if "FAIL" in sev else "WARN" if "WARN" in sev else "PASS"


def sub_verdicts(findings):
    return {d: verdict([f for f in findings if f[0] == d]) for d in ("Evidence", "Reasoning", "Decision")}


def twin_findings(store, rows, ids):
    """Near-identical questions (same campaign, >= 90% of words shared) whose wording differs in a requirement but whose
    plans fund exactly the same ads: a sign the requirement was ignored. -> {case_id: [finding]}"""
    import difflib
    from collections import defaultdict
    out = defaultdict(list)
    by_campaign = defaultdict(list)
    for cid in ids:
        if cid in rows:
            by_campaign[store.requests[cid]["campaign_id"]].append(cid)
    # scope ids differ per case, so compare (ad, amount): same ads with different amounts can both be right
    funded = lambda c: sorted((a["ad_variant_id"], a["allocation_usd"]) for a in json.loads(rows[c]["allocations_json"]))
    for group in by_campaign.values():
        for i, a in enumerate(group):
            wa = store.requests[a]["question"].split()
            for b in group[i + 1:]:
                wb = store.requests[b]["question"].split()
                sm = difflib.SequenceMatcher(None, wa, wb, autojunk=False)
                if sm.ratio() < 0.9 or wa == wb:
                    continue
                diff = [(" ".join(wa[i1:i2]), " ".join(wb[j1:j2])) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]
                words = " ".join(x + " " + y for x, y in diff)
                if not re.search(r"[A-Za-z]{4,}", re.sub(r"(ad|scope|delivery|case)_\d+|\$?\d[\d.,%]*", "", words)):
                    continue  # only numbers or ids differ: different data, not a different requirement
                if funded(a) and funded(a) == funded(b):
                    msg = f"twin of {{}} differs in {diff[0][0][:40]!r} vs {diff[0][1][:40]!r} but funds the same ads"
                    out[a].append(("Decision", "WARN", msg.format(b)))
                    out[b].append(("Decision", "WARN", msg.format(a)))
    return out
