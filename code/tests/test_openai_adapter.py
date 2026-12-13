"""OpenAI Responses adapter: request and response conversion (no network)."""
import json

from agent import llm


def test_request_conversion_keeps_tools_results_and_images():
    body = {"model": "gpt-6.2-sol", "max_tokens": 500, "temperature": 0,
            "system": [{"type": "text", "text": "rules", "cache_control": {"type": "ephemeral"}}],
            "tools": [{"name": "get_ad", "description": "d", "input_schema": {"type": "object", "properties": {}}, "cache_control": {}}],
            "tool_choice": {"type": "tool", "name": "get_ad"},
            "messages": [{"role": "user", "content": "plan this"},
                         {"role": "assistant", "content": [{"type": "text", "text": "looking"},
                                                           {"type": "tool_use", "id": "c1", "name": "get_ad", "input": {"ad_id": "ad_1"}}]},
                         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "{\"ok\":1}"},
                                                      {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAA"}},
                                                      {"type": "text", "text": "and this", "cache_control": {"type": "ephemeral"}}]}]}
    r = llm.to_responses(body)
    assert r["instructions"] == "rules" and "temperature" not in r and r["tool_choice"] == {"type": "function", "name": "get_ad"}
    assert r["tools"][0] == {"type": "function", "name": "get_ad", "description": "d", "parameters": {"type": "object", "properties": {}}, "strict": False}
    kinds = [i.get("type") or i["role"] for i in r["input"]]
    assert kinds == ["user", "assistant", "function_call", "function_call_output", "user"]
    assert json.loads(r["input"][2]["arguments"]) == {"ad_id": "ad_1"} and r["input"][3]["call_id"] == "c1"
    assert r["input"][4]["content"][0] == {"type": "input_image", "image_url": "data:image/jpeg;base64,AAA"}


def test_response_conversion_and_usage():
    out = llm.from_responses({"model": "gpt-6.2-sol", "status": "completed", "output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "content": [{"type": "output_text", "text": "ok"}]},
        {"type": "function_call", "call_id": "c9", "name": "submit_plan", "arguments": "{\"rationale\": \"x\"}"}],
        "usage": {"input_tokens": 1000, "input_tokens_details": {"cached_tokens": 800}, "output_tokens": 50,
                  "output_tokens_details": {"reasoning_tokens": 20}}})
    assert out["content"] == [{"type": "text", "text": "ok"}, {"type": "tool_use", "id": "c9", "name": "submit_plan", "input": {"rationale": "x"}}]
    assert out["stop_reason"] == "tool_use"
    assert out["usage"]["input_tokens"] == 200 and out["usage"]["cache_read_input_tokens"] == 800
    assert abs(llm.cost_usd("gpt-6.2-sol", out["usage"]) - (200 * 2 + 800 * 0.1 + 50 * 10) / 1e6) < 1e-12


def test_provider_routing():
    assert llm.provider("gpt-6.2-sol") == "openai" and llm.provider("claude-sonnet-5-5") == "anthropic"
