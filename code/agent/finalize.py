"""Deterministic plan pieces: A/B arm analysis, required evidence refs, and a fallback rationale.

Every number written here comes from metrics.py / planner.py outputs, never from model text.
"""
import re
from datetime import date
from pathlib import Path

from .limits import limit_in_force, spend_cap
from .metrics import flip_margin, max_bad_events, meets, outcome_for_delivery, rank_key, secondary_for_delivery


def usd(x):
    if x is None:
        return "n/a"
    x = round(float(x), 2)
    return f"${int(x):,}" if x == int(x) else f"${x:,.2f}"


def pct(x):
    return "n/a" if x is None else f"{round(float(x), 2):g}%"


def nice_date(d):
    try:
        y, m, dd = map(int, d.split("-"))
        return date(y, m, dd).strftime("%b %-d")
    except (ValueError, AttributeError):
        return d


def place(scope):
    return scope.get("region") or scope.get("country") or scope["scope_id"]


# ---------------------------------------------------------------- A/B comparisons

SCRIPTS = [("Telugu", 0x0C00, 0x0C7F), ("Devanagari", 0x0900, 0x097F), ("Tamil", 0x0B80, 0x0BFF), ("Hangul", 0xAC00, 0xD7AF),
           ("Japanese", 0x3040, 0x30FF), ("Han", 0x4E00, 0x9FFF), ("Arabic", 0x0600, 0x06FF), ("Thai", 0x0E00, 0x0E7F)]


def script_of(text):
    """Dominant writing system of a text (Latin unless another script is clearly present)."""
    letters = [c for c in text or "" if c.isalpha()]
    for name, lo, hi in SCRIPTS:
        if letters and sum(lo <= ord(c) <= hi for c in letters) / len(letters) > 0.3:
            return name
    return "Latin"


def _sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", text or "") if x.strip()]


def _short(t, n=90):
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _held_list(text):
    """Items the comparison says it held fixed ("Both arms shared a, b and c." / "Same a, b and c." / "X and Y held fixed.")."""
    items = []
    for sent in re.split(r"(?<=\.)\s+", text or ""):
        m = re.search(r"shared (.+?)\.?$|^Same (.+?)\.?$|^(.+?) held fixed\.?$", sent.strip())
        if m:
            items += [i.strip() for i in re.split(r",\s*(?:and\s+)?|\s+and\s+", next(g for g in m.groups() if g)) if i.strip()]
    return items


def _mmss(ms):
    from .media import mmss
    return mmss(ms)


def arm_diff(view, rows):
    """What really differs between the arms, from the catalog, the played windows and the assignment
    (never from the test's own label). -> list of {"element", "detail"}."""
    arms = {}
    for r in rows:
        d = view.delivery(r["delivery_id"])
        a = arms.setdefault(r["arm_id"], {"ads": [], "scopes": set(), "windows": set()})
        a["ads"].append(view.ad(d["ad_id"]))
        a["scopes"].add(d["scope_id"])
        segs = view.segments(d["delivery_id"])
        if segs:
            a["windows"].add((segs[0]["segment_start_ms"], max(x["segment_end_ms"] for x in segs)))
    names = sorted(arms)
    A, B = arms[names[0]]["ads"][0], arms[names[-1]]["ads"][0]
    varies = lambda f: len({frozenset(f(x) for x in arms[k]["ads"]) for k in names}) > 1
    out = []
    if varies(lambda x: (x["ad_copy"] or "").strip()):
        sa, sb = _sentences(A["ad_copy"]), _sentences(B["ad_copy"])
        added, removed = [x for x in sb if x not in sa], [x for x in sa if x not in sb]
        la, lb = script_of(A["ad_copy"]), script_of(B["ad_copy"])
        if la != lb:
            detail = f"copy translated: {la}-script text → {lb}-script text"
        elif added and not removed:
            detail = "copy: added “" + _short(" ".join(added)) + "”"
        elif removed and not added:
            detail = "copy: removed “" + _short(" ".join(removed)) + "”"
        else:
            detail = f"copy: “{_short(A['ad_copy'], 60)}” → “{_short(B['ad_copy'], 60)}”"
        out.append({"element": "copy", "detail": detail})
    if varies(lambda x: (x["cta"] or "").strip().lower()):
        out.append({"element": "CTA", "detail": f"CTA “{A['cta']}” → “{B['cta']}”"})
    if varies(lambda x: x["media_path"]):
        stem = lambda a: Path(a["media_path"]).stem if a["media_path"] else "no media"
        out.append({"element": "media", "detail": f"media {stem(A)} → {stem(B)}"})
    elif len({frozenset(arms[k]["windows"]) for k in names}) > 1:
        w = lambda k: ", ".join(f"{_mmss(s)}–{_mmss(e)}" for s, e in sorted(arms[k]["windows"])) or "unknown"
        out.append({"element": "played window", "detail": f"played window {w(names[0])} → {w(names[-1])}"})
    if len({frozenset(arms[k]["scopes"]) for k in names}) > 1:
        common = set.intersection(*(arms[k]["scopes"] for k in names))
        extra = sorted({(k, sid) for k in names for sid in arms[k]["scopes"] - common})
        out.append({"element": "assignment", "detail": "assignment: " + "; ".join(
            f"{k} also pooled {sid} (eligible={view.s.scope[sid]['eligible']})" for k, sid in extra)})
    return out


