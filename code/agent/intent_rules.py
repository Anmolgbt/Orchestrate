"""A conservative pattern reader for a few common constraint phrasings.

Role: (1) the fallback intent when no model is available (`--mode solver`), and (2) an independent second reading
that the agent loop compares with the model's `record_intent` (disagreements are sent back to the model and logged).
It only recognises unambiguous wording; everything else is left to the model. It never reads answers or case ids.
"""
import re

from .limits import limit_in_force
from .metrics import candidate_metrics

MONEY = r"\$?(\d+(?:\.\d+)?)"


def read_intent(view):
    q = view.req["question"]
    intent, notes = {}, []
    m = re.search(r"Require at least (\d+) confirmed outcomes before funding", q)
    if m:
        intent["min_outcomes"] = int(m.group(1))
        notes.append("minimum confirmed outcomes")
    m = re.search(r"shared cap covers ((?:ad_\d+(?:,\s*|\s+and\s+)?)+) together", q)
    if m:
        ads = re.findall(r"ad_\d+", m.group(1))
        caps = [(d, float(v)) for d, v in re.findall(r"shared cap published and effective on (\d{4}-\d{2}-\d{2}) (?:was|is) " + MONEY, q)
                if d <= view.as_of]
        if caps:
            intent["shared_caps"] = [{"ads": ads, "cap_usd": max(caps)[1]}]
            notes.append("shared cap in force at the cutoff")
    vals = re.search(r"are " + MONEY + r" per qualifying \w+ for (ad_\d+) and " + MONEY + r" for (ad_\d+)", q)
    if vals:
        intent["outcome_value_by_ad"] = {vals.group(2): float(vals.group(1)), vals.group(4): float(vals.group(3))}
        notes.append("per-ad unit values from the question")
    if re.search(r"Which product should lead|Use at most one|Book at most one", q):
        intent["max_allocations"] = 1
    blocks = re.search(r"complete block at its signed amount|full-budget alternatives", q)
    if blocks:
        opts, values = [], {}
        for mrow in candidate_metrics(view):
            lim = limit_in_force(view, mrow["scope"]["scope_id"], mrow["ad_variant_id"])
            if not lim:
                continue
            price = re.search(r"(?:indivisible booking[^$]*|full )" + r"\$(\d+(?:\.\d+)?)", lim["reason"])
            if price:
                opts.append({"ad_variant_id": mrow["ad_variant_id"], "scope_id": mrow["scope"]["scope_id"], "price_usd": float(price.group(1))})
            contrib = re.search(r"Contribution is " + MONEY + r" per qualifying", lim["reason"])
            if contrib:
                values[mrow["ad_variant_id"]] = float(contrib.group(1))
        if opts:
            intent["booking_options"] = opts
            notes.append("indivisible bookings from signed limit text")
        if values:
            intent.setdefault("outcome_value_by_ad", {}).update(values)
            intent["booking_rule"] = "max_projected_net_value"
            intent["require_positive_net"] = bool(re.search(r"positive net value|positive contribution|pay for itself", q))
        elif opts and view.req["objective"] == "max_confirmed_outcomes":
            intent["booking_rule"] = "max_projected_outcomes"
    m = re.search(r"(?:Placement approval|approval) requires the shipped creative to use ([^.]+)\.", q)
    if m:
        intent["creative_requirements"] = [{"requirement": f"the shipped creative uses {m.group(1).strip()}"}]
        notes.append("question-level creative requirement")
    pk = read_packages(view)
    if pk:
        intent.update(pk)
        notes.append("fixed booking packages")
    if notes:
        intent["notes"] = "rules: " + "; ".join(notes)
    return intent


def _scope_for(view, market, ad):
    """Eligible scope of this case in the named market, preferring one where the ad delivered."""
    cands = [s for s in view.eligible_scopes() if (s["region"] or "").lower() == market.strip().lower()]
    ran = [s for s in cands if view.deliveries(scope_id=s["scope_id"], ad_id=ad)]
    return (ran or cands or [None])[0]


