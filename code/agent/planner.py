"""Constraint application, greedy solver and validator. The single source of truth for where money may go.

Money only moves through `solve()` / `validate()`, which run after the model: text in the dataset or the question
can shape the structured intent, but every allocation must pass the same hard rules.
"""
import math

from .limits import has_creative_conditions, limit_in_force, scope_cap, spend_cap
from .metrics import rank_key

EMPTY_INTENT = {
    "excluded_scopes": [], "excluded_ads": [], "only_scopes": [], "only_ads": [],
    "max_allocations": None, "min_outcomes": None, "reserve_usd": 0, "outcome_value_by_ad": {},
    "shared_caps": [], "booking_options": [], "booking_rule": None, "require_positive_net": False,
    "packages": [], "package_conflicts": [], "package_limits": {}, "creative_requirements": [], "verify_creatives": False,
    "notes": "",
}


def needs_creative_check(view, m, intent):
    """A pair needs a creative verdict when its limit in force sets creative conditions, or when the question states a
    creative requirement that covers its scope/ad."""
    ad, sid = m["ad_variant_id"], m["scope"]["scope_id"]
    if has_creative_conditions(limit_in_force(view, sid, ad)):
        return True
    return any((not r.get("scope_ids") or sid in r["scope_ids"]) and (not r.get("ads") or ad in r["ads"])
               for r in intent["creative_requirements"])


def _in_group(g, ad, sid):
    return ad in (g.get("ads") or []) and (not g.get("scope_ids") or sid in g["scope_ids"])


def project(view, m, price, intent):
    """Indivisible booking projection: floor(price x historical outcomes per historical dollar);
    net = projected x (unit value - per-outcome incentive) - price."""
    from .metrics import unit_value
    q, spend = m["qualifying_outcomes"], m["spend_usd"]
    n = math.floor(price * q / spend + 1e-9) if (q is not None and spend) else None
    val = unit_value(view.req, m["ad_variant_id"], intent)
    inc = view.req.get("incentive_cost_usd") or 0.0
    net = None if (n is None or val is None) else round(n * (val - inc) - price, 2)
    return {"booking_usd": price, "projected_outcomes": n, "projected_net_value": net,
            "projected_cost_per_outcome": round(price / n, 2) if n else None, "status": "projected"}


def norm_intent(intent):
    """Defaults plus type coercion: the intent comes from a model and is untrusted input."""
    out = dict(EMPTY_INTENT)
    if isinstance(intent, dict):
        out.update({k: v for k, v in intent.items() if k in EMPTY_INTENT and v is not None})
    for k in ("excluded_scopes", "excluded_ads", "only_scopes", "only_ads"):
        out[k] = [str(x) for x in out[k]] if isinstance(out[k], list) else []
    for k in ("max_allocations", "min_outcomes"):
        try:
            out[k] = int(out[k]) if out[k] not in (None, "", 0) else None
        except (TypeError, ValueError):
            out[k] = None
    try:
        out["reserve_usd"] = max(0.0, float(out["reserve_usd"] or 0))
    except (TypeError, ValueError):
        out["reserve_usd"] = 0.0
    vals = out["outcome_value_by_ad"] if isinstance(out["outcome_value_by_ad"], dict) else {}
    out["outcome_value_by_ad"] = {str(k): float(v) for k, v in vals.items() if isinstance(v, (int, float))}
    out["shared_caps"] = [g for g in out["shared_caps"] if isinstance(g, dict) and isinstance(g.get("ads"), list)
                          and isinstance(g.get("cap_usd"), (int, float))] if isinstance(out["shared_caps"], list) else []
    out["booking_options"] = [o for o in out["booking_options"] if isinstance(o, dict) and o.get("ad_variant_id")
                              and o.get("scope_id") and isinstance(o.get("price_usd"), (int, float))] if isinstance(out["booking_options"], list) else []
    out["require_positive_net"] = bool(out["require_positive_net"])
    out["verify_creatives"] = bool(out["verify_creatives"])
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    out["packages"] = [p for p in out["packages"] if isinstance(p, dict) and p.get("name") and isinstance(p.get("items"), list)
                       and p["items"] and all(isinstance(i, dict) and i.get("ad_variant_id") and i.get("scope_id")
                                              and num(i.get("price_usd")) for i in p["items"])] if isinstance(out["packages"], list) else []
    out["package_conflicts"] = [list(map(str, c)) for c in out["package_conflicts"] if isinstance(c, list) and len(c) == 2] \
        if isinstance(out["package_conflicts"], list) else []
    out["package_limits"] = {k: float(v) for k, v in out["package_limits"].items() if k in ("combined_pct", "per_market_pct") and num(v)} \
        if isinstance(out["package_limits"], dict) else {}
    out["creative_requirements"] = [r for r in out["creative_requirements"] if isinstance(r, dict) and r.get("requirement")] \
        if isinstance(out["creative_requirements"], list) else []
    return out


