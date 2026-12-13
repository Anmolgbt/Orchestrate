"""Build and verify the three submission artifacts (run from the repository root).

  python3 code/scripts/package.py code        # stage code/ -> code.zip, unzip to a temp dir, --replay, compare checksums
  python3 code/scripts/package.py output      # contract checks on ./output.csv
  python3 code/scripts/package.py transcript  # secret-scan agent-trace/, build agent-trace.zip and chat_transcript.zip
  python3 code/scripts/package.py transcript ~/Downloads/data-....zip   # first stage this challenge's chats from a
                                              # claude.ai data export (keys redacted), then build the zips
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CODE = REPO / "code"
sys.path.insert(0, str(CODE))

EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".venv", "node_modules", "runs", "frames"}
EXCLUDE_FILES = {".env"}
SECRET = re.compile(r"sk-(?:ant|proj)-[A-Za-z0-9_\-]{10,}|sk-[A-Za-z0-9]{32,}|AIza[0-9A-Za-z_\-]{30,}|AQ\.[0-9A-Za-z_\-]{30,}|"
                    r"(?:ANTHROPIC|OPENAI|GEMINI)_API_KEY\s*=\s*[^\s\"']{8,}|"
                    r"-----BEGIN [A-Z ]*PRIVATE KEY-----")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def scan(paths):
    hits = []
    for p in paths:
        try:
            text = Path(p).read_text(encoding="utf-8", errors="ignore")
        except (IsADirectoryError, OSError):
            continue
        for m in SECRET.finditer(text):
            hits.append(f"{p}: {m.group(0)[:16]}...")
    return hits


def build_code():
    stage = REPO / "submission-stage"
    shutil.rmtree(stage, ignore_errors=True)
    for src in CODE.rglob("*"):
        rel = src.relative_to(CODE)
        if any(part in EXCLUDE_DIRS for part in rel.parts) or src.name in EXCLUDE_FILES or src.suffix in (".pyc", ".tmp", ".zip"):
            continue
        dst = stage / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    hits = scan([p for p in stage.rglob("*") if p.is_file() and p.suffix in (".py", ".md", ".txt", ".json", ".example", ".csv", ".jsonl")])
    if hits:
        sys.exit("secret-like strings in staged files:\n" + "\n".join(hits))
    out = REPO / "code.zip"
    if out.exists():
        out.rename(REPO / "code.previous.zip")
    subprocess.run(["zip", "-qr", str(out), "."], cwd=stage, check=True)
    names = zipfile.ZipFile(out).namelist()
    for req in ("README.md", "main.py", "requirements.txt", "evaluation/evaluation.md", "evaluation/usage_report.md", ".env.example"):
        assert req in names, f"missing {req} in code.zip"
    assert any(n.startswith("traces/case_") for n in names), "no scored traces in code.zip"
    assert not any(n.endswith(".zip") for n in names), "nested archive in code.zip"
    print(f"code.zip: {len(names)} entries, {out.stat().st_size / 1e6:.1f} MB")
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(out).extractall(tmp)
        csv_out = Path(tmp) / "replay_output.csv"
        env = {"DATASET_DIR": str(REPO / "dataset"), "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": tmp}
        traces = [json.loads(p.read_text()) for p in (Path(tmp) / "traces").glob("case_*.json")]
        solver_only = all(t.get("mode") == "solver" for t in traces)
        cmd = [sys.executable, "main.py", "--mode", "solver"] if solver_only else [sys.executable, "main.py", "--replay"]
        print("reproduction command in the unzipped archive:", " ".join(cmd[1:]))
        r = subprocess.run(cmd + ["--out", str(csv_out)], cwd=tmp, env=env, capture_output=True, text=True)
        print(r.stdout.strip()[-400:], r.stderr.strip()[-400:])
        if (REPO / "output.csv").exists() and csv_out.exists():
            same = sha(csv_out) == sha(REPO / "output.csv")
            print(f"replay from the unzipped code.zip reproduces output.csv byte for byte: {same} (sha256 {sha(csv_out)[:16]})")


def check_output():
    from agent.contract import check_csv
    from agent.store import Store
    ids = Store().split["scored"]
    problems = check_csv(REPO / "output.csv", ids)
    print(f"output.csv: {len(problems)} problems; sha256 {sha(REPO / 'output.csv')}")
    for p in problems[:20]:
        print("  ", p)


KEYWORDS = ("orchestrate-december26", "are the campaigns working")


def stage_claude_export(src):
    """Copy the chats about this challenge from a claude.ai data export (zip, folder or conversations.json) into
    agent-trace/claude-ai/, one JSON file per conversation."""
    src = Path(src).expanduser()
    if src.is_dir():
        src = src / "conversations.json"
    if src.suffix == ".zip":
        z = zipfile.ZipFile(src)
        raw = z.read(next(n for n in z.namelist() if n.endswith("conversations.json")))
    else:
        raw = src.read_bytes()
    picked = [c for c in json.loads(raw) if any(k in json.dumps(c).lower() for k in KEYWORDS)]
    if not picked:
        sys.exit("no conversation in the export mentions this challenge")
    out = REPO / "agent-trace" / "claude-ai"
    out.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(picked):
        (out / f"{c.get('uuid') or i}.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"staged {len(picked)} conversation(s):", [c.get("name") for c in picked])
    return len(picked)


def redact(paths):
    """Replace every secret match with [REDACTED] in place; returns the number replaced."""
    n = 0
    for p in paths:
        try:
            text = Path(p).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        new, k = SECRET.subn("[REDACTED]", text)
        if k:
            Path(p).write_text(new, encoding="utf-8")
            n += k
    return n


def build_transcript(export=None):
    staged = stage_claude_export(export) if export else 0
    trace_dir = REPO / "agent-trace"
    files = [p for p in trace_dir.rglob("*") if p.is_file()] if trace_dir.exists() else []
    if not files:
        sys.exit("agent-trace/ is empty: export the coding sessions into agent-trace/<tool>/ first (see agent_trace_instructions.md)")
    redacted = redact(files)
    if staged:
        import time
        with open(REPO / "log.txt", "a", encoding="utf-8", newline="\n") as f:
            f.write(f"\n## [{time.strftime('%Y-%m-%dT%H:%M:%S%z')}] Transcript export\n\nUser Prompt:\n(Packaging step; no prompt.)\n\n"
                    f"Agent Response Summary:\nagent-trace/claude-ai/ holds {staged} claude.ai conversation(s) about this challenge, "
                    "selected from the claude.ai data export (conversations.json: readable JSON messages; the hosted coding session "
                    f"has no local JSONL). {redacted} secret(s) replaced with [REDACTED].\n\nActions:\n"
                    "- python3 code/scripts/package.py transcript <export>\n\nContext:\ntool=claude.ai data export\n")
    print(f"redacted {redacted} secret(s)")
    hits = scan(files + [REPO / "log.txt"])
    if hits:
        sys.exit("redact these before packaging:\n" + "\n".join(hits))
    for name in ("agent-trace.zip", "chat_transcript.zip"):
        (REPO / name).unlink(missing_ok=True)
    subprocess.run([sys.executable, "-m", "zipfile", "-c", "agent-trace.zip", "agent-trace/"], cwd=REPO, check=True)
    subprocess.run([sys.executable, "-m", "zipfile", "-t", "agent-trace.zip"], cwd=REPO, check=True)
    subprocess.run([sys.executable, "-m", "zipfile", "-c", "chat_transcript.zip", "log.txt", "agent-trace.zip"], cwd=REPO, check=True)
    print(zipfile.ZipFile(REPO / "chat_transcript.zip").namelist())


if __name__ == "__main__":
    {"code": build_code, "output": check_output, "transcript": build_transcript}[sys.argv[1]](*sys.argv[2:3])