def arm_results(view, rows):
    """Pool each arm's deliveries: spend, confirmed outcomes, cost per outcome, secondary counts."""
    arms = {}
    for r in rows:
        a = arms.setdefault(r["arm_id"], {"arm_id": r["arm_id"], "deliveries": [], "ads": [], "spend": 0.0,
                                          "outcomes": 0, "p_status": "confirmed", "num": 0, "den": 0,
                                          "s_status": "confirmed", "reports": []})
        d = view.delivery(r["delivery_id"])
        a["deliveries"].append(r["delivery_id"])
        a["ads"] = sorted(set(a["ads"]) | {d["ad_id"]})
        a["spend"] += d["spend_usd"]
        st, c, rep = outcome_for_delivery(view, r["delivery_id"])
        if rep:
            a["reports"].append(rep["report_id"])
        if st != "confirmed":
            a["p_status"] = st
        a["outcomes"] += c or 0
        st, n, dd, rep = secondary_for_delivery(view, r["delivery_id"])
        if rep:
            a["reports"].append(rep["report_id"])
        if st != "confirmed":
            a["s_status"] = st
        else:
            a["num"] += n
            a["den"] += dd
    req = view.req
    for a in arms.values():
        a["spend"] = round(a["spend"], 2)
        a["cpo"] = round(a["spend"] / a["outcomes"], 2) if a["p_status"] == "confirmed" and a["outcomes"] else None
        a["rate"] = round(100 * a["num"] / a["den"], 2) if a["s_status"] == "confirmed" and a["den"] else None
        a["meets"] = meets(a["rate"], req["secondary_operator"], req["secondary_limit_pct"])
    return [arms[k] for k in sorted(arms)]


def _arm_bits(view, arms):
    req = view.req
    bits = []
    for a in arms:
        p = (f"{usd(a['spend'])} spend, {a['outcomes']} qualifying outcomes ({usd(a['cpo'])} each)"
             if a["p_status"] == "confirmed" else f"{usd(a['spend'])} spend, outcomes {a['p_status']}")
        s = (f"{a['num']} of {a['den']} = {pct(a['rate'])} ({'meets' if a['meets'] else 'misses'} the "
             f"{req['secondary_operator']} {req['secondary_limit_pct']:g}% limit)"
             if a["s_status"] == "confirmed" and a["rate"] is not None else f"secondary {a['s_status']}")
        bits.append(f"{a['arm_id']} ({', '.join(a['ads'])}; {', '.join(a['deliveries'])}): {p}; {s}.")
    return bits


