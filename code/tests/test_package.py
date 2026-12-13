"""Transcript packaging: only this challenge's chats are staged from a claude.ai export, and keys are redacted."""
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package  # noqa: E402


def test_export_staging_selects_challenge_chats_and_redacts(tmp_path, monkeypatch):
    monkeypatch.setattr(package, "REPO", tmp_path)
    convs = [{"uuid": "a1", "name": "build", "chat_messages": [{"text": "cd hackerrank-orchestrate-december26; key AQ." + "x" * 40}]},
             {"uuid": "b2", "name": "unrelated", "chat_messages": [{"text": "recipe for dal"}]}]
    export = tmp_path / "data-export.zip"
    with zipfile.ZipFile(export, "w") as z:
        z.writestr("conversations.json", json.dumps(convs))
    assert package.stage_claude_export(export) == 1
    staged = list((tmp_path / "agent-trace" / "claude-ai").iterdir())
    assert [p.name for p in staged] == ["a1.json"]
    assert package.redact(staged) == 1 and not package.scan(staged)
    assert "[REDACTED]" in json.loads(staged[0].read_text())["chat_messages"][0]["text"]