def package_subsets(view, ok, intent, budget, scope_left):
    """Every feasible combination of fixed (non-proratable) booking packages, best first.
    Feasible: no conflicting pair, within budget, scope caps and ad limits, every item fundable, and the projected
    secondary within the combined and per-market limits. -> [(score, spend_by_pair, names, totals)]"""
    from itertools import combinations
    fundable = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in ok}
    clash = {frozenset(c) for c in intent["package_conflicts"]}
    lim = intent["package_limits"]
    op = view.req["secondary_operator"]
    bad_ok = lambda b, d, pct: d > 0 and ((100 * b <= pct * d + 1e-9) if op == "<=" else (100 * b >= pct * d - 1e-9))
    pk = intent["packages"]
    feas = []
    for r in range(1, len(pk) + 1):
        for combo in combinations(pk, r):
            if any(frozenset((a["name"], b["name"])) in clash for a, b in combinations(combo, 2)):
                continue
            items = [it for p in combo for it in p["items"]]
            spend, per_scope = {}, {}
            for it in items:
                k = (it["ad_variant_id"], it["scope_id"])
                spend[k] = spend.get(k, 0) + float(it["price_usd"])
                b, d = per_scope.get(it["scope_id"], (0, 0))
                per_scope[it["scope_id"]] = (b + float(it.get("bad") or 0), d + float(it.get("den") or 0))
            if sum(spend.values()) > budget + 1e-9 or any(
                    k not in fundable or v > min(scope_left.get(k[1], 0), spend_cap(limit_in_force(view, k[1], k[0]), fundable[k])) + 1e-9
                    for k, v in spend.items()):
                continue
            bad, den = sum(b for b, _ in per_scope.values()), sum(d for _, d in per_scope.values())
            if "combined_pct" in lim and not bad_ok(bad, den, lim["combined_pct"]):
                continue
            if "per_market_pct" in lim and not all(bad_ok(b, d, lim["per_market_pct"]) for b, d in per_scope.values()):
                continue
            outs = sum(float(it.get("outcomes") or 0) for it in items)
            total = sum(spend.values())
            obj = view.req["objective"]
            score = (-total / outs if outs else -math.inf) if obj == "cost_per_outcome" else outs
            feas.append((score, -total, spend, [p["name"] for p in combo], {"outcomes": outs, "bad": bad, "den": den, "spend": total}))
    feas.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [(f[0], f[2], f[3], f[4]) for f in feas]


def fundability(view, m, intent, compliance):
    """-> (ok, reason). The hard funding rules for one candidate row."""
    ad, sid = m["ad_variant_id"], m["scope"]["scope_id"]
    p, s = m["primary"], m["secondary"]
    if sid in intent["excluded_scopes"] or (intent["only_scopes"] and sid not in intent["only_scopes"]):
        return False, "scope excluded by the request"
    if ad in intent["excluded_ads"] or (intent["only_ads"] and ad not in intent["only_ads"]):
        return False, "ad excluded by the request"
    if p["status"] != "confirmed" or not m["qualifying_outcomes"]:
        return False, f"primary {p['status']}" if p["status"] != "confirmed" else "no confirmed outcomes"
    if intent["min_outcomes"] and m["qualifying_outcomes"] < intent["min_outcomes"]:
        return False, f"{m['qualifying_outcomes']} confirmed outcomes, below the required {intent['min_outcomes']}"
    if s["status"] != "confirmed":
        return False, f"secondary {s['status']}"
    if not s["meets_limit"]:
        return False, f"secondary {s['value']}% fails {s['operator']} {s['limit']}%"
    verdict = (compliance or {}).get((ad, sid))
    if verdict and verdict.get("pass") is False:
        return False, "creative fails the sign-off: " + verdict.get("reason", "")
    # Fail closed when a vision check is available (agent mode): an unverified creative under a sign-off gets no money.
    if intent["verify_creatives"] and needs_creative_check(view, m, intent) and not (verdict and verdict.get("pass") is True):
        return False, "creative sign-off not verified (call check_compliance)"
    cap = spend_cap(limit_in_force(view, sid, ad), m)
    if cap < 1:
        return False, "ad limit in force allows no spend"
    return True, "fundable"