def analyze_ab(view, cid, rows):
    """Pool each arm, audit what really differs, and state only what the evidence supports."""
    arms = arm_results(view, rows)
    diff = arm_diff(view, rows)
    single = len(diff) == 1
    differs = {d["element"] for d in diff}
    held = [h for h in _held_list(rows[0]["held_fixed"]) if not (
        ("CTA" in differs and re.search(r"\bcta\b|button", h, re.I)) or ("copy" in differs and re.search(r"copy|caption", h, re.I))
        or ("media" in differs and re.search(r"media|asset|image|video", h, re.I))
        or ("assignment" in differs and re.search(r"audience|cohort|assignment", h, re.I)))]
    if not diff:
        credit = "The catalog shows no difference between the arms, so the result says nothing about a creative change."
    elif single:
        credit = f"Only one thing differs ({diff[0]['detail']}), so the difference can be credited to it."
    else:
        credit = ("The arms differ in " + "; ".join(d["detail"] for d in diff) +
                  ". More than one element changed, so the result compares the whole ads and no single element can be credited.")
    notes = []
    if "copy" in differs:
        langs = sorted({view.s.scope[view.delivery(r["delivery_id"])["scope_id"]]["language"] or "?" for r in rows})
        scripts = sorted({script_of(view.ad(view.delivery(r["delivery_id"])["ad_id"])["ad_copy"]) for r in rows})
        notes.append(f"Copy scripts: {', '.join(scripts)}; audience language setting: {', '.join(langs)}.")
    clean = None
    if "assignment" in differs:
        scope_of = lambda r: view.delivery(r["delivery_id"])["scope_id"]
        common = set.intersection(*({scope_of(r) for r in rows if r["arm_id"] == k} for k in sorted({r["arm_id"] for r in rows})))
        kept = [r for r in rows if scope_of(r) in common]
        if len({r["arm_id"] for r in kept}) > 1:
            clean = arm_results(view, kept)
            notes.append("Clean pool on the scopes both arms share: " + " ".join(_arm_bits(view, clean)) +
                         " The assignment was not clean, so the test needs a clean rerun before any credit.")
        else:
            notes.append("No scope is shared by both arms, so there is no clean comparison; the test needs a clean rerun.")
    return {
        "status": "analyzed", "comparison_id": cid, "arms": [a["arm_id"] for a in arms],
        "varied": [d["detail"] for d in diff] or ["no catalog difference found"], "held_fixed": held,
        "finding": " ".join(_arm_bits(view, arms) + [credit] + notes),
        "_arms": arms, "_single_change": single, "_diff": diff, "_clean_pool": clean,
    }


def analyzed_comparisons(view, metrics):
    dels = [d for m in metrics for d in m["_deliveries"]]
    return [analyze_ab(view, cid, rows) for cid, rows in view.ab_tests_for(dels).items()]


# ---------------------------------------------------------------- evidence refs

