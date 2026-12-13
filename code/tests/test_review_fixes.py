"""Pins the fixes from the judge review: A/B arm audit, fixed packages, fail-closed creative checks, evaluator checks."""
import json

from agent.agent import solver_plan
from agent.contract import to_row
from agent.finalize import analyze_ab, arm_diff
from agent.intent_rules import diff, read_intent
from agent.tools import Ctx, record_intent
from evaluation.checks import Dates, check_case


def ab(store, case, cid):
    v = store.view(case)
    return v, v.ab_tests_for([r["delivery_id"] for r in store.ab_by_id[cid]])[cid]


def test_arm_diff_two_changes_cannot_be_credited(store):
    v, rows = ab(store, "case_77", "ab-test_77")
    assert [d["element"] for d in arm_diff(v, rows)] == ["copy", "CTA"]
    res = analyze_ab(v, "ab-test_77", rows)
    assert not res["_single_change"] and "no single element can be credited" in res["finding"]


def test_arm_diff_single_change_and_assignment(store):
    v, rows = ab(store, "case_41", "ab-test_41")
    assert [d["element"] for d in arm_diff(v, rows)] == ["copy"]
    v, rows = ab(store, "case_219", "ab-test_219")
    res = analyze_ab(v, "ab-test_219", rows)
    assert [d["element"] for d in res["_diff"]] == ["copy", "assignment"] and res["_clean_pool"] and "clean rerun" in res["finding"]
    v, rows = ab(store, "case_641", "ab-test_641")
    assert arm_diff(v, rows)[0]["detail"] == "copy translated: Latin-script text → Telugu-script text"


def money(p):
    return sorted((a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]) for a in p["allocations"])


def test_fixed_packages(store):
    p = solver_plan(store.view("case_293"), read_intent(store.view("case_293")))
    assert money(p) == [("ad_12", "scope_292", 60), ("ad_13", "scope_291", 60)] and p["unallocated_budget_usd"] == 0
    p = solver_plan(store.view("case_442"), read_intent(store.view("case_442")))
    assert money(p) == [("ad_12", "scope_294", 58), ("ad_13", "scope_293", 42)] and p["unallocated_budget_usd"] == 20


def test_package_validator_rejects_prorated_amounts(store):
    from agent.metrics import candidate_metrics
    from agent.planner import validate
    v = store.view("case_293")
    it = read_intent(v)
    bad = [{"ad_variant_id": "ad_13", "scope": {"scope_id": "scope_291"}, "allocation_usd": 62},
           {"ad_variant_id": "ad_12", "scope": {"scope_id": "scope_292"}, "allocation_usd": 58}]
    assert any("fixed packages" in x for x in validate(v, candidate_metrics(v, it), bad, it))


def test_fail_closed_creative_check_in_agent_mode(store):
    ctx = Ctx(store.view("case_61"))  # question: approval requires the football-season first-session explainer
    out = record_intent(ctx, {"intent": read_intent(ctx.view)})
    assert out["solver_plan"]["allocations"] == []  # nothing is verified yet, so nothing is funded
    ctx.compliance[("ad_64", "scope_1087")] = {"pass": True, "reason": "football-season first-session explainer visible"}
    ctx.compliance[("ad_63", "scope_1087")] = {"pass": False, "reason": "Battle Royale creative"}
    out = record_intent(ctx, {"intent": read_intent(ctx.view)})
    assert out["solver_plan"]["allocations"] == [["ad_64", "scope_1087", 140]]


def test_solver_mode_stays_fail_open_but_flags(store):
    p = solver_plan(store.view("case_71"), read_intent(store.view("case_71")))
    assert p["allocations"]  # no vision available: fund by metrics, the evaluator warns
    found = check_case(store, Dates(store), to_row(p), p["_trace"])
    assert any("without a compliance verdict" in m for _, _, m in found)


def test_evaluator_catches_false_credit_claim(store):
    v = store.view("case_77")
    p = solver_plan(v, read_intent(v))
    row = to_row(p)
    comps = json.loads(row["comparisons_json"])
    comps[0]["finding"] = "Only the opening line changed, so the difference can be credited to it."
    row["comparisons_json"] = json.dumps(comps)
    found = check_case(store, Dates(store), row, p["_trace"])
    assert any(sev == "FAIL" and "credits one element" in m for _, sev, m in found)


def test_rules_diff_ignores_falsy_values():
    assert diff({"require_positive_net": False}, {"require_positive_net": False, "min_outcomes": None}) == []
    assert diff({}, {"min_outcomes": 9})[0]["field"] == "min_outcomes"
