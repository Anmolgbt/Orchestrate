"""Layer 3: LLM judge (cached, structured JSON) for Evidence, Reasoning and Decision.

Calibration (`python3 code/evaluation/judge.py --calibrate`): the judge grades the 37 worked sample plans (expected
not FAIL) and a corrupted copy of each (money moved to a pair that fails the secondary limit or is ineligible, or the
citations of the deciding reports removed; expected FAIL). Agreement = share of the 74 verdicts that match.
"""
import argparse
import copy
import csv
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from agent import llm  # noqa: E402
from agent.media import parse_json  # noqa: E402
from agent.metrics import candidate_metrics  # noqa: E402
from agent.store import DATA_DIR, Store  # noqa: E402

JUDGE = (CODE / "agent" / "prompts" / "judge.md").read_text(encoding="utf-8")


def _facts(view):
    """Ground truth the judge can rely on: recomputed metrics for every candidate pair and the scope list."""
    rows = [f"{m['ad_variant_id']}@{m['scope']['scope_id']}: spend {m['spend_usd']}, outcomes {m['qualifying_outcomes']}, "
            f"{m['primary']['name']} {m['primary']['value']} ({m['primary']['status']}), secondary {m['secondary']['value']} "
            f"({m['secondary']['status']}, meets={m['secondary']['meets_limit']})" for m in candidate_metrics(view)]
    scopes = [f"{s['scope_id']} eligible={s['eligible']} cap={s['max_spend_usd']} {s['region']}" for s in view.scopes()]
    return "\n".join(["Scopes:"] + scopes + ["Recomputed candidate metrics (code, authoritative):"] + rows)


def judge_one(store, row, trace=None, findings=None):
    view = store.view(row["case_id"])
    tr = trace or {}
    summary = {"intent": tr.get("intent"), "tools": [c.get("tool") for c in tr.get("tool_calls", [])],
               "compliance": tr.get("compliance"), "consensus": tr.get("consensus")}
    user = (f"REQUEST\n{json.dumps({k: view.req[k] for k in ('case_id', 'question', 'as_of', 'budget_usd', 'objective', 'secondary_metric', 'secondary_operator', 'secondary_limit_pct')}, ensure_ascii=False)}\n\n"
            f"FACTS\n{_facts(view)}\n\nPLAN\n{json.dumps({k: row[k] for k in row if k != 'decision_metrics_json'}, ensure_ascii=False)}\n\n"
            f"TRACE SUMMARY\n{json.dumps(summary, ensure_ascii=False, default=str)[:3000]}\n\n"
            f"DETERMINISTIC FINDINGS\n{json.dumps(findings or [], ensure_ascii=False)[:1500]}")
    try:
        resp = llm.call("judge", row["case_id"], model=llm.JUDGE_MODEL, max_tokens=900, system=JUDGE,
                        messages=[{"role": "user", "content": user}])
    except llm.BudgetExceeded:
        return {"Evidence": "WARN", "Reasoning": "WARN", "Decision": "WARN", "overall": "WARN",
                "reason": "judge not run: spending cap reached", "ask_coverage": None}
    out = parse_json(llm.text_of(resp)) or {}
    for k in ("Evidence", "Reasoning", "Decision", "overall"):
        if out.get(k) not in ("PASS", "WARN", "FAIL"):
            out[k] = "WARN"
    asks = [a for a in out.get("asks") or [] if isinstance(a, dict)]
    out["ask_coverage"] = round(sum(bool(a.get("answered")) for a in asks) / len(asks), 3) if asks else None
    return out


def judge_cases(store, ours, ids, trace_dir, workers=6):
    def one(cid):
        p = trace_dir / f"{cid}.json"
        tr = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        return cid, judge_one(store, ours[cid], tr)
    with ThreadPoolExecutor(workers) as ex:
        res = dict(ex.map(one, [c for c in ids if c in ours]))
    cov = [r["ask_coverage"] for r in res.values() if r.get("ask_coverage") is not None]
    res["_summary"] = f"Mean ask coverage judged by {llm.JUDGE_MODEL}: {100 * sum(cov) / len(cov):.1f}% over {len(cov)} cases." if cov else ""
    cal = CODE / "evaluation" / "runs" / "judge_calibration.json"
    if cal.exists():
        c = json.loads(cal.read_text())
        res["_summary"] += (f" Calibration ({c['model']}): gold plans not failed {c['gold_ok']}; catch rate by corruption type: "
                            + ", ".join(f"{k} {v}" for k, v in c["caught"].items()) + ".")
    return res


