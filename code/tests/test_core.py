"""Pins the deterministic core to the 37 worked samples (tests may read sample_output.csv; the agent never does)."""
import csv
import json

from agent.metrics import candidate_metrics
from agent.planner import solve, validate
from agent.store import DATA_DIR


def samples():
    with open(DATA_DIR / "sample_output.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_metrics_and_allocations_match_samples(store):
    pairs = rows = allocs = unalloc = 0
    bad = []
    for gold in samples():
        view = store.view(gold["case_id"])
        mets = candidate_metrics(view)
        got = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in mets}
        exp = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in json.loads(gold["decision_metrics_json"])}
        pairs += set(got) == set(exp)
        for k, e in exp.items():
            g = got[k]
            same = all([
                e.get("spend_usd", g["spend_usd"]) == g["spend_usd"],
                e.get("qualifying_outcomes", g["qualifying_outcomes"]) == g["qualifying_outcomes"],
                e["primary"]["status"] == g["primary"]["status"],
                (e["primary"]["value"] is None) == (g["primary"]["value"] is None),
                e["primary"]["value"] is None or abs(e["primary"]["value"] - g["primary"]["value"]) < 0.006,
                e["secondary"]["status"] == g["secondary"]["status"],
                e["secondary"]["meets_limit"] == g["secondary"]["meets_limit"],
                (e["secondary"]["value"] is None) == (g["secondary"]["value"] is None),
                e["secondary"]["value"] is None or abs(e["secondary"]["value"] - g["secondary"]["value"]) < 0.006,
            ])
            rows += same
            if not same:
                bad.append((gold["case_id"], k))
        a, u, _, _ = solve(view, mets)
        assert validate(view, mets, a) == []
        key = lambda x: (x["ad_variant_id"], x["scope"]["scope_id"], x["allocation_usd"])
        allocs += sorted(map(key, a)) == sorted(map(key, json.loads(gold["allocations_json"])))
        unalloc += abs(u - float(gold["unallocated_budget_usd"])) < 1e-9
    assert bad == []
    assert (pairs, rows, allocs, unalloc) == (37, 270, 37, 37)
