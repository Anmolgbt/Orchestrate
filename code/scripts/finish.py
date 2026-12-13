"""One command for the paid part of the project, run from the repository root once the API key is set:

  python3 code/scripts/finish.py                 # all stages
  python3 code/scripts/finish.py --from full     # resume at a stage (responses are cached, so reruns are cheap)
  python3 code/scripts/finish.py --only smoke    # one stage (or a comma list: --only full,replay,evaluate)

Stages: preflight, tests, index, smoke, samples, hand, judge, full, replay, evaluate, ablations, docs, package.
Every stage prints what it ran and the numbers it measured; results accumulate in code/evaluation/results.json.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
REPO = CODE.parent
RUNS = CODE / "evaluation" / "runs"
RESULTS = CODE / "evaluation" / "results.json"
sys.path.insert(0, str(CODE))

STAGES = ["preflight", "tests", "index", "smoke", "samples", "hand", "judge", "full", "replay", "evaluate", "ablations", "docs", "package"]
# played-window vision sign-off, question-level creative requirement (tie), indivisible blocks, test pricing + deadline, fixed packages
SMOKE = ["case_71", "case_61", "case_54", "case_50", "case_293"]


def sh(cmd, env=None, check=True):
    print(f"\n$ {' '.join(cmd)}", flush=True)
    t = time.time()
    r = subprocess.run(cmd, cwd=REPO, env={**os.environ, **(env or {})}, text=True)
    print(f"  ({time.time() - t:.0f}s, exit {r.returncode})", flush=True)
    if check and r.returncode:
        sys.exit(f"stage failed: {' '.join(cmd)}")
    return r.returncode


def load():
    return json.loads(RESULTS.read_text()) if RESULTS.exists() else {}


def save(key, value):
    res = load()
    res[key] = value
    RESULTS.write_text(json.dumps(res, indent=1))


def ledger_cost(path):
    p = Path(path)
    if not p.exists():
        return {"calls": 0, "cost_usd": 0.0, "tokens": 0}
    rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    tok = sum(r["input_tokens"] + r["output_tokens"] + r["cache_creation_input_tokens"] + r["cache_read_input_tokens"] for r in rows)
    return {"calls": len(rows), "cost_usd": round(sum(r.get("cost_usd") or 0 for r in rows), 4), "tokens": tok}


def score(split, out_csv):
    from evaluation.main import read_csv, scoreboard
    from agent.store import DATA_DIR
    gold = read_csv(DATA_DIR / "sample_output.csv" if split == "samples" else CODE / "evaluation" / "hand_labels.csv")
    table, _ = scoreboard(read_csv(out_csv), gold)
    return table


def modes(trace_dir):
    out = {}
    for p in Path(trace_dir).glob("case_*.json"):
        t = json.loads(p.read_text())
        m = t.get("mode", "?")
        c = t.get("consensus") or {}
        out[m] = out.get(m, 0) + 1
        if c.get("resolution"):
            out[c["resolution"]] = out.get(c["resolution"], 0) + 1
        # fail-closed sign-offs: an unclear verdict now means no money, so count verdicts and blocked pairs
        for v in (t.get("compliance") or {}).values():
            k = {True: "verdict_pass", False: "verdict_fail"}.get(v.get("pass"), "verdict_unclear")
            out[k] = out.get(k, 0) + 1
        blocked = sum("not verified" in w for w in (t.get("excluded") or {}).values())
        if blocked:
            out["pairs_blocked_unverified"] = out.get("pairs_blocked_unverified", 0) + blocked
    return out


def run_split(name, split, extra=(), env=None):
    out = RUNS / f"{name}_output.csv"
    ledger = RUNS / f"ledger-{name}.jsonl"
    ledger.unlink(missing_ok=True)
    sh([sys.executable, "code/main.py", "--split", split, "--out", str(out), *extra], env={"LEDGER_PATH": str(ledger), **(env or {})})
    res = {"cost": ledger_cost(ledger), "modes": modes(RUNS / f"traces_{out.stem}")}
    if split in ("samples", "hand"):
        res["scoreboard"] = score(split, out)
    print(json.dumps(res, indent=1))
    return res


def stage(name):
    if name == "preflight":
        sh([sys.executable, "code/scripts/preflight.py"])
    elif name == "tests":
        sh([sys.executable, "-m", "pytest", "-q", "code/tests"])
    elif name == "index":
        os.environ["LEDGER_PATH"] = str(RUNS / "ledger-index.jsonl")
        from agent.media import build_index
        from agent.store import Store
        idx = build_index(Store())
        save("index", {"assets": len(idx), "with_audio_transcript": sum("audio_transcript" in v for v in idx.values()),
                       "cost": ledger_cost(RUNS / "ledger-index.jsonl")})
        print(load()["index"])
    elif name == "smoke":
        args = [x for c in SMOKE for x in ("--case", c)]
        r = run_split("smoke", "scored", args)
        bad = {k: v for k, v in r["modes"].items() if k not in ("agent",) and "agreed" not in k}
        if r["modes"].get("agent", 0) != len(SMOKE):
            sys.exit(f"smoke: not every case finished in agent mode: {r['modes']}. Inspect code/evaluation/runs/traces_smoke_output/")
        save("smoke", r)
        if bad:
            print(f"smoke note: {bad}")
    elif name in ("samples", "hand"):
        save(f"agent_{name}", run_split(f"agent_{name}", name))
    elif name == "judge":
        sh([sys.executable, "code/evaluation/judge.py", "--calibrate"])
        save("judge_calibration", json.loads((RUNS / "judge_calibration.json").read_text()))
    elif name == "full":
        ledger = RUNS / "ledger-full.jsonl"
        ledger.unlink(missing_ok=True)
        sh([sys.executable, "code/main.py", "--workers", os.environ.get("WORKERS", "10")], env={"LEDGER_PATH": str(ledger)})
        save("full", {"cost": ledger_cost(ledger), "modes": modes(CODE / "traces"), "sha256": sha(REPO / "output.csv")})
    elif name == "replay":
        out = RUNS / "replay_output.csv"
        sh([sys.executable, "code/main.py", "--replay", "--out", str(out)], env={"LEDGER_PATH": str(RUNS / "ledger-replay.jsonl")})
        same = sha(out) == sha(REPO / "output.csv")
        save("replay", {"byte_identical": same, "sha256": sha(out)})
        print(f"replay byte-identical to output.csv: {same}")
        if not same:
            sys.exit("replay differs from output.csv: investigate before submitting")
    elif name == "evaluate":
        sh([sys.executable, "code/evaluation/main.py", "--split", "scored", "--judge"])
        txt = (CODE / "evaluation" / "evaluation.md").read_text()
        cov = next((x for x in txt.split("\n") if "ask coverage" in x), "")
        save("evaluate", {"summary": txt.split("\n")[2], "judge": cov})
    elif name == "ablations":
        from agent import llm
        res = {}
        for abl in ("solver_norules", "solver"):
            res[abl] = {s: run_split(f"{abl}_{s}", s, ["--ablation", abl]) for s in ("samples", "hand")}
        res["agent"] = {"samples": load().get("agent_samples"), "hand": load().get("agent_hand")}
        if llm.has_key():  # ask coverage of the no-model plans (cheap judge)
            solver_csv = RUNS / "solver_scored_output.csv"
            sh([sys.executable, "code/main.py", "--ablation", "solver", "--out", str(solver_csv)])
            sh([sys.executable, "code/evaluation/main.py", "--split", "scored", "--judge", "--output", str(solver_csv),
                "--report", str(RUNS / "evaluation_solver.md")])
            res["solver_ask_coverage"] = next((x for x in (RUNS / "evaluation_solver.md").read_text().split("\n") if "ask coverage" in x), "")
        paid = bool(llm.has_key())
        if paid and os.environ.get("ABLATE_PAID", "0") == "1":  # off by default: keeps the run inside the spending cap
            res["agent_no_vision"] = {"hand": run_split("agent_no_vision_hand", "hand", ["--ablation", "agent_no_vision"])}
        if paid and os.environ.get("ABLATE_LARGE") == "1":
            res["agent_large"] = {s: run_split(f"agent_large_{s}", s, ["--ablation", "agent_large"]) for s in ("samples", "hand")}
        save("ablations", res)
    elif name == "docs":
        sh([sys.executable, "code/evaluation/portfolio.py"])
        write_docs(load())
    elif name == "package":
        sh([sys.executable, "code/scripts/package.py", "output"])
        sh([sys.executable, "code/scripts/package.py", "code"])


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_docs(res):
    """Rewrite the README results block from results.json (only measured numbers)."""
    from agent.llm import AGENT_MODEL
    ab = res.get("ablations", {})
    rows = []
    for name, label in [("solver_norules", "Solver only (no model)"), ("solver", "Solver + pattern reader"),
                        ("agent_no_vision", "Agent, vision disabled"), ("agent", f"Agent ({AGENT_MODEL})"),
                        ("agent_large", "Agent (escalation model)")]:
        r = ab.get(name) or {}
        s, h = (r.get("samples") or {}), (r.get("hand") or {})
        sb, hb = s.get("scoreboard") or {}, h.get("scoreboard") or {}
        if not (sb or hb):
            continue
        cost = sum(((x or {}).get("cost") or {}).get("cost_usd", 0) for x in (s, h))
        rows.append(f"| {label} | {sb.get('allocations exact', '—')} | {sb.get('metric value+status', '—')} | "
                    f"{sb.get('evidence recall', '—')} / {sb.get('evidence precision', '—')} | {sb.get('comparisons matched', '—')} | "
                    f"{hb.get('allocations exact', '—')} | ${cost:.2f} |")
    full = res.get("full", {})
    lines = ["| Configuration | Samples: allocations | Samples: metric rows | Samples: evidence recall / precision | "
             "Samples: comparisons | Hand labels: allocations | Cost (samples + hand) |", "|---|---|---|---|---|---|---|", *rows, ""]
    if full:
        lines.append(f"Full scored run: {full.get('modes')}; cost ${full['cost']['cost_usd']:.2f} over {full['cost']['calls']} calls; "
                     f"output.csv sha256 `{full.get('sha256', '')[:16]}…`; replay byte-identical: {res.get('replay', {}).get('byte_identical')}.")
    if res.get("judge_calibration"):
        j = res["judge_calibration"]
        lines.append(f"Judge calibration ({j['model']}): agreement {j['agreement']} (gold not failed {j['gold_ok']}, corrupted caught {j['bad_caught']}).")
    if res.get("evaluate"):
        lines.append(f"Evaluator on the full run: {res['evaluate']['summary']} {res['evaluate'].get('judge', '')}")
    if ab.get("solver_ask_coverage"):
        lines.append(f"Same judge on the no-model (solver) plans: {ab['solver_ask_coverage']}")
    if res.get("index"):
        lines.append(f"Creative index: {res['index']['assets']} media assets described once before the run "
                     f"({res['index']['with_audio_transcript']} with audio transcripts).")
    block = "\n".join(lines)
    readme = CODE / "README.md"
    txt = readme.read_text()
    txt = re.sub(r"<!-- RESULTS:START -->.*<!-- RESULTS:END -->", f"<!-- RESULTS:START -->\n{block}\n<!-- RESULTS:END -->", txt, flags=re.S)
    readme.write_text(txt)
    print(block)


if __name__ == "__main__":
    from main import load_env
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", choices=STAGES, default=STAGES[0])
    ap.add_argument("--only", help="one stage or a comma list, e.g. preflight,full,replay,evaluate,docs,package")
    a = ap.parse_args()
    RUNS.mkdir(parents=True, exist_ok=True)
    todo = a.only.split(",") if a.only else STAGES[STAGES.index(a.start):]
    if bad := [t for t in todo if t not in STAGES]:
        ap.error(f"unknown stage(s) {bad}; stages: {STAGES}")
    from agent.llm import BUDGET_USD, spent_usd
    for st in todo:
        print(f"\n===== {st} =====", flush=True)
        stage(st)
        print(f"  live spend so far: ${spent_usd():.2f} of the ${BUDGET_USD:g} cap", flush=True)
    print("\nDone. Results: code/evaluation/results.json")