def required_refs(view, metrics, allocs, comparisons=(), extra=()):
    """Required citations: the case, candidate scopes, the latest outcome and secondary report per candidate
    delivery, the limit in force and the delivery for each funded pair, and any analyzed comparison."""
    req = view.req
    scopes = {s["scope_id"]: s for s in view.scopes()}
    refs = [{"source_id": req["case_id"],
             "detail": f"{req['objective'].replace('_', ' ')} on {req['success_event'].replace('_', ' ')}; budget "
                       f"{usd(req['budget_usd'])}; cutoff {nice_date(req['as_of'])}; {req['secondary_metric'].replace('_', ' ')} "
                       f"{req['secondary_operator']} {req['secondary_limit_pct']:g}%"}]
    for sid in dict.fromkeys(m["scope"]["scope_id"] for m in metrics):
        s = scopes[sid]
        cap = "no scope cap" if s["max_spend_usd"] is None else f"spend cap {usd(s['max_spend_usd'])}"
        refs.append({"source_id": sid, "detail": f"Eligible placement in {place(s)} ({s['audience']}, {s['channel']}); {cap}."})
    for m in metrics:
        ad, s = m["ad_variant_id"], scopes[m["scope"]["scope_id"]]
        for d in m["_deliveries"]:
            st, c, rep = outcome_for_delivery(view, d)
            if rep:
                txt = f"{c} qualifying outcomes" if st == "confirmed" else f"outcome count pending (settles {rep['settles_on'] or 'later'})"
                refs.append({"source_id": rep["report_id"], "detail": f"{place(s)} {ad} ({d}): {txt}, reported {nice_date(rep['reported_on'])}."})
            st, n, dd, rep = secondary_for_delivery(view, d)
            if rep:
                name = req["secondary_metric"].replace("_", " ")
                txt = (f"{name} {n} of {dd} over {rep['window_days']} days" if st == "confirmed"
                       else f"{name} pending, expected {nice_date(rep['settles_on'])}" if rep["settles_on"] else f"{name} pending")
                refs.append({"source_id": rep["report_id"], "detail": f"{place(s)} {ad} ({d}): {txt}."})
    by_pair = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in metrics}
    for a in allocs:
        ad, sid = a["ad_variant_id"], a["scope"]["scope_id"]
        lim = limit_in_force(view, sid, ad)
        if lim:
            refs.append({"source_id": lim["limit_id"],
                         "detail": f"Limit in force for {ad} in {place(scopes[sid])}: cap {usd(spend_cap(lim, by_pair[(ad, sid)]))}."})
        for d in by_pair[(ad, sid)]["_deliveries"]:
            dd = view.delivery(d)
            refs.append({"source_id": d, "detail": f"{ad} ran in {place(scopes[sid])} on {nice_date(dd['delivery_date'])} "
                                                   f"and spent {usd(dd['spend_usd'])}."})
    funded = {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocs}
    for m in metrics:
        key = (m["ad_variant_id"], m["scope"]["scope_id"])
        lim = limit_in_force(view, key[1], key[0])
        if key not in funded and lim and spend_cap(lim, m) < 1:
            refs.append({"source_id": lim["limit_id"], "detail": f"Limit in force blocks {key[0]} in {place(scopes[key[1]])}: "
                                                                 f"{_short(lim['reason'], 110)}"})
    for d in dict.fromkeys(re.findall(r"delivery_\d+", req["question"])):
        dd = view.delivery(d)
        if dd:
            b = benchmark_check(view, d)
            refs.append({"source_id": d, "detail": f"Named in the request: {dd['ad_id']} in {b['scope_id']} (eligible={b['eligible']}) on "
                                                   f"{nice_date(dd['delivery_date'])}, {usd(dd['spend_usd'])} spent"
                                                   + (f"; not a usable benchmark: {'; '.join(b['reasons'])[:140]}" if b["reasons"] else "")})
    for c in comparisons:
        if c.get("comparison_id"):
            refs.append({"source_id": c["comparison_id"], "detail": "Completed A/B comparison: " + "; ".join(c["varied"])})
    refs += list(extra)
    seen, out = set(), []
    for r in refs:
        if r["source_id"] not in seen:
            seen.add(r["source_id"])
            out.append(r)
    return out


# ---------------------------------------------------------------- fallback rationale

def fallback_rationale(view, metrics, allocs, unalloc, excluded):
    """Decision first, then the deciding numbers, what blocks the rest, and what would change the plan (<= 45 words)."""
    req = view.req
    scopes = {s["scope_id"]: s for s in view.scopes()}
    by_pair = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in metrics}
    sec = req["secondary_metric"].replace("_", " ")
    if allocs:
        head = "Fund " + " and ".join(f"{usd(a['allocation_usd'])} to {a['ad_variant_id']} in {place(scopes[a['scope']['scope_id']])}"
                                      for a in allocs[:3]) + "."
        m = by_pair[(allocs[0]["ad_variant_id"], allocs[0]["scope"]["scope_id"])]
        pv = m["primary"]["value"]
        pv = usd(pv) if m["primary"]["unit"] == "USD" else f"{pv}"
        why = (f" {m['ad_variant_id']} has the best {m['primary']['name'].replace('_', ' ')} ({pv}) with {sec} "
               f"{pct(m['secondary']['value'])} against the {req['secondary_operator']} {req['secondary_limit_pct']:g}% limit.")
        pk = next((p for a in allocs for p in by_pair[(a["ad_variant_id"], a["scope"]["scope_id"])].get("projections", [])
                   if p.get("package")), None)
        if pk:
            names = sorted({p["package"] for a in allocs for p in by_pair[(a["ad_variant_id"], a["scope"]["scope_id"])].get("projections", [])
                            if p.get("package")})
            t = pk["package_totals"]
            why = (f" Book {' + '.join(names)}: {t['outcomes']:g} planned qualifying outcomes, {sec} {t['bad']:g} of {t['den']:g} "
                   f"({pct(100 * t['bad'] / t['den'] if t['den'] else None)}) against the {req['secondary_operator']} "
                   f"{req['secondary_limit_pct']:g}% limit.")
    else:
        head, why = "Fund nothing today.", ""
    blocked = [f"{ad} in {place(scopes[sid])} ({reason.split(':')[0]})" for (ad, sid), reason in excluded.items()
               if sid in scopes][:2]
    tail = (" Not funded: " + "; ".join(blocked) + ".") if blocked else ""
    left = f" {usd(unalloc)} stays unallocated." if unalloc else ""
    watch = watchlist(view, metrics, allocs)
    change = f" {watch[0]['text']}" if watch else ""
    text = head
    for clause in (left, why, change, tail):  # most important first; drop whole clauses rather than cut mid-sentence
        if clause and len((text + clause).split()) <= 45:
            text += clause
    return text


