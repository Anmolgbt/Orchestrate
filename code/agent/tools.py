"""Tool schemas and handlers for the agent loop. Every handler reads through the case's AsOfView (cutoff firewall),
returns compact JSON with record ids, and is logged to the trace with the ids it returned."""
import json
import math

from . import media
from .intent_rules import read_intent
from .finalize import analyze_ab, benchmark_check, test_feasibility, watchlist
from .limits import has_creative_conditions, limit_in_force, spend_cap
from .metrics import candidate_metrics, flip_margin, max_bad_events, wilson
from .planner import norm_intent, solve, validate


class Ctx:
    def __init__(self, view):
        self.view = view
        self.intent = norm_intent({"verify_creatives": True})  # agent mode can verify creatives, so sign-offs fail closed
        self.required_outputs = []
        self.compliance = {}  # (ad, scope) -> verdict
        self.calls = []
        self.test_estimates = []
        self.repair = None


def _metrics_table(ctx):
    v = ctx.view
    rows = []
    for m in candidate_metrics(v, ctx.intent):
        lim = limit_in_force(v, m["scope"]["scope_id"], m["ad_variant_id"])
        cap = spend_cap(lim, m)
        rows.append({
            "ad": m["ad_variant_id"], "scope": m["scope"]["scope_id"], "spend": m["spend_usd"],
            "outcomes": m["qualifying_outcomes"], "primary": [m["primary"]["value"], m["primary"]["status"]],
            "secondary": [m["secondary"]["value"], m["secondary"]["status"], m.get("_num"), m.get("_den")],
            "meets_limit": m["secondary"]["meets_limit"], "deliveries": m["_deliveries"],
            "outcome_reports": m["_outcome_reports"], "secondary_reports": m["_secondary_reports"],
            "limit_in_force": None if lim is None else {"id": lim["limit_id"], "cap_usd": None if cap == math.inf else round(cap, 2),
                                                         "reason": lim["reason"], "creative_conditions": has_creative_conditions(lim)},
        })
    return rows


def get_case_overview(ctx, _):
    v, r = ctx.view, ctx.view.req
    scopes = [{k: s[k] for k in ("scope_id", "eligible", "max_spend_usd", "country", "region", "audience", "platform",
                                  "channel", "device", "os", "language", "age_band")} for s in v.scopes()]
    other = [{"scope": d["scope_id"], "ad": d["ad_id"], "delivery": d["delivery_id"], "date": d["delivery_date"], "spend": d["spend_usd"]}
             for s in v.scopes() if s["eligible"] != 1 for d in v.deliveries(scope_id=s["scope_id"])]
    mets = candidate_metrics(v, ctx.intent)
    dels = [d for m in mets for d in m["_deliveries"]]
    allocs, unalloc, _, excluded = solve(v, mets, ctx.intent, ctx.compliance)
    return {
        "request": {k: r[k] for k in ("case_id", "campaign_id", "question", "as_of", "decision_deadline", "budget_usd", "objective",
                                      "success_event", "outcome_value_usd", "incentive_cost_usd", "secondary_metric",
                                      "secondary_operator", "secondary_limit_pct")},
        "brief": v.brief(),
        "scopes": scopes,
        "candidates": _metrics_table(ctx),
        "deliveries_in_ineligible_scopes": other,
        "ab_tests": list(v.ab_tests_for(dels)),
        "deliveries_with_video_segments": [d for d in dels if v.segments(d)],
        "peer_ads": [a["ad_id"] for a in v.peer_ads()],
        "campaign_ads": [{"ad": a["ad_id"], "cta": a["cta"], "media": media.kind(a)} for a in v.campaign_ads() if a["ad_source"] == "campaign"],
        "pattern_reader_hints": read_intent(v),
        "what_would_change_the_plan": [w["text"] for w in watchlist(v, mets, allocs)],
        "solver_default_plan": {"allocations": [[a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]] for a in allocs],
                                "unallocated": unalloc, "not_funded": {f"{a}@{s}": w for (a, s), w in excluded.items()}},
    }


