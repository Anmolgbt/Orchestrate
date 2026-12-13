"""Campaign-planning agent CLI.

  python3 code/main.py                         # scored split -> ./output.csv (agent mode if a key is set)
  python3 code/main.py --mode solver           # deterministic solver only (no API calls)
  python3 code/main.py --split samples         # the 37 worked samples -> code/evaluation/runs/samples_output.csv
  python3 code/main.py --case case_36          # one case, printed
  python3 code/main.py --replay                # agent mode from the response cache only (zero API calls)
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent.agent import solver_plan  # noqa: E402
from agent.contract import check_csv, clean, to_row, write_csv  # noqa: E402
from agent.store import CODE_DIR, Store  # noqa: E402


def floor_plan(view):
    """Deterministic plan: solver under the pattern reader's intent (INTENT_RULES=0 disables the reader)."""
    from agent.intent_rules import read_intent
    return solver_plan(view, None if os.environ.get("INTENT_RULES") == "0" else read_intent(view))


def priority(view):
    """0 = a creative check decides money, 1 = the question adds constraints or asks for analysis, 2 = the rest."""
    from agent.intent_rules import read_asks, read_intent
    from agent.metrics import candidate_metrics
    from agent.planner import needs_creative_check, norm_intent
    intent = norm_intent(read_intent(view))
    mets = candidate_metrics(view, intent)
    if any(needs_creative_check(view, m, intent) for m in mets if m["secondary"]["meets_limit"] and m["qualifying_outcomes"]):
        return 0
    asks = read_asks(view)
    if intent.get("notes") or asks["proposed_test"] or asks["video_edit"] or asks["keep"] or \
            view.ab_tests_for([d for m in mets for d in m["_deliveries"]]):
        return 1
    return 2


def run_case(store, case_id, mode):
    view = store.view(case_id)
    if mode == "solver":
        return floor_plan(view)
    from agent.loop import agent_plan  # imported lazily so solver mode needs no API client
    try:
        return agent_plan(view)
    except Exception as e:  # noqa: BLE001 - one failing case must not sink the run; the solver plan is the floor
        plan = floor_plan(store.view(case_id))
        plan["_trace"].update({"mode": "agent_error_solver_fallback", "error": f"{type(e).__name__}: {e}"})
        print(f"  {case_id}: agent error -> solver fallback ({type(e).__name__}: {str(e)[:160]})", file=sys.stderr)
        return plan


def write_trace(plan, trace_dir):
    trace_dir.mkdir(parents=True, exist_ok=True)
    out = {"case_id": plan["case_id"], **plan.get("_trace", {}), "final_row": to_row(plan)}
    (trace_dir / f"{plan['case_id']}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str),
                                                     encoding="utf-8")


ABLATIONS = {  # name -> (mode, environment overrides)
    "solver_norules": ("solver", {"INTENT_RULES": "0"}),
    "solver": ("solver", {}),
    "agent_no_vision": ("agent", {"DISABLE_VISION": "1"}),
    "agent": ("agent", {}),
    "agent_large": ("agent", {"AGENT_MODEL": "__escalation__", "VISION_MODEL": "__escalation__"}),
}


def load_env():
    """Load KEY=VALUE lines from code/.env or ./.env without overriding the shell. Keys never enter any output file."""
    for p in (CODE_DIR / ".env", CODE_DIR.parent / ".env"):
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                k, _, v = line.partition("=")
                if k.strip() and not k.lstrip().startswith("#") and v.strip():
                    os.environ.setdefault(k.strip(), v.strip())


def main(argv=None):
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["scored", "samples", "hand"], default="scored",
                    help="hand = the scored cases in evaluation/hand_labels.csv")
    ap.add_argument("--case", action="append", help="run only these case ids (repeatable)")
    ap.add_argument("--mode", choices=["agent", "solver"], default=None)
    ap.add_argument("--replay", action="store_true", help="agent mode using cached model responses only")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--explain", metavar="CASE_ID", help="print a walkthrough of one decision")
    ap.add_argument("--ablation", choices=list(ABLATIONS), help="named configuration for the ablation table")
    args = ap.parse_args(argv)

    if args.ablation:
        args.mode, overrides = ABLATIONS[args.ablation]
        cfg = json.loads((CODE_DIR / "models.json").read_text()) if (CODE_DIR / "models.json").exists() else {}
        os.environ.update({k: (os.environ.get("ESCALATION_MODEL") or cfg.get("escalation", "")) if v == "__escalation__" else v
                           for k, v in overrides.items()})
    if args.replay:
        os.environ["LLM_REPLAY"] = "1"
    run_id = time.strftime("%Y%m%d-%H%M%S")
    ledger = CODE_DIR / "evaluation" / "runs" / f"ledger-{args.split}-{run_id}.jsonl"
    os.environ.setdefault("LEDGER_PATH", str(ledger))
    from agent.llm import has_key
    mode = args.mode or ("agent" if (has_key() or args.replay) else "solver")
    store = Store()
    if args.explain:
        from agent.explain import explain
        explain(store, args.explain, run_case(store, args.explain, mode))
        return 0
    if args.split == "hand":
        import csv
        with open(CODE_DIR / "evaluation" / "hand_labels.csv", encoding="utf-8") as f:
            store.split["hand"] = [r["case_id"] for r in csv.DictReader(f)]
    ids = args.case or store.split[args.split]
    repo = CODE_DIR.parent
    out = args.out or (repo / "output.csv" if args.split == "scored" else CODE_DIR / f"evaluation/runs/{args.split}_output.csv")
    submission = out.resolve() == (repo / "output.csv").resolve()
    # Only the run that writes the submitted output.csv may write code/traces and usage_report.md.
    trace_dir = CODE_DIR / "traces" if submission else CODE_DIR / "evaluation" / "runs" / f"traces_{out.stem}"

    if submission and not args.case:
        for old in trace_dir.glob("case_*.json"):  # the submitted traces must match the submitted run exactly
            old.unlink()

    def one(cid):
        plan = run_case(store, cid, mode)
        write_trace(plan, trace_dir)
        return plan

    order = ids
    if mode == "agent" and not args.replay and len(ids) > 50:
        from agent.llm import BUDGET_USD
        if BUDGET_USD:  # under a spending cap, spend it where the model changes the answer most
            order = sorted(ids, key=lambda c: (priority(store.view(c)), ids.index(c)))
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        done = dict(zip(order, ex.map(one, order)))
    plans = [done[c] for c in ids]

    if args.case and not args.out:
        for p in plans:
            print(json.dumps(clean({k: v for k, v in p.items() if k != "_trace"}), ensure_ascii=False, indent=1))
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    write_csv([to_row(p) for p in plans], out)
    problems = check_csv(out, ids)
    print(f"mode={mode} wrote {len(plans)} plans -> {out}; contract problems: {len(problems)}")
    if submission or (mode == "agent" and Path(os.environ["LEDGER_PATH"]).exists()):
        from evaluation.usage import build
        rep = CODE_DIR / "evaluation" / ("usage_report.md" if submission else f"runs/usage_{out.stem}.md")
        note = "Replay run: every response came from the cache." if args.replay else ""
        rep.write_text(build(os.environ["LEDGER_PATH"], len(plans), note), encoding="utf-8")
        print(f"usage report -> {rep}")
    for p in problems[:20]:
        print("  ", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
