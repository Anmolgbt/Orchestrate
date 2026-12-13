"""Tool layer checks that need no API: schemas are valid JSON Schema, every non-vision handler runs on every case,
and the first agent request is well formed (cache breakpoints, alternation, block shapes)."""
import json

from jsonschema import Draft202012Validator

from agent import llm, loop
from agent.tools import TOOLS, Ctx, run_tool


def test_tool_schemas_are_valid():
    names = [t["name"] for t in TOOLS]
    assert len(names) == len(set(names))
    for t in TOOLS:
        Draft202012Validator.check_schema(t["input_schema"])
        assert t["description"] and t["input_schema"]["type"] == "object"


def test_every_handler_runs_on_every_case(store):
    for cid in store.split["scored"] + store.split["samples"]:
        ctx = Ctx(store.view(cid))
        ov = json.loads(run_tool(ctx, "get_case_overview", {}))
        assert "error" not in ov, (cid, ov)
        c = ov["candidates"][0]
        d = c["deliveries"][0]
        for name, args in [("get_deliveries", {"scope_id": c["scope"]}), ("get_reports", {"delivery_id": d}),
                           ("get_limits", {"scope_id": c["scope"]}), ("get_ad", {"ad_id": c["ad"]}),
                           ("get_ab_test", {"delivery_id": d}), ("get_video_segments", {"delivery_id": d}),
                           ("search_peer_ads", {}), ("decision_flip", {"ad_id": c["ad"], "scope_id": c["scope"]}),
                           ("estimate_test", {"media_per_arm_usd": 20, "one_time_fees_usd": 5, "rollout_usd": 10,
                                              "required_per_arm": 15, "assigned_per_arm_per_day": 7, "available_per_arm": 20,
                                              "review_days": 2, "start_date": ctx.view.as_of, "result_deadline": ctx.view.req["decision_deadline"]}),
                           ("record_intent", {"intent": {"min_outcomes": 1}, "required_outputs": ["proposed_test"]}),
                           ("check_compliance", {"ad_id": c["ad"], "scope_id": c["scope"], "requirements": [
                               {"type": "cta", "value": "Shop Now"}, {"type": "media_type", "value": "image"},
                               {"type": "copy_phrase", "value": "the"}]})]:
            out = json.loads(run_tool(ctx, name, args))
            assert not (isinstance(out, dict) and str(out.get("error", "")).startswith(("KeyError", "TypeError", "ValueError",
                                                                                        "AttributeError", "IndexError"))), (cid, name, out)


def test_first_request_is_well_formed(store, monkeypatch):
    seen = {}

    def fake(purpose, case_id=None, **body):
        seen.update(body)
        raise StopIteration  # stop after capturing the first request

    monkeypatch.setattr(llm, "call", fake)
    try:
        loop.agent_plan(store.view("case_71"))
    except StopIteration:
        pass
    marks = json.dumps(seen).count('"cache_control"')
    assert 1 <= marks <= 4
    assert seen["messages"][0]["role"] == "user" and seen["model"] == llm.AGENT_MODEL
    assert seen["tools"][-1]["cache_control"] == {"type": "ephemeral"}
    assert all(set(t) <= {"name", "description", "input_schema", "cache_control"} for t in seen["tools"])


def test_echoed_blocks_are_whitelisted():
    blk = llm._echo({"type": "tool_use", "id": "t1", "name": "x", "input": {}, "caller": {"type": "direct"}, "toolset_name": None})
    assert blk == {"type": "tool_use", "id": "t1", "name": "x", "input": {}}
    assert llm._echo({"type": "text", "text": "hi", "citations": None}) == {"type": "text", "text": "hi"}