def get_deliveries(ctx, a):
    v = ctx.view
    rows = v.deliveries(scope_id=a.get("scope_id"), ad_id=a.get("ad_id")) if (a.get("scope_id") or a.get("ad_id")) else []
    return [{k: d[k] for k in ("delivery_id", "scope_id", "ad_id", "delivery_date", "impressions", "clicks", "interactions",
                               "video_starts", "spend_usd")} for d in rows]


def get_reports(ctx, a):
    v, d = ctx.view, a["delivery_id"]
    if not v.delivery(d):
        return {"error": f"{d} is not visible at the cutoff"}
    return {
        "outcome_reports": [{k: r[k] for k in ("report_id", "event", "stage", "count", "reported_on", "settles_on", "measurement_definition")}
                            for r in sorted(v.outcome_reports(d), key=lambda r: (r["event"], r["reported_on"]))],
        "secondary_reports": [{k: r[k] for k in ("report_id", "metric", "numerator", "denominator", "window_days", "reported_on", "settles_on")}
                              for r in sorted(v.secondary_reports(d), key=lambda r: (r["metric"], r["reported_on"]))],
        "note": "Only the latest snapshot per delivery and event counts; later snapshots replace earlier ones.",
    }


def get_limits(ctx, a):
    v = ctx.view
    rows = v.limits(a["scope_id"], a.get("ad_id"))
    live = {limit_in_force(v, a["scope_id"], ad)["limit_id"] for ad in {l["ad_id"] for l in rows}} if rows else set()
    return [{**{k: l[k] for k in ("limit_id", "scope_id", "ad_id", "max_spend_usd", "remaining_capacity", "effective_on",
                                  "reported_on", "reason")}, "in_force": l["limit_id"] in live} for l in rows]


def get_ad(ctx, a):
    ad = ctx.view.ad(a["ad_id"])
    if not ad:
        return {"error": "unknown ad"}
    out = {k: ad[k] for k in ("ad_id", "campaign_id", "brand", "ad_source", "ad_copy", "cta", "media_path")}
    out["media"] = media.kind(ad)
    if out["media"] == "video":
        out["duration"] = media.mmss(media.duration_ms(media.DATA_DIR / ad["media_path"]))
    if a.get("describe") and out["media"] != "text_only":
        out["creative_index"] = media.describe(ctx.view, ad["ad_id"])
    return out


def inspect_creative(ctx, a):
    return media.inspect(ctx.view, a["ad_id"], a["question"], a.get("start_ms"), a.get("end_ms"), a.get("crop_pct"))


def _played_window(v, delivery_id):
    segs = v.segments(delivery_id) if delivery_id else []
    return (min(s["segment_start_ms"] for s in segs), max(s["segment_end_ms"] for s in segs)) if segs else (None, None)


