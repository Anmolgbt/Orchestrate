"""Check the environment before a paid run: Python packages, ffmpeg, dataset, API key, and one tiny live call per
model (text, tool use and an image). Prints PASS/FAIL per check; exits non-zero on any FAIL.

  python3 code/scripts/preflight.py            # everything
  python3 code/scripts/preflight.py --offline  # skip the live API calls
"""
import base64
import io
import os
import shutil
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))


def main():
    from main import load_env
    load_env()
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"{'PASS' if cond else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

    check("python >= 3.10", sys.version_info >= (3, 10), sys.version.split()[0])
    for mod in ("anthropic", "PIL", "pytest"):
        try:
            __import__(mod)
            check(f"import {mod}", True)
        except ImportError as e:
            check(f"import {mod}", False, str(e))
    check("ffmpeg and ffprobe on PATH", shutil.which("ffmpeg") and shutil.which("ffprobe"))
    from agent.store import DATA_DIR, Store
    s = Store()
    check("dataset loads", len(s.split["scored"]) == 500 and len(s.split["samples"]) == 37, str(DATA_DIR))
    from agent import llm
    name = llm.KEY_VAR[llm.provider(llm.AGENT_MODEL)]
    key = os.environ.get(name, "")
    check(f"{name} set (agent model {llm.AGENT_MODEL})", bool(key), "set it in the shell or code/.env" if not key else f"…{key[-4:]}")
    if "--offline" in sys.argv or not key:
        return 0 if ok else 1

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(buf, "JPEG")
    img = base64.b64encode(buf.getvalue()).decode()
    tool = {"name": "answer", "description": "Return the answer.", "input_schema": {"type": "object", "properties": {"color": {"type": "string"}}, "required": ["color"]}}
    for role, model in [("agent", llm.AGENT_MODEL), ("escalation", llm.ESCALATION_MODEL), ("vision", llm.VISION_MODEL), ("judge", llm.JUDGE_MODEL)]:
        try:
            body = dict(model=model, max_tokens=50, temperature=0, tools=[tool], tool_choice={"type": "tool", "name": "answer"},
                        messages=[{"role": "user", "content": [
                            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}},
                            {"type": "text", "text": "What colour is this square? Use the answer tool."}]}])
            r = llm._create(body)  # same path as the agent, including the no-temperature retry
            used = [b for b in r["content"] if b["type"] == "tool_use"]
            check(f"{role} model {model}: text+image+tool call", bool(used), f"answer={used[0]['input'] if used else None}")
        except Exception as e:  # noqa: BLE001 - report any failure and keep checking the rest
            body = getattr(e, "body", None)  # the provider's own reason (e.g. key, project or quota problem)
            check(f"{role} model {model}", False, f"{type(e).__name__}: {str(e)[:200]}" + (f" | {str(body)[:400]}" if body else ""))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
