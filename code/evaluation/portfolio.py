"""Portfolio summary across the client campaigns, aggregated from output.csv and the traces.

  python3 code/evaluation/portfolio.py   -> code/evaluation/portfolio.md
"""
import collections
import csv
import json
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from agent.store import Store  # noqa: E402


def main(out_csv=CODE.parent / "output.csv", trace_dir=CODE / "traces", dest=CODE / "evaluation" / "portfolio.md"):
    store = Store()
    rows = {r["case_id"]: r for r in csv.DictReader(open(out_csv, encoding="utf-8"))}
    brand = {a["campaign_id"]: a["brand"] for a in store.t["ads"] if a["ad_source"] == "campaign"}
    agg = collections.defaultdict(lambda: collections.Counter())
    reasons = collections.defaultdict(collections.Counter)
    for cid, r in rows.items():
        camp = store.requests[cid]["campaign_id"]
        a = agg[camp]
        alloc = sum(x["allocation_usd"] for x in json.loads(r["allocations_json"]))
        a["requests"] += 1
        a["budget"] += float(store.requests[cid]["budget_usd"] or 0)
        a["committed"] += alloc
        a["held_back"] += float(r["unallocated_budget_usd"])
        comps = json.loads(r["comparisons_json"])
        a["tests_proposed"] += sum(c.get("status") == "proposed" for c in comps)
        a["tests_analyzed"] += sum(c.get("status") == "analyzed" for c in comps)
        a["creative_recs"] += len(json.loads(r["creative_recommendations_json"]))
        t = trace_dir / f"{cid}.json"
        tr = json.loads(t.read_text(encoding="utf-8")) if t.exists() else {}
        for why in (tr.get("excluded") or {}).values():
            reasons[camp][why.split(":")[0].split(" (")[0][:60]] += 1
        for v in (tr.get("compliance") or {}).values():
            a["creative_checks_failed" if v.get("pass") is False else "creative_checks_passed"] += 1
    tot = collections.Counter()
    for a in agg.values():
        tot.update(a)
    lines = ["# Portfolio summary", "",
             f"{len(rows)} requests across {len(agg)} client campaigns. Budget ${tot['budget']:,.0f}; committed ${tot['committed']:,.0f} "
             f"({100 * tot['committed'] / max(tot['budget'], 1):.1f}%); held back ${tot['held_back']:,.0f}. Proposed tests {tot['tests_proposed']}, "
             f"analyzed comparisons {tot['tests_analyzed']}, creative recommendations {tot['creative_recs']}, creative checks passed/failed "
             f"{tot['creative_checks_passed']}/{tot['creative_checks_failed']}.", "",
             "| campaign | brand | requests | budget | committed | held back | tests proposed | comparisons analyzed | creative recs | top reasons money was held back |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for camp in sorted(agg):
        a = agg[camp]
        top = "; ".join(f"{k} ({n})" for k, n in reasons[camp].most_common(2))
        lines.append(f"| {camp} | {brand.get(camp, '')} | {a['requests']} | ${a['budget']:,.0f} | ${a['committed']:,.0f} | ${a['held_back']:,.0f} | "
                     f"{a['tests_proposed']} | {a['tests_analyzed']} | {a['creative_recs']} | {top.replace('|', '/')} |")
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[2])


if __name__ == "__main__":
    main()
