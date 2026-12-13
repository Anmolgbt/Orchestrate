"""Snapshot resolution and per-(ad, scope) decision metrics. Pure functions over an AsOfView.

Rules (reproduce all 37 worked samples, see tests/test_core.py):
- Candidates: every (ad, scope) with >=1 delivery dated <= as_of in this case's eligible scopes.
- Per delivery, only the LATEST visible snapshot counts (reported_on, then report number). Later snapshots replace
  earlier ones; snapshots are never added together. Pooling is across deliveries only.
- A null count/numerator or settles_on > as_of means pending. A zero denominator means unavailable.
"""
import math
import re

UNITS = {"cost_per_outcome": "USD", "net_value": "USD", "max_confirmed_outcomes": "count"}


def _num(rid):
    m = re.search(r"(\d+)$", rid)
    return int(m.group(1)) if m else -1


def latest(reports):
    """Latest snapshot: by reported_on, then report number."""
    return max(reports, key=lambda r: (r["reported_on"], _num(r["report_id"])), default=None)


def is_pending(rep, value_field, as_of):
    return rep[value_field] is None or (rep.get("settles_on") or "") > as_of


def outcome_for_delivery(view, delivery_id):
    """-> (status, count, report) for the request's success event on one delivery."""
    rep = latest(view.outcome_reports(delivery_id, view.req["success_event"]))
    if rep is None:
        return "unavailable", None, None
    if is_pending(rep, "count", view.as_of):
        return "pending", None, rep
    return "confirmed", int(rep["count"]), rep


def secondary_for_delivery(view, delivery_id):
    """-> (status, numerator, denominator, report) for the request's secondary metric on one delivery."""
    rep = latest(view.secondary_reports(delivery_id, view.req["secondary_metric"]))
    if rep is None:
        return "unavailable", None, None, None
    if is_pending(rep, "numerator", view.as_of):
        return "pending", None, rep["denominator"], rep
    return "confirmed", int(rep["numerator"]), int(rep["denominator"]), rep


def _pool_status(statuses):
    for s in ("unavailable", "pending"):
        if s in statuses:
            return s
    return "confirmed"


def meets(rate, op, limit):
    if rate is None:
        return None
    return rate <= limit + 1e-9 if op == "<=" else rate >= limit - 1e-9


def unit_value(req, ad_id, intent=None):
    """Value per qualifying outcome: per-ad override from the question (intent) beats the request column."""
    per_ad = (intent or {}).get("outcome_value_by_ad") or {}
    v = per_ad.get(ad_id, req.get("outcome_value_usd"))
    return None if v is None else float(v)


def primary_value(objective, spend, outcomes, value_per_outcome=None, incentive=None):
    """Primary metric value. incentive_cost_usd is a per-outcome cost (see DECISIONS.md D-004)."""
    inc = incentive or 0.0
    if objective == "cost_per_outcome":
        return round(spend / outcomes + inc, 2) if outcomes else None
    if objective == "net_value":
        return None if value_per_outcome is None else round(outcomes * (value_per_outcome - inc) - spend, 2)
    return outcomes


def rank_key(objective, m):
    """Sort key; smaller is better. Ties broken by ad/scope id for determinism."""
    s, o, v = m["spend_usd"], m["qualifying_outcomes"], m["primary"]["value"]
    if objective == "cost_per_outcome":
        k = v
    elif objective == "net_value":
        k = -(v / s) if s else -math.inf
    else:
        k = -(o / s) if s else -math.inf
    return (k, _num(m["ad_variant_id"]), _num(m["scope"]["scope_id"]))


def pair_metrics(view, ad_id, scope_id, intent=None):
    req = view.req
    dels = view.deliveries(scope_id=scope_id, ad_id=ad_id)
    spend = round(sum(d["spend_usd"] for d in dels), 2)
    p_stat, outcomes, o_reps = [], 0, []
    s_stat, num, den, s_reps, pend_den = [], 0, 0, [], 0
    for d in dels:
        st, c, rep = outcome_for_delivery(view, d["delivery_id"])
        p_stat.append(st)
        outcomes += c or 0
        if rep:
            o_reps.append(rep["report_id"])
        st, n, dd, rep = secondary_for_delivery(view, d["delivery_id"])
        s_stat.append(st)
        if rep:
            s_reps.append(rep["report_id"])
        if st == "confirmed":
            num += n
            den += dd
        elif st == "pending":
            pend_den += dd or 0
    pstatus = _pool_status(p_stat)
    q = outcomes if pstatus == "confirmed" else None
    objective = req["objective"]
    pval = None
    if pstatus == "confirmed":
        pval = primary_value(objective, spend, q, unit_value(req, ad_id, intent), req.get("incentive_cost_usd"))
        if pval is None and objective == "cost_per_outcome":
            pstatus = "unavailable"  # zero confirmed outcomes: cost per outcome is undefined
        elif pval is None:
            pstatus = "unavailable"  # net value without a unit value
    sstatus = _pool_status(s_stat)
    if sstatus == "confirmed" and den == 0:
        sstatus = "unavailable"
    rate = round(num / den * 100, 2) if sstatus == "confirmed" else None
    op, lim = req["secondary_operator"], req["secondary_limit_pct"]
    return {
        "ad_variant_id": ad_id,
        "scope": {"scope_id": scope_id},
        "spend_usd": spend,
        "qualifying_outcomes": q,
        "primary": {"name": objective, "unit": UNITS[objective], "value": pval, "status": pstatus},
        "secondary": {"name": req["secondary_metric"], "unit": "percent", "value": rate, "status": sstatus,
                      "limit": lim, "operator": op, "meets_limit": meets(rate, op, lim)},
        # internal fields (stripped by contract.py)
        "_deliveries": [d["delivery_id"] for d in dels],
        "_outcome_reports": o_reps,
        "_secondary_reports": s_reps,
        "_num": num if sstatus == "confirmed" else None,
        "_den": den if sstatus == "confirmed" else None,
        "_pending_den": pend_den if sstatus == "pending" else None,
    }


def candidate_metrics(view, intent=None):
    """All (ad, scope) candidates in eligible scopes, sorted by scope then ad id."""
    out = []
    for sc in view.eligible_scopes():
        ads = sorted({d["ad_id"] for d in view.deliveries(scope_id=sc["scope_id"])}, key=_num)
        out += [pair_metrics(view, a, sc["scope_id"], intent) for a in ads]
    return out


# ---------- uncertainty and decision-flip helpers (used by tools and rationale) ----------

def wilson(num, den, z=1.96):
    """95% Wilson score interval for a rate, in percent."""
    if not den:
        return None
    p = num / den
    d = 1 + z * z / den
    c = (p + z * z / (2 * den)) / d
    h = z * math.sqrt(p * (1 - p) / den + z * z / (4 * den * den)) / d
    return [round(100 * max(0.0, c - h), 2), round(100 * min(1.0, c + h), 2)]


def max_bad_events(den, op, limit):
    """Largest numerator that still meets a '<=' limit (or smallest for '>=') with this denominator."""
    if den is None:
        return None
    x = limit * den / 100
    return math.floor(x + 1e-9) if op == "<=" else math.ceil(x - 1e-9)


def flip_margin(m):
    """How many more bad events (same denominator) flip a passing '<=' secondary to failing."""
    s = m["secondary"]
    if s["status"] != "confirmed" or m.get("_den") is None:
        return None
    cap = max_bad_events(m["_den"], s["operator"], s["limit"])
    return cap - m["_num"] + 1 if s["operator"] == "<=" else m["_num"] - cap + 1