def watchlist(view, metrics, allocs):
    """What would change the plan: pending results vs the decision deadline, flip margins of funded pairs,
    and the runner-up's cost gap. Pure arithmetic on the candidate table."""
    req = view.req
    out = []
    funded = {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocs}
    for m in metrics:
        s = m["secondary"]
        if s["status"] == "pending":
            reps = [r for d in m["_deliveries"] for r in view.secondary_reports(d, req["secondary_metric"])]
            settle = max((r["settles_on"] or "" for r in reps), default="")
            when = (f"settles {nice_date(settle)}, after the {nice_date(req['decision_deadline'])} deadline" if settle > req["decision_deadline"]
                    else f"settles {nice_date(settle)}, before the {nice_date(req['decision_deadline'])} deadline") if settle else "is pending"
            cap = max_bad_events(m.get("_pending_den"), req["secondary_operator"], req["secondary_limit_pct"])
            extra = f"; it passes with at most {cap} of {m['_pending_den']}" if cap is not None and m.get("_pending_den") else ""
            out.append({"pair": f"{m['ad_variant_id']}@{m['scope']['scope_id']}", "kind": "pending",
                        "text": f"{m['ad_variant_id']}'s {req['secondary_metric'].replace('_', ' ')} {when}{extra}."})
    for m in metrics:
        if (m["ad_variant_id"], m["scope"]["scope_id"]) in funded and m.get("_den"):
            f = flip_margin(m)
            if f is not None and f <= 3:
                out.append({"pair": f"{m['ad_variant_id']}@{m['scope']['scope_id']}", "kind": "flip",
                            "text": f"{f} more bad event(s) in {m['ad_variant_id']}'s cohort of {m['_den']} would break the limit."})
    return out


def benchmark_check(view, delivery_id):
    """Is a reference or peer delivery a fair benchmark for this request? Compares scope eligibility, the qualifying
    event, the measurement definition and the reporting window with the request."""
    d = view.delivery(delivery_id)
    if not d:
        return {"delivery_id": delivery_id, "comparable": False, "reasons": ["not visible at the cutoff"]}
    sc = view.s.scope[d["scope_id"]]
    reps = view.outcome_reports(delivery_id)
    events = sorted({r["event"] for r in reps})
    defs = sorted({r["measurement_definition"] for r in reps if r["measurement_definition"]})
    reasons = []
    if sc["case_id"] != view.case_id:
        reasons.append("peer or other-campaign scope")
    elif sc["eligible"] != 1:
        reasons.append(f"scope {sc['scope_id']} is not eligible for this booking")
    if view.req["success_event"] not in events:
        reasons.append(f"it does not report the qualifying event ({', '.join(events) or 'no events'})")
    for x in defs:
        if re.search(r"click|session|dashboard|placeholder|tracked starts|still open|incomplete|rolling", x, re.I):
            reasons.append(f"measurement definition: {x}")
    return {"delivery_id": delivery_id, "scope_id": sc["scope_id"], "eligible": sc["eligible"], "region": sc["region"],
            "device": sc["device"], "os": sc["os"], "channel": sc["channel"], "events": events, "definitions": defs,
            "delivery_date": d["delivery_date"], "comparable": not reasons, "reasons": reasons}


WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                     "october", "november", "december"], 1)}


def _date(text, year):
    from datetime import date as _d
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text or "")
    if m:
        return m.group(1)
    m = re.search(r"(" + "|".join(MONTHS) + r")\s+(\d{1,2})", text or "", re.I)
    return _d(year, MONTHS[m.group(1).lower()], int(m.group(2))).isoformat() if m else None


