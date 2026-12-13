"""Solver semantics for structured intents (the agent's record_intent output). Intents here are hand-written
fixtures that exercise each constraint type; they are not used by the agent."""
from agent.agent import solver_plan


def alloc(plan):
    return sorted((a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]) for a in plan["allocations"])


def test_per_ad_unit_values_from_question(store):
    p = solver_plan(store.view("case_36"), {"outcome_value_by_ad": {"ad_09": 22, "ad_11": 25}, "max_allocations": 1})
    assert alloc(p) == [("ad_09", "scope_1379", 125)]
    m = {x["ad_variant_id"]: x for x in p["decision_metrics"]}
    assert m["ad_09"]["primary"]["value"] == round(280 * 22 - 1340.64, 2)


def test_indivisible_blocks_pick_most_projected_outcomes(store):
    opts = [{"ad_variant_id": "ad_41", "scope_id": "scope_336", "price_usd": 150},
            {"ad_variant_id": "ad_42", "scope_id": "scope_336", "price_usd": 71}]
    p = solver_plan(store.view("case_54"), {"booking_options": opts})
    assert alloc(p) == [("ad_41", "scope_336", 150)] and p["unallocated_budget_usd"] == 10
    proj = {m["ad_variant_id"]: m["projections"][0] for m in p["decision_metrics"]}
    assert proj["ad_41"]["projected_outcomes"] == 11 and proj["ad_42"]["projected_outcomes"] == 7


def test_reservations_net_value_with_incentive(store):
    opts = [{"ad_variant_id": "ad_101", "scope_id": "scope_340", "price_usd": 135},
            {"ad_variant_id": "ad_102", "scope_id": "scope_340", "price_usd": 135}]
    intent = {"booking_options": opts, "outcome_value_by_ad": {"ad_101": 9.20, "ad_102": 6.30},
              "booking_rule": "max_projected_net_value", "require_positive_net": True}
    p = solver_plan(store.view("case_59"), intent)
    assert alloc(p) == [("ad_101", "scope_340", 135)]
    proj = {m["ad_variant_id"]: m["projections"][0] for m in p["decision_metrics"]}
    assert proj["ad_101"]["projected_net_value"] == 46.65 and proj["ad_102"]["projected_net_value"] == 26.0


def test_shared_cap_binds_across_ads(store):
    p = solver_plan(store.view("case_82"), {"shared_caps": [{"ads": ["ad_135", "ad_136"], "cap_usd": 110}]})
    assert alloc(p) == [("ad_135", "scope_1381", 72), ("ad_136", "scope_1382", 38)]
    assert p["unallocated_budget_usd"] == 15


def test_min_outcomes_blocks_unproven_option(store):
    p = solver_plan(store.view("case_43"), {"min_outcomes": 21})
    assert alloc(p) == [] and p["unallocated_budget_usd"] == 160


def test_malformed_model_intent_is_coerced(store):
    p = solver_plan(store.view("case_43"), {"min_outcomes": "abc", "excluded_scopes": "scope_333", "shared_caps": [{"ads": "x"}],
                                            "booking_options": [{"price_usd": "free"}], "unknown_field": 1})
    assert [(a["ad_variant_id"], a["allocation_usd"]) for a in p["allocations"]] == [("ad_41", 160)]