def check_compliance(ctx, a):
    """Verify a limit's creative conditions against one ad. CTA/media/copy checks are exact (code);
    visual checks go to the vision model on the frames that actually played (or the image / crop)."""
    v = ctx.view
    ad = v.ad(a["ad_id"])
    kind = media.kind(ad)
    s, e = (a.get("start_ms"), a.get("end_ms"))
    if a.get("delivery_id") and s is None:
        s, e = _played_window(v, a["delivery_id"])
    results = []
    for req in a.get("requirements", []):
        t, val = req.get("type"), req.get("value")
        if t == "cta":
            ok = (ad["cta"] or "").strip().lower() == str(val).strip().lower()
            results.append({"requirement": req, "pass": ok, "evidence": f"CTA is {ad['cta']!r}"})
        elif t == "media_type":
            ok = kind == val
            results.append({"requirement": req, "pass": ok, "evidence": f"media is {kind}"})
        elif t in ("copy_phrase", "forbidden_copy"):
            hit = str(val).lower() in (ad["ad_copy"] or "").lower()
            results.append({"requirement": req, "pass": hit if t == "copy_phrase" else not hit,
                            "evidence": f"copy {'contains' if hit else 'does not contain'} {val!r}"})
        else:  # visual / forbidden_visual
            q = (f"Requirement: {val}. Is this requirement satisfied by what is visible?" if t == "visual"
                 else f"Forbidden element: {val}. Is this element ABSENT (pass=true) or present (pass=false)?")
            ans = media.inspect(v, ad["ad_id"], q, s, e, req.get("crop_pct"))
            results.append({"requirement": req, "pass": ans.get("pass"), "evidence": ans.get("evidence"),
                            "confidence": ans.get("confidence"), "window": ans.get("window")})
    passed = None if any(r["pass"] is None for r in results) else all(r["pass"] for r in results)
    verdict = {"pass": passed, "limit_id": a.get("limit_id"), "reason": "; ".join(f"{r['requirement'].get('value')}: "
               f"{'ok' if r['pass'] else 'FAIL' if r['pass'] is False else 'unclear'} ({r['evidence']})" for r in results)[:600],
               "window_ms": [s, e] if s is not None else None}
    if a.get("scope_id"):
        ctx.compliance[(ad["ad_id"], a["scope_id"])] = verdict
    return {"verdict": verdict, "results": results}


def get_ab_test(ctx, a):
    v = ctx.view
    tests = v.ab_tests_for([a["delivery_id"]]) if a.get("delivery_id") else {}
    if a.get("comparison_id"):
        rows = v.s.ab_by_id.get(a["comparison_id"], [])
        tests = v.ab_tests_for([r["delivery_id"] for r in rows])
    out = []
    for cid, rows in tests.items():
        res = analyze_ab(v, cid, rows)
        out.append({"comparison_id": cid,
                    "rows": [{k: r[k] for k in ("arm_id", "delivery_id", "assignment_method", "changed_element", "held_fixed", "reported_on")} for r in rows],
                    "arms": [{k: x[k] for k in ("arm_id", "ads", "deliveries", "spend", "outcomes", "cpo", "p_status", "num", "den", "rate",
                                                "s_status", "meets", "reports")} for x in res["_arms"]],
                    "arm_diff": res["_diff"], "single_element_isolated": res["_single_change"],
                    "clean_pool_on_shared_scopes": [{k: x[k] for k in ("arm_id", "spend", "outcomes", "cpo", "num", "den", "rate", "meets")}
                                                    for x in res["_clean_pool"] or []],
                    "held_fixed_recorded": res["held_fixed"],
                    "note": "arm_diff comes from the catalog, played windows and assignment, not from the test's label. Credit one "
                            "element only if single_element_isolated is true."})
    return out or {"error": "no completed comparison visible at the cutoff for that id"}


def get_video_segments(ctx, a):
    out = []
    for s in ctx.view.segments(a["delivery_id"]):
        st, en = s["playbacks_at_start"], s["playbacks_at_end"]
        out.append({"segment_report_id": s["segment_report_id"], "window": f"{media.mmss(s['segment_start_ms'])}–{media.mmss(s['segment_end_ms'])}",
                    "start_ms": s["segment_start_ms"], "end_ms": s["segment_end_ms"], "playbacks_at_start": st, "playbacks_at_end": en,
                    "drop_off_pct": round(100 * (st - en) / st, 2) if st else None, "cta_clicks": s["cta_clicks"],
                    "cta_per_100_starts": round(100 * s["cta_clicks"] / st, 2) if st and s["cta_clicks"] is not None else None,
                    "reported_on": s["reported_on"]})
    return out


