"""The spending cap: no live call once cumulative live spend reaches the cap; cache hits stay free."""
import pytest

from agent import llm


def test_cap_blocks_new_calls_but_not_cache_hits(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(llm, "SPEND_FILE", tmp_path / "spend.json")
    monkeypatch.setattr(llm, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(llm, "BUDGET_USD", 1.0)
    calls = []

    def fake_create(body):
        calls.append(body)
        return {"content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn", "model": body["model"],
                "usage": {"input_tokens": 0, "output_tokens": 60_000}}  # $0.30 at gpt-6.1-terra prices

    monkeypatch.setattr(llm, "_create", fake_create)
    msg = lambda i: dict(model="gpt-6.1-terra", max_tokens=10, messages=[{"role": "user", "content": f"q{i}"}])
    llm.call("t", **msg(1))
    assert abs(llm.spent_usd() - 0.30) < 1e-9
    with pytest.raises(llm.BudgetExceeded):  # 0.30 >= 1.0 - 0.5 margin? no: 0.30 < 0.5, so a second call runs first
        llm.call("t", **msg(2))
        llm.call("t", **msg(3))
    assert len(calls) == 2  # the third was refused before any request was sent
    llm.call("t", **msg(1))  # cached: still served, costs nothing
    assert len(calls) == 2