def test_feasibility(budget, rollout, media_per_arm=0.0, fees=0.0, total_quote=0.0, arms=2, required=None, available=None,
                     per_day=None, review_days=0, start=None, deadline=None):
    """Cost = arms x media + one-time fees (+ a total quote); available = budget - rollout. Result date = start (day zero)
    + ceil(required / assigned per day) delivery days + review days."""
    import math as _m
    from datetime import date as _d, timedelta
    cost = round(arms * float(media_per_arm or 0) + float(fees or 0) + float(total_quote or 0), 2)
    avail = round(float(budget) - float(rollout), 2)
    out = {"estimated_cost_usd": cost, "available_for_test_usd": avail, "fits_budget": cost <= avail + 1e-9}
    if required and per_day:
        days = _m.ceil(float(required) / float(per_day))
        out.update({"required_per_arm": required, "delivery_days": days})
        if available is not None:
            out["enough_available"] = float(available) >= float(required)
        if start:
            y, mo, dd = map(int, start.split("-"))
            res = _d(y, mo, dd) + timedelta(days=days + int(review_days or 0))
            out["result_date"] = res.isoformat()
            if deadline:
                out["fits_deadline"] = res.isoformat() <= deadline and out.get("enough_available", True)
    return out


def slot_terms(view, texts):
    """Test-slot terms written in a question or limit text: per-arm media, one-time fees, sample needs, start, review days."""
    year = int(view.as_of[:4])
    out = {}
    for t in texts:
        if not t:
            continue
        m = re.search(r"\$(\d+(?:\.\d+)?)(?:\s+of media)?(?:\s+for each arm|\s+per arm|-per-arm)", t, re.I)
        if m and "media_per_arm" not in out:
            out["media_per_arm"] = float(m.group(1))
            f = re.search(r"\$(\d+(?:\.\d+)?) once|setup (?:fee|charge) (?:of|is) \$(\d+(?:\.\d+)?)", t, re.I)
            out["fees"] = float(f.group(1) or f.group(2)) if f else 0.0
        for key, pat in [("required", r"(?:must book|takes|needs) (\d+) [\w ]*?(?:per arm|recipients|people|users)"),
                         ("available", r"(\d+) (?:available|approved unique \w+) per arm"),
                         ("per_day", r"(\d+) assigned per arm per day|assign (\d+) per arm each day|delivers (\d+) per arm per day")]:
            m = re.search(pat, t, re.I)
            if m and key not in out:
                out[key] = int(next(g for g in m.groups() if g))
        m = re.search(r"Allow (\w+) (?:more )?days? after delivery", t, re.I)
        if m and "review_days" not in out:
            out["review_days"] = WORDS.get(m.group(1).lower(), int(m.group(1)) if m.group(1).isdigit() else 0)
        m = re.search(r"test slot is ([^.]+)\.|clearance for the new \w+ begins ([^.]+)\.|Start ([A-Z]\w+ \d{1,2})", t)
        if m and "start" not in out:
            out["start"] = _date(next(g for g in m.groups() if g), year)
    m = re.search(r"report by ([A-Z]\w+ \d{1,2}|\d{4}-\d{2}-\d{2})|result (?:is )?needed by ([A-Z]\w+ \d{1,2}|\d{4}-\d{2}-\d{2})",
                  view.req["question"])
    if m:
        out["deadline"] = _date(next(g for g in m.groups() if g), year)
    return out


# ---------------------------------------------------------------- deterministic drafts (solver mode, and backfill)

def _goal_words(req):
    op = "at or below" if req["secondary_operator"] == "<=" else "at or above"
    primary = {"cost_per_outcome": "cost per qualifying outcome falls", "net_value": "net value per dollar rises",
               "max_confirmed_outcomes": "confirmed outcomes per dollar rise"}[req["objective"]]
    return f"Switch if {primary} and {req['secondary_metric'].replace('_', ' ')} stays {op} {req['secondary_limit_pct']:g}% once both arms settle."


