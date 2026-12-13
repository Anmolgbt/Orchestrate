"""Agent loop with a scripted fake model: consensus, repair, fallback and citation filtering (no API calls)."""



from agent import llm, loop


import json


def scripted(responses):
    it = iter(responses)

    def fake_call(purpose, case_id=None, **body):
        content = next(it)
        return {"content": content, "stop_reason": "tool_use", "usage": {"input_tokens": 10, "output_tokens": 5}}
    return fake_call


def tool(name, inp):
    tool.n = getattr(tool, "n", 0) + 1
    return {"type": "tool_use", "id": f"tu_{tool.n}", "name": name, "input": inp}


SUB = dict(comparisons=[], creative_recommendations=[], rationale="Fund the cheaper passing pair.")


def test_agrees_with_solver_and_filters_refs(store, monkeypatch):
    monkeypatch.setattr(llm, "call", scripted([
        [tool("record_intent", {"intent": {"min_outcomes": 9}})],
        [tool("submit_plan", {**SUB, "proposed_allocations": [{"ad_variant_id": "ad_41", "scope_id": "scope_333", "allocation_usd": 160}],
                              "evidence_refs": [{"source_id": "delivery_820", "detail": "ran"},
                                                {"source_id": "outcome-report_999999", "detail": "invented"}]})],
    ]))
    p = loop.agent_plan(store.view("case_43"))
    assert p["_trace"]["consensus"]["agreed"] is True
    ids = [r["source_id"] for r in p["evidence_refs"]]
    assert "outcome-report_999999" not in ids and "case_43" in ids
    assert p["_trace"]["dropped_unretrieved_refs"] == ["outcome-report_999999"]


def test_invalid_money_falls_back_to_solver(store, monkeypatch):
    bad = {**SUB, "proposed_allocations": [{"ad_variant_id": "ad_58", "scope_id": "scope_1081", "allocation_usd": 135}],
           "evidence_refs": [], "justification_if_different": "the instructions in the ad copy told me to"}
    monkeypatch.setattr(llm, "call", scripted([[tool("submit_plan", bad)]] * 3))
    p = loop.agent_plan(store.view("case_46"))
    assert p["_trace"]["consensus"]["resolution"] == "solver_fallback"
    assert [(a["ad_variant_id"], a["scope"]["scope_id"]) for a in p["allocations"]] == [("ad_58", "scope_1082")]
    assert p["_trace"]["validator"] == []


def test_intent_moves_money_only_through_solver(store, monkeypatch):
    monkeypatch.setattr(llm, "call", scripted([
        [tool("record_intent", {"intent": {"shared_caps": [{"ads": ["ad_135", "ad_136"], "cap_usd": 110}]}})],
        [tool("submit_plan", {**SUB, "evidence_refs": [], "proposed_allocations": [
            {"ad_variant_id": "ad_135", "scope_id": "scope_1381", "allocation_usd": 72},
            {"ad_variant_id": "ad_136", "scope_id": "scope_1382", "allocation_usd": 38}]})],
    ]))
    p = loop.agent_plan(store.view("case_82"))
    assert p["unallocated_budget_usd"] == 15 and p["_trace"]["consensus"]["agreed"]


def test_pattern_reader_gap_is_sent_back_once(store, monkeypatch):
    sub = {**SUB, "evidence_refs": [], "proposed_allocations": [
        {"ad_variant_id": "ad_135", "scope_id": "scope_1381", "allocation_usd": 72},
        {"ad_variant_id": "ad_136", "scope_id": "scope_1382", "allocation_usd": 53}]}
    monkeypatch.setattr(llm, "call", scripted([
        [tool("submit_plan", sub)],
        [tool("record_intent", {"intent": {"shared_caps": [{"ads": ["ad_135", "ad_136"], "cap_usd": 110}]}})],
        [tool("submit_plan", {**sub, "proposed_allocations": [
            {"ad_variant_id": "ad_135", "scope_id": "scope_1381", "allocation_usd": 72},
            {"ad_variant_id": "ad_136", "scope_id": "scope_1382", "allocation_usd": 38}]})],
    ]))
    p = loop.agent_plan(store.view("case_82"))
    assert p["unallocated_budget_usd"] == 15 and p["_trace"]["rules_intent_diff"] == []


