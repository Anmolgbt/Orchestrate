"""Evaluator.

  python3 code/evaluation/main.py --split samples   # layer 1 checks + scoreboard vs dataset/sample_output.csv
  python3 code/evaluation/main.py --split hand      # layer 1 checks + scoreboard vs evaluation/hand_labels.csv
  python3 code/evaluation/main.py --split scored    # layer 1 checks (+ judge with --judge) -> evaluation.md

Only the evaluator reads sample_output.csv; the agent never does.
"""
import argparse
import collections
import csv
import json
import re
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from agent.store import DATA_DIR, Store  # noqa: E402
from evaluation.checks import Dates, check_case, twin_findings, verdict  # noqa: E402

RUNS = CODE / "evaluation" / "runs"


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


def load_trace(trace_dir, cid):
    p = trace_dir / f"{cid}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _alloc_key(a):
    return (a["ad_variant_id"], a["scope"]["scope_id"], round(float(a["allocation_usd"]), 2))


def scoreboard(ours, gold):
    """Field-level agreement with labelled plans. Only columns present in the gold file are scored."""
    s = collections.Counter()
    per_case = {}
    for cid, g in gold.items():
        o = ours.get(cid)
        if o is None:
            continue
        s["cases"] += 1
        ok_alloc = sorted(map(_alloc_key, json.loads(o["allocations_json"]))) == sorted(map(_alloc_key, json.loads(g["allocations_json"])))
        ok_un = abs(float(o["unallocated_budget_usd"]) - float(g["unallocated_budget_usd"])) < 0.005
        s["alloc_exact"] += ok_alloc
        s["unalloc_exact"] += ok_un
        per_case[cid] = {"alloc": ok_alloc, "unalloc": ok_un}
        if g.get("decision_metrics_json"):
            om = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in json.loads(o["decision_metrics_json"])}
            for gm in json.loads(g["decision_metrics_json"]):
                m = om.get((gm["ad_variant_id"], gm["scope"]["scope_id"]))
                s["metric_rows"] += 1
                if not m:
                    continue
                same = lambda a, b: (a.get("value") is None and b.get("value") is None) or (
                    a.get("value") is not None and b.get("value") is not None and abs(a["value"] - b["value"]) < 0.006)
                s["metric_match"] += (same(m["primary"], gm["primary"]) and m["primary"]["status"] == gm["primary"]["status"]
                                      and same(m["secondary"], gm["secondary"]) and m["secondary"]["status"] == gm["secondary"]["status"])
                s["meets_match"] += m["secondary"].get("meets_limit") == gm["secondary"].get("meets_limit")
        if g.get("evidence_refs_json"):
            gr = {e["source_id"] for e in json.loads(g["evidence_refs_json"])}
            orf = {e["source_id"] for e in json.loads(o["evidence_refs_json"])}
            s["refs_gold"] += len(gr)
            s["refs_ours"] += len(orf)
            s["refs_hit"] += len(gr & orf)
        if g.get("comparisons_json"):
            gc, oc = json.loads(g["comparisons_json"]), json.loads(o["comparisons_json"])
            for c in gc:
                s["comp_gold"] += 1
                match = [x for x in oc if x.get("status") == c.get("status") and
                         (c.get("status") != "analyzed" or x.get("comparison_id") == c.get("comparison_id"))]
                s["comp_match"] += bool(match)
                for f in ("estimated_cost_usd", "available_for_test_usd", "fits_budget", "fits_deadline"):
                    if f in c:
                        s["feas_fields"] += 1
                        s["feas_match"] += bool(match) and match[0].get(f) == c[f]
            s["comp_extra"] += max(0, len(oc) - len(gc))
        if "creative_recommendations_json" in g and g["creative_recommendations_json"] != "":
            s["cr_cases"] += 1
            s["cr_presence"] += bool(json.loads(g["creative_recommendations_json"])) == bool(json.loads(o["creative_recommendations_json"]))
    rate = lambda a, b: f"{s[a]}/{s[b]}" + (f" ({100 * s[a] / s[b]:.1f}%)" if s[b] else "")
    table = {
        "allocations exact": rate("alloc_exact", "cases"),
        "unallocated exact": rate("unalloc_exact", "cases"),
        "metric value+status": rate("metric_match", "metric_rows"),
        "meets_limit": rate("meets_match", "metric_rows"),
        "evidence recall": rate("refs_hit", "refs_gold"),
        "evidence precision": rate("refs_hit", "refs_ours"),
        "comparisons matched": rate("comp_match", "comp_gold") + f", extra {s['comp_extra']}",
        "feasibility fields": rate("feas_match", "feas_fields"),
        "creative-rec presence": rate("cr_presence", "cr_cases"),
    }
    return table, per_case


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["samples", "scored", "hand"], default="samples")
    ap.add_argument("--output", type=Path, help="plans CSV to evaluate")
    ap.add_argument("--traces", type=Path)
    ap.add_argument("--judge", action="store_true", help="add the LLM judge (layer 3)")
    ap.add_argument("--report", type=Path, help="write the per-case markdown report here")
    args = ap.parse_args(argv)

    store = Store()
    repo = CODE.parent
    samples = args.split == "samples"
    out_path = args.output or (repo / "output.csv" if args.split == "scored" else RUNS / f"{args.split}_output.csv")
    default_out = repo / "output.csv" if args.split == "scored" else RUNS / f"{args.split}_output.csv"
    out_file = (args.output or default_out).resolve()
    trace_dir = args.traces or (CODE / "traces" if out_file == (repo / "output.csv").resolve() else RUNS / f"traces_{out_file.stem}")
    ours = read_csv(out_path)
    ids = store.split["samples"] if samples else store.split["scored"]
    if args.split == "hand":
        ids = list(read_csv(CODE / "evaluation/hand_labels.csv"))
    dates = Dates(store)

    results = {}
    for cid in ids:
        if cid not in ours:
            results[cid] = [("Decision", "FAIL", "no plan in output")]
            continue
        results[cid] = check_case(store, dates, ours[cid], load_trace(trace_dir, cid))

    for cid, found in twin_findings(store, ours, ids).items():
        results[cid] = results.get(cid, []) + found

    judge = {}
    if args.judge:
        from evaluation.judge import judge_cases
        judge = judge_cases(store, ours, ids, trace_dir)

    verdicts = collections.Counter(verdict(f) for f in results.values())
    taxonomy = collections.Counter(re.sub(r"[\w-]*_\d+|\d+(\.\d+)?", "#", m)[:90]
                                   for f in results.values() for _, sev, m in f if sev != "PASS")
    print(f"Layer 1 on {len(ids)} cases ({out_path.name}): {dict(verdicts)}")
    for k, c in taxonomy.most_common(12):
        print(f"  {c:4d}  {k}")

    table = None
    if args.split in ("samples", "hand"):
        gold = read_csv(DATA_DIR / "sample_output.csv" if samples else CODE / "evaluation/hand_labels.csv")
        table, _ = scoreboard(ours, gold)
        print(f"\nScoreboard vs {'sample_output.csv' if samples else 'hand_labels.csv'}")
        w = max(map(len, table))
        for k, v in table.items():
            print(f"  {k:<{w}}  {v}")

    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (RUNS / f"{stamp}-{args.split}.json").write_text(json.dumps(
        {"split": args.split, "output": str(out_path), "layer1": dict(verdicts), "taxonomy": dict(taxonomy),
         "scoreboard": table, "judge_summary": judge.get("_summary")}, indent=1), encoding="utf-8")

    if args.split == "scored" or args.report:
        from evaluation.report import write_report
        path = args.report or CODE / "evaluation/evaluation.md"
        write_report(path, store, ids, ours, results, judge, taxonomy, trace_dir)
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