def draft_test(view, allocs, asks, metrics=()):
    """Template proposed test on the lead funded ad (or the ad the question names, or the best confirmed candidate),
    using the question's draft idea when it gives one, priced and timed from stated slot terms."""
    best = sorted((m for m in metrics if m["primary"]["status"] == "confirmed"), key=lambda m: rank_key(view.req["objective"], m))
    ad = asks.get("test_ad") or (allocs[0]["ad_variant_id"] if allocs else best[0]["ad_variant_id"] if best else None)
    if not ad:
        return None
    idea = re.search(r"draft creative question is [‘'\"“](.+?)[’'\"”]", view.req["question"])
    change = idea.group(1).rstrip("?") if idea else "one creative edit"
    c = {"status": "proposed", "comparison_id": None, "arms": [f"current {ad}", f"{ad} with the proposed edit" if idea else f"{ad} with one creative edit"],
         "varied": [change if idea else "one creative element"],
         "held_fixed": ["audience", "placement", "offer", "CTA", "spend per arm"], "decision_rule": _goal_words(view.req)}
    lims = [limit_in_force(view, a["scope"]["scope_id"], a["ad_variant_id"]) for a in allocs]
    terms = slot_terms(view, [view.req["question"]] + [l["reason"] for l in lims if l])
    if asks.get("media_per_arm_usd") and "media_per_arm" not in terms:
        terms.update(media_per_arm=asks["media_per_arm_usd"], fees=asks.get("one_time_fees_usd", 0))
    if terms.get("media_per_arm"):
        rollout = sum(a["allocation_usd"] for a in allocs)
        f = test_feasibility(view.req["budget_usd"], rollout, terms["media_per_arm"], terms.get("fees", 0), required=terms.get("required"),
                             available=terms.get("available"), per_day=terms.get("per_day"), review_days=terms.get("review_days", 0),
                             start=terms.get("start"), deadline=terms.get("deadline"))
        c.update({k: f[k] for k in ("estimated_cost_usd", "available_for_test_usd", "fits_budget")})
        if "fits_deadline" in f:
            c.update({"fits_deadline": f["fits_deadline"], "result_date": f["result_date"], "delivery_days": f["delivery_days"]})
    return c


def _media_word(ad):
    p = ad["media_path"] or ""
    return "video" if p.endswith(".mp4") else "image" if p else "text-only copy"


def draft_keep_rec(view, allocs, compliance=None):
    """For "what should we keep visible?": keep the funded creative's verified detail (or its exact copy line and CTA)."""
    if not allocs:
        return None
    a = allocs[0]
    ad = view.ad(a["ad_variant_id"])
    v = (compliance or {}).get((a["ad_variant_id"], a["scope"]["scope_id"])) or {}
    line = (_sentences(ad["ad_copy"]) or [""])[0]
    return {"ad_variant_id": ad["ad_id"], "element": "approved creative (keep)",
            "proposed_change": f"Keep the delivered {_media_word(ad)} and the “{ad['cta']}” button unchanged."
                               + (f" Verified: {_short(v['reason'], 120)}" if v.get("reason") else ""),
            "reference": f"“{line}”" if line else (ad["media_path"] or ""), "source_id": ad["ad_id"]}


def draft_video_rec(view, metrics, allocs):
    """Open with the later segment that drew the most CTA clicks per 100 starts in a funded (else candidate) video."""
    from .media import mmss
    pairs = [(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocs] or [(m["ad_variant_id"], m["scope"]["scope_id"]) for m in metrics]
    by_pair = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in metrics}
    for pair in pairs:
        for d in by_pair[pair]["_deliveries"]:
            segs = view.segments(d)
            later = [s for s in segs[1:] if s["playbacks_at_start"] and s["cta_clicks"] is not None]
            if not later:
                continue
            best = max(later, key=lambda s: s["cta_clicks"] / s["playbacks_at_start"])
            first = segs[0]
            rate = lambda s: round(100 * (s["cta_clicks"] or 0) / s["playbacks_at_start"], 2) if s["playbacks_at_start"] else 0
            return {"ad_variant_id": pair[0], "element": "video opening",
                    "proposed_change": f"Test opening with the {mmss(best['segment_start_ms'])}–{mmss(best['segment_end_ms'])} shot.",
                    "reference": f"{mmss(best['segment_start_ms'])}–{mmss(best['segment_end_ms'])}",
                    "reason": f"It drew {rate(best)} CTA clicks per 100 starts versus {rate(first)} in the opening segment; judge the cut on qualifying outcomes.",
                    "source_id": best["segment_report_id"]}
    return None
