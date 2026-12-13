"""Ad-limit resolution: which limit is in force for an (ad, scope) at the cutoff, and the spend cap it implies."""
import math
import re


def _num(x):
    m = re.search(r"(\d+)$", x)
    return int(m.group(1)) if m else -1


def limit_in_force(view, scope_id, ad_id):
    """Latest effective_on, then reported_on, then id, among limits published and effective by as_of.
    Rows announced for a later window are invisible through the view, so they never bind."""
    return max(view.limits(scope_id, ad_id),
               key=lambda l: (l["effective_on"], l["reported_on"], _num(l["limit_id"])), default=None)


def spend_cap(limit, metric_row=None):
    """Spend cap in USD implied by a limit. `remaining_capacity` is an outcome cap: convert it with the pair's
    confirmed spend per outcome (capacity x spend / outcomes). No limit means no ad-level cap."""
    if limit is None:
        return math.inf
    caps = []
    if limit["max_spend_usd"] is not None:
        caps.append(float(limit["max_spend_usd"]))
    if limit["remaining_capacity"] is not None:
        q = (metric_row or {}).get("qualifying_outcomes")
        spend = (metric_row or {}).get("spend_usd")
        if q:
            caps.append(limit["remaining_capacity"] * spend / q)
        elif limit["remaining_capacity"] == 0:
            caps.append(0.0)
    return min(caps) if caps else math.inf


def scope_cap(scope):
    return math.inf if scope["max_spend_usd"] is None else float(scope["max_spend_usd"])


# Words that mark a sign-off whose terms can only be settled by looking at the creative itself.
CONDITION_HINTS = re.compile(
    r"\b(must show|must be visible|visible|requires|caption-only|caption alone|no attached|"
    r"artwork|image|video|footage|frame|shot|title card|render|crop|uses (Book|Install|Shop|Learn|Order|Download|Sign)|"
    r"names the|shown|readable|cannot fill|cannot use|excluded|reserved for|opening)\b", re.I)


def has_creative_conditions(limit):
    return bool(limit and CONDITION_HINTS.search(limit["reason"] or ""))