def search_peer_ads(ctx, _):
    v = ctx.view
    out = []
    for ad in v.peer_ads():
        dels = v.deliveries(ad_id=ad["ad_id"])
        out.append({"ad_id": ad["ad_id"], "brand": ad["brand"], "copy": ad["ad_copy"], "cta": ad["cta"], "media": media.kind(ad),
                    "deliveries": [{"delivery_id": d["delivery_id"], "scope_id": d["scope_id"], "date": d["delivery_date"],
                                    "spend": d["spend_usd"], **get_reports(ctx, {"delivery_id": d["delivery_id"]})} for d in dels]})
    return out


def estimate_test(ctx, a):
    """Test cost and timing (see finalize.test_feasibility); optional two-proportion power calculation."""
    out = test_feasibility(ctx.view.req["budget_usd"], float(a["rollout_usd"]), a.get("media_per_arm_usd", 0), a.get("one_time_fees_usd", 0),
                           a.get("total_quote_usd", 0), int(a.get("arms", 2)), a.get("required_per_arm"), a.get("available_per_arm"),
                           a.get("assigned_per_arm_per_day"), a.get("review_days", 0), a.get("start_date"), a.get("result_deadline"))
    if a.get("baseline_rate_pct") is not None and a.get("min_detectable_lift_pct") is not None:
        p1 = float(a["baseline_rate_pct"]) / 100
        p2 = p1 * (1 + float(a["min_detectable_lift_pct"]) / 100)
        pbar = (p1 + p2) / 2
        n = ((1.96 * math.sqrt(2 * pbar * (1 - pbar)) + 0.8416 * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2) / ((p2 - p1) ** 2)
        out["sample_per_arm_for_80pct_power"] = math.ceil(n)
    ctx.test_estimates.append(out)
    return out


def compare_benchmark(ctx, a):
    return benchmark_check(ctx.view, a["delivery_id"])


def decision_flip(ctx, a):
    v = ctx.view
    mets = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in candidate_metrics(v, ctx.intent)}
    m = mets.get((a["ad_id"], a["scope_id"]))
    if not m:
        return {"error": "not a candidate pair"}
    s, op, lim = m["secondary"], v.req["secondary_operator"], v.req["secondary_limit_pct"]
    out = {"secondary": [s["value"], s["status"], m.get("_num"), m.get("_den")]}
    if s["status"] == "confirmed":
        out["max_bad_events_within_limit"] = max_bad_events(m["_den"], op, lim)
        out["additional_bad_events_to_flip"] = flip_margin(m)
        out["wilson_95_pct"] = wilson(m["_num"], m["_den"])
        out["rate_if_one_more_bad_event_same_denominator"] = round(100 * (m["_num"] + 1) / m["_den"], 2) if m["_den"] else None
    elif s["status"] == "pending" and m.get("_pending_den"):
        out["pending_denominator"] = m["_pending_den"]
        out["max_bad_events_that_would_pass"] = max_bad_events(m["_pending_den"], op, lim)
    others = [x for k, x in mets.items() if k != (a["ad_id"], a["scope_id"]) and x["primary"]["status"] == "confirmed"]
    if v.req["objective"] == "cost_per_outcome" and m["primary"]["value"] is not None and others:
        best = min(others, key=lambda x: x["primary"]["value"] or math.inf)
        out["best_other_cost_per_outcome"] = [best["ad_variant_id"], best["scope"]["scope_id"], best["primary"]["value"]]
        out["cost_per_outcome_gap"] = round(m["primary"]["value"] - (best["primary"]["value"] or 0), 2)
    return out