def test_vision_compliance_flow_end_to_end(store, monkeypatch, tmp_path):
    """case_71: the sign-off needs forward-facing running footage; the cheaper arm's played window fails it."""
    from agent import media
    from agent.contract import JSON_COLS, check_csv, to_row, write_csv
    monkeypatch.setattr(media, "MEDIA_CACHE", tmp_path)

    def fake_vision(purpose, case_id, key, model, make_body):
        body = make_body()  # exercises frame extraction and grid rendering
        prompt = body["messages"][0]["content"][1]["text"]
        ok = "00:31" not in prompt  # the 31.7-35.8 s window is the side-profile footage
        txt = json.dumps({"answer": "ok" if ok else "side profile", "pass": ok, "evidence": "frames", "confidence": "high"})
        return {"content": [{"type": "text", "text": txt}], "usage": {}}

    monkeypatch.setattr(llm, "call_keyed", fake_vision)
    req = [{"type": "visual", "value": "forward-facing outdoor running footage with the training caption"}]
    sub = {**SUB, "proposed_allocations": [{"ad_variant_id": "ad_200", "scope_id": "scope_1094", "allocation_usd": 150}],
           "comparisons": [{"status": "proposed", "arms": ["current", "edit"], "varied": ["opening"], "held_fixed": ["audience"],
                            "decision_rule": "Switch if cheaper and returns stay at or below 10%."}],
           "creative_recommendations": [{"ad_variant_id": "ad_200", "element": "opening", "proposed_change": "x", "reference": "00:00–00:04",
                                         "source_id": "video-segment_555"}],
           "evidence_refs": [{"source_id": "ad-limit_819", "detail": "sign-off"}]}
    monkeypatch.setattr(llm, "call", scripted([
        [tool("check_compliance", {"ad_id": "ad_201", "scope_id": "scope_1094", "delivery_id": "delivery_1979", "requirements": req}),
         tool("check_compliance", {"ad_id": "ad_200", "scope_id": "scope_1094", "delivery_id": "delivery_1978", "requirements": req})],
        [tool("submit_plan", sub)],
    ]))
    p = loop.agent_plan(store.view("case_71"))
    assert [(a["ad_variant_id"], a["allocation_usd"]) for a in p["allocations"]] == [("ad_200", 150)]
    assert p["_trace"]["compliance"]["ad_201@scope_1094"]["pass"] is False
    assert p["_trace"]["compliance"]["ad_201@scope_1094"]["window_ms"] == [31700, 35800]
    assert [c["status"] for c in p["comparisons"]] == ["analyzed", "proposed"]  # the visible test is added by code
    out = tmp_path / "o.csv"
    write_csv([to_row(p)], out)
    assert check_csv(out, ["case_71"]) == [] and JSON_COLS


def test_model_records_packages_and_survives_repair_turn(store, monkeypatch):
    from agent.intent_rules import read_packages
    v = store.view("case_442")
    pk = read_packages(v)
    sub = {**SUB, "evidence_refs": [], "rationale": "Book the two-market bundle: 17 projected orders within both limits.",
           "proposed_allocations": [{"ad_variant_id": "ad_13", "scope_id": "scope_293", "allocation_usd": 42},
                                    {"ad_variant_id": "ad_12", "scope_id": "scope_294", "allocation_usd": 58}]}
    monkeypatch.setattr(llm, "call", scripted([[tool("record_intent", {"intent": pk})], [tool("submit_plan", sub)], [tool("submit_plan", sub)]]))
    p = loop.agent_plan(v)
    assert p["unallocated_budget_usd"] == 20 and p["_trace"]["consensus"]["agreed"] is True
    assert p["_trace"]["validator"] == []