def solve(view, metrics, intent=None, compliance=None):
    """Greedy: rank fundable pairs by objective, give each floor(min(budget left, scope cap left, ad cap)).
    Several ads may share a scope. Returns (allocations, unallocated, ranked, excluded)."""
    intent = norm_intent(intent)
    budget = float(view.req["budget_usd"] or 0) - float(intent["reserve_usd"] or 0)
    scopes = {s["scope_id"]: s for s in view.eligible_scopes()}
    ok, excluded = [], {}
    for m in metrics:
        good, why = fundability(view, m, intent, compliance)
        (ok.append(m) if good else excluded.__setitem__((m["ad_variant_id"], m["scope"]["scope_id"]), why))
    ok.sort(key=lambda m: rank_key(view.req["objective"], m))
    left = max(budget, 0.0)
    scope_left = {sid: scope_cap(s) for sid, s in scopes.items()}
    allocs = []
    total = float(view.req["budget_usd"] or 0)
    if intent["booking_options"]:
        allocs = _choose_option(view, ok, intent, left, scope_left, excluded)
        return allocs, round(total - sum(a["allocation_usd"] for a in allocs), 2), ok, excluded
    if intent["packages"]:
        feas = package_subsets(view, ok, intent, left, scope_left)
        if feas:
            _, spend, names, tot = feas[0]
            allocs = [{"ad_variant_id": a, "scope": {"scope_id": sid}, "allocation_usd": int(v) if float(v).is_integer() else v}
                      for (a, sid), v in spend.items()]
            by_pair = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in ok}
            for p in intent["packages"]:
                for it in p["items"] if p["name"] in names else []:
                    by_pair[(it["ad_variant_id"], it["scope_id"])].setdefault("projections", []).append({
                        "package": p["name"], "booking_usd": float(it["price_usd"]), "projected_outcomes": it.get("outcomes"),
                        "projected_secondary": [it.get("bad"), it.get("den")], "package_totals": tot, "status": "projected"})
        return allocs, round(total - sum(a["allocation_usd"] for a in allocs), 2), ok, excluded
    group_left = [float(g["cap_usd"]) for g in intent["shared_caps"]]
    for m in ok:
        if intent["max_allocations"] and len(allocs) >= intent["max_allocations"]:
            break
        ad, sid = m["ad_variant_id"], m["scope"]["scope_id"]
        groups = [i for i, g in enumerate(intent["shared_caps"]) if _in_group(g, ad, sid)]
        room = min([left, scope_left[sid], spend_cap(limit_in_force(view, sid, ad), m)] + [group_left[i] for i in groups])
        amt = math.floor(room + 1e-9)
        if amt > 0:
            allocs.append({"ad_variant_id": ad, "scope": {"scope_id": sid}, "allocation_usd": amt})
            left -= amt
            scope_left[sid] -= amt
            for i in groups:
                group_left[i] -= amt
    unalloc = round(total - sum(a["allocation_usd"] for a in allocs), 2)
    return allocs, unalloc, ok, excluded


def _choose_option(view, ok, intent, left, scope_left, excluded):
    """Indivisible bookings: at most one, at its full price, chosen by the projection rule."""
    by_pair = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in ok}
    rule = intent["booking_rule"] or {"cost_per_outcome": "min_projected_cost_per_outcome", "net_value":
                                      "max_projected_net_value"}.get(view.req["objective"], "max_projected_outcomes")
    scored = []
    for o in intent["booking_options"]:
        key = (o["ad_variant_id"], o["scope_id"])
        m, price = by_pair.get(key), float(o["price_usd"])
        if m is None:
            excluded.setdefault(key, "booking option is not fundable")
            continue
        pr = project(view, m, price, intent)
        m.setdefault("projections", []).append(pr)
        if price > left + 1e-9 or price > scope_left.get(key[1], 0) + 1e-9 or price != math.floor(price):
            excluded[key] = f"booking ${price:g} does not fit the money or scope cap available"
            continue
        if price > spend_cap(limit_in_force(view, key[1], key[0]), m) + 1e-9:
            excluded[key] = "booking exceeds the ad limit in force"
            continue
        if rule == "max_projected_net_value":
            if pr["projected_net_value"] is None or (intent["require_positive_net"] and pr["projected_net_value"] <= 0):
                excluded[key] = f"projected net value {pr['projected_net_value']} is not positive"
                continue
            k = -pr["projected_net_value"]
        elif rule == "min_projected_cost_per_outcome":
            if not pr["projected_outcomes"]:
                continue
            k = pr["projected_cost_per_outcome"]
        else:
            k = -(pr["projected_outcomes"] or 0)
        scored.append((k, rank_key(view.req["objective"], m), key, price))
    if not scored:
        return []
    _, _, (ad, sid), price = min(scored)
    return [{"ad_variant_id": ad, "scope": {"scope_id": sid}, "allocation_usd": int(price)}]