def record_intent(ctx, a):
    """Store the structured reading of the question, then return the solver's plan under it."""
    ctx.intent = norm_intent({**(a.get("intent") if isinstance(a.get("intent"), dict) else {}), "verify_creatives": True})
    ctx.required_outputs = a.get("required_outputs") or []
    mets = candidate_metrics(ctx.view, ctx.intent)
    allocs, unalloc, ranked, excluded = solve(ctx.view, mets, ctx.intent, ctx.compliance)
    proj = {f"{m['ad_variant_id']}@{m['scope']['scope_id']}": m["projections"] for m in mets if m.get("projections")}
    return {"intent_saved": ctx.intent,
            "solver_plan": {"allocations": [[x["ad_variant_id"], x["scope"]["scope_id"], x["allocation_usd"]] for x in allocs],
                            "unallocated": unalloc, "rank_order": [f"{m['ad_variant_id']}@{m['scope']['scope_id']}" for m in ranked],
                            "not_funded": {f"{x}@{y}": w for (x, y), w in excluded.items()}, "projections": proj},
            "validator": validate(ctx.view, mets, allocs, ctx.intent, ctx.compliance)}


HANDLERS = {f.__name__: f for f in [get_case_overview, get_deliveries, get_reports, get_limits, get_ad, inspect_creative,
                                     check_compliance, get_ab_test, get_video_segments, search_peer_ads, estimate_test,
                                     decision_flip, record_intent, compare_benchmark]}

_ID = {"type": "string"}
INTENT_SCHEMA = {
    "type": "object", "description": "Constraints read from the question and records. Omit fields that do not apply.",
    "properties": {
        "excluded_scopes": {"type": "array", "items": _ID, "description": "scopes closed or off-limits for this buy"},
        "excluded_ads": {"type": "array", "items": _ID},
        "only_scopes": {"type": "array", "items": _ID, "description": "restrict funding to these scopes"},
        "only_ads": {"type": "array", "items": _ID},
        "max_allocations": {"type": "integer", "description": "e.g. 1 for one slot / one product / a single booking"},
        "min_outcomes": {"type": "integer", "description": "minimum confirmed qualifying outcomes a pair needs to be funded"},
        "reserve_usd": {"type": "number", "description": "money explicitly held back from rollout (stays unallocated)"},
        "outcome_value_by_ad": {"type": "object", "additionalProperties": {"type": "number"},
                                "description": "value per qualifying outcome by ad when stated in the question or signed terms"},
        "shared_caps": {"type": "array", "items": {"type": "object", "properties": {
            "ads": {"type": "array", "items": _ID}, "scope_ids": {"type": "array", "items": _ID}, "cap_usd": {"type": "number"}},
            "required": ["ads", "cap_usd"]}, "description": "a cap shared by several ads; use the one in force at as_of"},
        "booking_options": {"type": "array", "items": {"type": "object", "properties": {
            "ad_variant_id": _ID, "scope_id": _ID, "price_usd": {"type": "number"}}, "required": ["ad_variant_id", "scope_id", "price_usd"]},
            "description": "indivisible full-price bookings/blocks/reservations: at most one is booked, at its full price"},
        "booking_rule": {"type": "string", "enum": ["max_projected_outcomes", "max_projected_net_value", "min_projected_cost_per_outcome"]},
        "packages": {"type": "array", "description": "fixed, non-proratable booking options that may fund several pairs at once",
                     "items": {"type": "object", "properties": {"name": {"type": "string"}, "items": {"type": "array", "items": {
                         "type": "object", "properties": {"ad_variant_id": _ID, "scope_id": _ID, "price_usd": {"type": "number"},
                                                          "outcomes": {"type": "number"}, "bad": {"type": "number"}, "den": {"type": "number"}},
                         "required": ["ad_variant_id", "scope_id", "price_usd"]}}}, "required": ["name", "items"]}},
        "package_conflicts": {"type": "array", "items": {"type": "array", "items": {"type": "string"}},
                              "description": "pairs of package names that cannot both be booked"},
        "package_limits": {"type": "object", "properties": {"combined_pct": {"type": "number"}, "per_market_pct": {"type": "number"}}},
        "creative_requirements": {"type": "array", "description": "creative conditions stated in the question (e.g. placement "
                                  "approval requires a given creative); covered pairs need a passing check_compliance verdict",
                                  "items": {"type": "object", "properties": {"requirement": {"type": "string"},
                                            "scope_ids": {"type": "array", "items": _ID}, "ads": {"type": "array", "items": _ID}},
                                            "required": ["requirement"]}},
        "require_positive_net": {"type": "boolean"},
        "notes": {"type": "string", "description": "one line: how you read the question"},
    }}

