"""Gemini native path and the Chat Completions gateway path: request and response conversion, quota stop, unpriced-model guard (no network)."""
import io
import json
import urllib.error
import urllib.request

import pytest

from agent import llm

BODY = {"model": "gemini-3.8-flash", "max_tokens": 500, "temperature": 0,
        "system": [{"type": "text", "text": "rules", "cache_control": {"type": "ephemeral"}}],
        "tools": [{"name": "get_ad", "description": "d", "input_schema": {"type": "object", "properties": {}}}],
        "tool_choice": {"type": "tool", "name": "get_ad"},
        "messages": [{"role": "user", "content": "plan this"},
                     {"role": "assistant", "content": [{"type": "text", "text": "looking"},
                                                       {"type": "tool_use", "id": "c1", "name": "get_ad", "input": {"ad_id": "ad_1"}}]},
                     {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "{\"ok\":1}"},
                                                  {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAA"}},
                                                  {"type": "text", "text": "and this"}]}]}


def test_gemini_routes_to_chat_and_converts_request():
    assert llm.provider("gemini-3.8-flash") == "gemini" and llm.KEY_VAR["gemini"] == "GEMINI_API_KEY"
    r = llm.to_chat(BODY)
    assert [m["role"] for m in r["messages"]] == ["system", "user", "assistant", "tool", "user"]
    assert r["messages"][0]["content"] == "rules" and r["max_tokens"] == 8500 and r["temperature"] == 0
    call = r["messages"][2]["tool_calls"][0]
    assert call["id"] == "c1" and json.loads(call["function"]["arguments"]) == {"ad_id": "ad_1"}
    assert r["messages"][3] == {"role": "tool", "tool_call_id": "c1", "content": "{\"ok\":1}"}
    assert r["messages"][4]["content"][0] == {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,AAA"}}
    assert r["tools"][0]["function"]["name"] == "get_ad" and r["tool_choice"] == {"type": "function", "function": {"name": "get_ad"}}
    gpt = llm.to_chat({**BODY, "model": "gpt-6-luna"})
    assert "max_completion_tokens" in gpt and "temperature" not in gpt


def test_chat_response_conversion():
    r = llm.from_chat({"model": "gemini-3.8-flash", "choices": [{"finish_reason": "tool_calls", "message": {
        "content": None, "tool_calls": [{"id": "", "function": {"name": "get_ad", "arguments": "{\"ad_id\": \"ad_2\"}"}}]}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 40}}})
    assert r["content"] == [{"type": "tool_use", "id": "call_0", "name": "get_ad", "input": {"ad_id": "ad_2"}}]
    assert r["stop_reason"] == "tool_use" and r["usage"]["input_tokens"] == 60 and r["usage"]["cache_read_input_tokens"] == 40


def test_unpriced_model_is_refused_under_a_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(llm, "BUDGET_USD", 5.0)
    monkeypatch.setattr(llm, "_create", lambda body: pytest.fail("must not call"))
    with pytest.raises(llm.BudgetExceeded, match="no price"):
        llm.call("t", model="gemini-unknown", max_tokens=10, messages=[{"role": "user", "content": "q"}])



class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_native_gemini_call_header_signatures_and_tool_names(monkeypatch):
    seen = []

    def fake_urlopen(req, timeout=None, context=None):
        seen.append(req)
        return _Resp(json.dumps({"modelVersion": "gemini-3.8-flash", "candidates": [{"finishReason": "STOP", "content": {"role": "model", "parts": [
            {"functionCall": {"name": "get_ad", "args": {"ad_id": "ad_2"}}, "thoughtSignature": "SIG1"}]}}],
            "usageMetadata": {"promptTokenCount": 100, "cachedContentTokenCount": 40, "candidatesTokenCount": 5, "thoughtsTokenCount": 7}}).encode())

    monkeypatch.setenv("GEMINI_API_KEY", "AQ.testkey")
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = llm._create({**BODY, "messages": BODY["messages"][:1]})
    hdrs = {k.lower(): v for k, v in seen[0].header_items()}
    assert hdrs["x-goog-api-key"] == "AQ.testkey" and "authorization" not in hdrs
    assert seen[0].full_url.endswith("/v1beta/models/gemini-3.8-flash:generateContent")
    sent = json.loads(seen[0].data)
    assert sent["systemInstruction"]["parts"][0]["text"] == "rules" and "temperature" not in sent["generationConfig"]
    assert sent["tools"][0]["functionDeclarations"][0]["parametersJsonSchema"] == {"type": "object", "properties": {}}
    assert sent["toolConfig"]["functionCallingConfig"] == {"mode": "ANY", "allowedFunctionNames": ["get_ad"]}
    use = r["content"][0]
    assert use["type"] == "tool_use" and use["name"] == "get_ad" and use["thought_signature"] == "SIG1" and use["id"].startswith("gc_")
    assert r["stop_reason"] == "tool_use" and r["usage"]["input_tokens"] == 60 and r["usage"]["output_tokens"] == 12
    # next turn: the signature goes back on the call, and the result is named after the call it answers
    nxt = llm.to_gemini({"model": "gemini-3.8-flash", "messages": [
        {"role": "user", "content": "plan"}, {"role": "assistant", "content": r["content"]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": use["id"], "content": "[1, 2]"},
                                     {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAA"}}]}]})
    assert [c["role"] for c in nxt["contents"]] == ["user", "model", "user"]
    assert nxt["contents"][1]["parts"][0] == {"functionCall": {"name": "get_ad", "args": {"ad_id": "ad_2"}}, "thoughtSignature": "SIG1"}
    assert nxt["contents"][2]["parts"][0] == {"functionResponse": {"name": "get_ad", "response": {"result": [1, 2]}}}
    assert nxt["contents"][2]["parts"][1] == {"inlineData": {"mimeType": "image/png", "data": "AAA"}}


def test_daily_quota_stops_live_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(llm, "SPEND_FILE", tmp_path / "spend.json")
    monkeypatch.setattr(llm, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(llm, "_exhausted", llm.threading.Event())
    sent = []

    def fake_urlopen(req, timeout=None, context=None):
        sent.append(req)
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {},
                                     io.BytesIO(b'{"error": {"details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}}'))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    msg = lambda i: dict(model="gemini-3.8-flash", max_tokens=10, messages=[{"role": "user", "content": f"q{i}"}])
    with pytest.raises(llm.BudgetExceeded):
        llm.call("t", **msg(1))
    with pytest.raises(llm.BudgetExceeded):  # later calls fail fast without a request
        llm.call("t", **msg(2))
    assert len(sent) == 1