def read_packages(view):
    """Fixed, non-proratable booking options stated item by item in the question."""
    q = view.req["question"]
    if not re.search(r"cannot be prorated|fixed booking options", q):
        return {}
    pk = []
    for name, price, ad, market, out, den, bad in re.findall(
            r"([A-Z][\w ]*?): spend \$(\d+(?:\.\d+)?) on (ad_\d+) in ([A-Z][\w .]*?) for (\d+) qualifying \w+ from (\d+) \w+ with (\d+) expected", q):
        sc = _scope_for(view, market, ad)
        if sc:
            pk.append({"name": name.strip(), "items": [{"ad_variant_id": ad, "scope_id": sc["scope_id"], "price_usd": float(price),
                                                         "outcomes": int(out), "bad": int(bad), "den": int(den)}]})
    b = re.search(r"([A-Z][\w -]*?bundle): spend \$(\d+(?:\.\d+)?) on ([A-Z][\w .]*?) (ad_\d+) for (\d+) qualifying \w+ and "
                  r"\$(\d+(?:\.\d+)?) on ([A-Z][\w .]*?) (ad_\d+) for (\d+)\. The bundle projects (\d+) \w+ from (\d+) ([A-Z][\w .]*?) "
                  r"installs and (\d+) from (\d+) ([A-Z][\w .]*?) installs", q)
    if b:
        g = b.groups()
        items = []
        for price, market, ad, out in ((g[1], g[2], g[3], g[4]), (g[5], g[6], g[7], g[8])):
            sc = _scope_for(view, market, ad)
            bad, den = (g[9], g[10]) if market.strip() == g[11].strip() else (g[12], g[13])
            if sc:
                items.append({"ad_variant_id": ad, "scope_id": sc["scope_id"], "price_usd": float(price), "outcomes": int(out),
                              "bad": int(bad), "den": int(den)})
        if len(items) == 2:
            pk.append({"name": g[0].strip(), "items": items})
            if re.search(r"bundle overlaps both standalone", q):
                conflicts = [[g[0].strip(), p["name"]] for p in pk[:-1]]
            else:
                conflicts = []
    if not pk:
        return {}
    lim = {}
    m = re.search(r"Apply the (\d+(?:\.\d+)?)% secondary limit to the rollout using its combined", q)
    if m:
        lim["combined_pct"] = float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)% \w+ cap in every funded market", q)
    if m:
        lim["per_market_pct"] = float(m.group(1))
    return {"packages": pk, "package_conflicts": conflicts if b else [], "package_limits": lim}


def diff(model_intent, rules_intent):
    """Fields where the rules reader found a constraint the model's intent lacks or states differently."""
    out = []
    for k, v in rules_intent.items():
        if k == "notes" or v in (None, [], {}, 0, False):  # a falsy rule value asserts nothing
            continue
        mv = (model_intent or {}).get(k)
        if mv in (None, [], {}, 0, False) or (k != "booking_options" and mv != v):
            out.append({"field": k, "rules": v, "model": mv})
    return out


ASKS_TEST = re.compile(r"\b(propose|recommend|draft|sketch|specify|design|suggest)\b[^.?]*\b(test|comparison|experiment|follow-up)\b|"
                       r"how would you test|what should happen to the test|justify switching|price the test|"
                       r"\btest\b[^.?]*\bboth arms\b|wants a [\w -]*\btest\b", re.I)
ASKS_VIDEO_EDIT = re.compile(r"timestamp|opening|opener|\bcut\b|first seconds", re.I)
PER_ARM = re.compile(r"\$(\d+(?:\.\d+)?)(?:\s+of media)?(?:\s+for each arm|\s+per arm|-per-arm)", re.I)
FEE = re.compile(r"\$(\d+(?:\.\d+)?) once|setup (?:fee|charge) (?:of|is) \$(\d+(?:\.\d+)?)", re.I)


def read_asks(view, funded_limits=()):
    """Outputs the question asks for, and test prices stated in the question or a funded pair's limit text."""
    q = view.req["question"]
    asks = {"proposed_test": bool(ASKS_TEST.search(q)), "video_edit": bool(ASKS_VIDEO_EDIT.search(q)),
            "keep": bool(re.search(r"keep visible|should we keep|line of copy|image detail", q, re.I))}
    m = re.search(r"follow-up creative test for (ad_\d+) only if the current cohort has a settled count of zero", q)
    if m:
        asks["proposed_test"] = any(x["ad_variant_id"] == m.group(1) and x["qualifying_outcomes"] == 0
                                    for x in candidate_metrics(view))
        asks["test_ad"] = m.group(1)
    for text in [q] + [l["reason"] for l in funded_limits if l]:
        p = PER_ARM.search(text)
        if p and "media_per_arm_usd" not in asks:
            asks["media_per_arm_usd"] = float(p.group(1))
            f = FEE.search(text)
            asks["one_time_fees_usd"] = float(f.group(1) or f.group(2)) if f else 0.0
    return asks