TOOLS = [
    {"name": "get_case_overview", "description": "Request, brief, scopes, the computed candidate metrics table (with report and limit ids), "
     "deliveries in ineligible scopes, A/B tests, segment availability, peers, and the solver's default plan.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "record_intent", "description": "Save your structured reading of the question (constraints that change where money may go) "
     "and the outputs it asks for. Returns the solver's plan under that intent. Call again to revise.",
     "input_schema": {"type": "object", "properties": {"intent": INTENT_SCHEMA, "required_outputs": {"type": "array", "items": {
         "type": "string", "enum": ["analyzed_comparison", "proposed_test", "test_pricing", "test_deadline", "creative_recommendation",
                                    "new_creative_brief", "forecast", "peer_benchmark", "timestamp", "image_detail", "copy_line",
                                    "decision_flip", "uncertainty"]}}}, "required": ["intent"]}},
    {"name": "get_deliveries", "description": "Deliveries (any scope, including ineligible and peer scopes) by scope_id or ad_id.",
     "input_schema": {"type": "object", "properties": {"scope_id": _ID, "ad_id": _ID}}},
    {"name": "get_reports", "description": "All visible outcome (funnel and qualifying) and secondary report snapshots for one delivery.",
     "input_schema": {"type": "object", "properties": {"delivery_id": _ID}, "required": ["delivery_id"]}},
    {"name": "get_limits", "description": "All limits published and effective by the cutoff for a scope (optionally one ad), with full reason text.",
     "input_schema": {"type": "object", "properties": {"scope_id": _ID, "ad_id": _ID}, "required": ["scope_id"]}},
    {"name": "get_ad", "description": "Ad copy, CTA, media type/duration. describe=true adds the cached creative index (tags or video timeline).",
     "input_schema": {"type": "object", "properties": {"ad_id": _ID, "describe": {"type": "boolean"}}, "required": ["ad_id"]}},
    {"name": "inspect_creative", "description": "Ask the vision model one question about an ad's image or video frames. For video, "
     "start_ms/end_ms restrict to a window (timestamps from the start of the original video). crop_pct=[left,top,right,bottom] in percent.",
     "input_schema": {"type": "object", "properties": {"ad_id": _ID, "question": {"type": "string"}, "start_ms": {"type": "integer"},
                      "end_ms": {"type": "integer"}, "crop_pct": {"type": "array", "items": {"type": "number"}}}, "required": ["ad_id", "question"]}},
    {"name": "check_compliance", "description": "Verify a sign-off's creative conditions for one (ad, scope). Requirement types: cta, "
     "media_type (text_only|image|video), copy_phrase, forbidden_copy, visual, forbidden_visual. Pass delivery_id to check only the "
     "footage that actually played in that delivery. The verdict is recorded and enforced by the solver (failing ads are not funded).",
     "input_schema": {"type": "object", "properties": {"ad_id": _ID, "scope_id": _ID, "limit_id": _ID, "delivery_id": _ID,
                      "start_ms": {"type": "integer"}, "end_ms": {"type": "integer"},
                      "requirements": {"type": "array", "items": {"type": "object", "properties": {
                          "type": {"type": "string", "enum": ["cta", "media_type", "copy_phrase", "forbidden_copy", "visual", "forbidden_visual"]},
                          "value": {"type": "string"}, "crop_pct": {"type": "array", "items": {"type": "number"}}}, "required": ["type", "value"]}}},
                      "required": ["ad_id", "scope_id", "requirements"]}},
    {"name": "get_ab_test", "description": "A completed comparison (by comparison_id or delivery_id): arm rows, and pooled per-arm results computed by code.",
     "input_schema": {"type": "object", "properties": {"comparison_id": _ID, "delivery_id": _ID}}},
    {"name": "get_video_segments", "description": "Segment engagement for one delivery's video: windows (MM:SS), drop-off and CTA clicks per 100 starts.",
     "input_schema": {"type": "object", "properties": {"delivery_id": _ID}, "required": ["delivery_id"]}},
    {"name": "search_peer_ads", "description": "Peer (competitor) ads for this campaign with their deliveries and report snapshots, including measurement definitions.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "estimate_test", "description": "Price and time a proposed test. Give media_per_arm_usd and/or total_quote_usd, one_time_fees_usd, "
     "rollout_usd (your rollout total), and when given: required_per_arm, available_per_arm, assigned_per_arm_per_day, review_days, "
     "start_date (day zero), result_deadline; optional baseline_rate_pct + min_detectable_lift_pct for a power calculation.",
     "input_schema": {"type": "object", "properties": {"arms": {"type": "integer"}, "media_per_arm_usd": {"type": "number"},
                      "total_quote_usd": {"type": "number"}, "one_time_fees_usd": {"type": "number"}, "rollout_usd": {"type": "number"},
                      "required_per_arm": {"type": "number"}, "available_per_arm": {"type": "number"},
                      "assigned_per_arm_per_day": {"type": "number"}, "review_days": {"type": "integer"}, "start_date": {"type": "string"},
                      "result_deadline": {"type": "string"}, "baseline_rate_pct": {"type": "number"}, "min_detectable_lift_pct": {"type": "number"}},
                      "required": ["rollout_usd"]}},
    {"name": "compare_benchmark", "description": "Is a reference, archived or peer delivery a fair benchmark? Compares its scope "
     "eligibility, qualifying event, measurement definition and window with this request -> comparable + reasons.",
     "input_schema": {"type": "object", "properties": {"delivery_id": _ID}, "required": ["delivery_id"]}},
    {"name": "decision_flip", "description": "What would change the decision for one pair: bad events tolerated, events to flip the limit, "
     "rate with one more bad event, Wilson interval, pending thresholds, and cost-per-outcome gap to the best other pair.",
     "input_schema": {"type": "object", "properties": {"ad_id": _ID, "scope_id": _ID}, "required": ["ad_id", "scope_id"]}},
    {"name": "submit_plan", "description": "Final answer. Money comes from the solver under your recorded intent and compliance verdicts; "
     "put the allocations you believe are right in proposed_allocations so the consensus check can compare. Write comparisons, creative "
     "recommendations, evidence refs (only ids returned by tools) and the rationale.",
     "input_schema": {"type": "object", "properties": {
         "proposed_allocations": {"type": "array", "items": {"type": "object", "properties": {"ad_variant_id": _ID, "scope_id": _ID,
                                  "allocation_usd": {"type": "number"}}, "required": ["ad_variant_id", "scope_id", "allocation_usd"]}},
         "justification_if_different": {"type": "string"},
         "comparisons": {"type": "array", "items": {"type": "object"}},
         "creative_recommendations": {"type": "array", "items": {"type": "object"}},
         "evidence_refs": {"type": "array", "items": {"type": "object", "properties": {"source_id": _ID, "detail": {"type": "string"}},
                           "required": ["source_id", "detail"]}},
         "rationale": {"type": "string"}},
         "required": ["proposed_allocations", "comparisons", "creative_recommendations", "evidence_refs", "rationale"]}},
]


def run_tool(ctx, name, args):
    before = set(ctx.view.seen)
    try:
        out = HANDLERS[name](ctx, args or {})
    except Exception as e:  # noqa: BLE001 - tool errors go back to the model, never crash the case
        out = {"error": f"{type(e).__name__}: {e}"}
    ctx.calls.append({"tool": name, "args": args, "returned_ids": sorted(set(ctx.view.seen) - before)})
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"), default=str)