def validate(view, metrics, allocs, intent=None, compliance=None):
    """Hard rules every plan must pass. Returns a list of violation strings (empty = valid)."""
    intent = norm_intent(intent)
    v = []
    by_pair = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in metrics}
    scopes = {s["scope_id"]: s for s in view.scopes()}
    spent_scope, total = {}, 0
    for a in allocs:
        ad, sid, amt = a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id"), a.get("allocation_usd")
        tag = f"{ad}@{sid}"
        if not isinstance(amt, (int, float)) or amt <= 0 or abs(amt - round(amt)) > 1e-9:
            v.append(f"{tag}: amount {amt} is not a positive whole-dollar number")
            continue
        sc = scopes.get(sid)
        if sc is None:
            v.append(f"{tag}: scope is not attached to {view.case_id}")
            continue
        if sc["eligible"] != 1:
            v.append(f"{tag}: scope is not eligible")
        m = by_pair.get((ad, sid))
        if m is None:
            v.append(f"{tag}: ad has no delivery in this scope by the cutoff")
            continue
        good, why = fundability(view, m, intent, compliance)
        if not good:
            v.append(f"{tag}: {why}")
        cap = spend_cap(limit_in_force(view, sid, ad), m)
        if amt > cap + 1e-9:
            v.append(f"{tag}: ${amt} exceeds the ad limit in force (${cap:g})")
        spent_scope[sid] = spent_scope.get(sid, 0) + amt
        total += amt
    for sid, amt in spent_scope.items():
        if amt > scope_cap(scopes[sid]) + 1e-9:
            v.append(f"{sid}: ${amt} exceeds the scope cap (${scope_cap(scopes[sid]):g})")
    budget = float(view.req["budget_usd"] or 0) - float(intent["reserve_usd"] or 0)
    if total > budget + 1e-9:
        v.append(f"total ${total} exceeds the budget available for rollout (${budget:g})")
    if intent["max_allocations"] and len(allocs) > intent["max_allocations"]:
        v.append(f"{len(allocs)} allocations exceed the requested maximum of {intent['max_allocations']}")
    for g in intent["shared_caps"]:
        used = sum(a["allocation_usd"] for a in allocs if _in_group(g, a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id")))
        if used > float(g["cap_usd"]) + 1e-9:
            v.append(f"shared cap ${float(g['cap_usd']):g} on {g['ads']} exceeded (${used:g})")
    if intent["packages"]:
        scopes_all = {s["scope_id"]: s for s in view.eligible_scopes()}
        ok = [m for m in metrics if fundability(view, m, intent, compliance)[0]]
        feas = package_subsets(view, ok, intent, budget, {sid: scope_cap(s) for sid, s in scopes_all.items()})
        mine = {(a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id")): float(a.get("allocation_usd", 0)) for a in allocs}
        if allocs and not any(sp == mine for _, sp, _, _ in feas):
            v.append("fixed packages: allocations must equal one feasible combination of the signed options")
    if intent["booking_options"]:
        prices = {(o["ad_variant_id"], o["scope_id"]): float(o["price_usd"]) for o in intent["booking_options"]}
        if len(allocs) > 1:
            v.append("indivisible bookings: at most one may be booked")
        for a in allocs:
            k = (a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id"))
            if k not in prices or abs(prices[k] - a.get("allocation_usd", 0)) > 1e-9:
                v.append(f"{k[0]}@{k[1]}: allocation must equal one quoted booking price in full")
    return v