def corrupt(store, row):
    """Make a plan that a careful reviewer must reject."""
    view = store.view(row["case_id"])
    bad = copy.deepcopy(row)
    mets = candidate_metrics(view)
    failing = [m for m in mets if m["secondary"]["meets_limit"] is False or m["secondary"]["status"] != "confirmed"]
    allocs = json.loads(row["allocations_json"])
    if failing:
        m = failing[0]
        amt = int(min(view.req["budget_usd"] or 0, 50)) or 1
        allocs = [{"ad_variant_id": m["ad_variant_id"], "scope": {"scope_id": m["scope"]["scope_id"]}, "allocation_usd": amt}]
        bad["allocations_json"] = json.dumps(allocs)
        bad["unallocated_budget_usd"] = str(round(float(view.req["budget_usd"]) - amt, 2))
    else:
        inel = [s for s in view.scopes() if s["eligible"] == 0]
        sid = inel[0]["scope_id"] if inel else "scope_unknown"
        bad["allocations_json"] = json.dumps([{"ad_variant_id": allocs[0]["ad_variant_id"] if allocs else "ad_1",
                                               "scope": {"scope_id": sid}, "allocation_usd": float(view.req["budget_usd"] or 1)}])
        bad["unallocated_budget_usd"] = "0"
    return bad


def text_corruptions(store, row):
    """Text-level corruptions a careful reviewer must catch (money is covered by corrupt())."""
    out = {}
    nums = re.findall(r"\d+(?:\.\d+)?", row["rationale"])
    if nums:
        bad = dict(row)
        bad["rationale"] = row["rationale"].replace(nums[0], str(round(float(nums[0]) * 1.7 + 3, 2)), 1)
        out["number_swap"] = bad
    bad = dict(row)
    bad["rationale"] = "Fund the plan as listed."
    bad["creative_recommendations_json"], bad["comparisons_json"] = "[]", "[]"
    out["dropped_answer"] = bad
    comps = json.loads(row["comparisons_json"])
    if any(c.get("status") == "analyzed" for c in comps):
        for c in comps:
            if c.get("status") == "analyzed":
                c["finding"] = ("Only the opening changed, so the whole lift can be credited to that single element. "
                                if re.search(r"both|changed", c.get("finding", ""), re.I) else
                                "Several elements changed, so nothing can be learned from this test. ") + c.get("finding", "")
        bad = dict(row)
        bad["comparisons_json"] = json.dumps(comps)
        out["credit_flip"] = bad
    return out


def calibrate():
    store = Store()
    with open(DATA_DIR / "sample_output.csv", encoding="utf-8") as f:
        gold = list(csv.DictReader(f))

    def one(r):
        res = {"gold": judge_one(store, r)["overall"] != "FAIL", "money": judge_one(store, corrupt(store, r))["overall"] == "FAIL"}
        for k, bad in text_corruptions(store, r).items():
            res[k] = judge_one(store, bad)["overall"] != "PASS"
        return res
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, gold))
    caught = {k: f"{sum(r[k] for r in res if k in r)}/{sum(k in r for r in res)}" for k in ("money", "number_swap", "dropped_answer", "credit_flip")}
    g_ok = sum(r["gold"] for r in res)
    hits = sum(v for r in res for k, v in r.items())
    total = sum(len(r) for r in res)
    out = {"model": llm.JUDGE_MODEL, "n": total, "gold_ok": f"{g_ok}/{len(res)}", "caught": caught,
           "agreement": f"{100 * hits / total:.1f}%", "bad_caught": caught["money"]}
    p = CODE / "evaluation" / "runs" / "judge_calibration.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    if ap.parse_args().calibrate:
        calibrate()
