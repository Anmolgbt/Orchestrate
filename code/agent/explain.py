"""`python3 code/main.py --explain case_id`: terminal walkthrough of one decision
(request -> scopes -> metrics -> limits/compliance -> comparisons -> plan)."""
import json
import textwrap

from .finalize import pct, usd
from .limits import limit_in_force, spend_cap


def explain(store, case_id, plan=None):
    from .agent import solver_plan
    view = store.view(case_id)
    r = view.req
    w = lambda s, ind="  ": print(textwrap.fill(s, 150, initial_indent=ind, subsequent_indent=ind))
    print(f"== {case_id} {r['campaign_id']}  as_of={r['as_of']} deadline={r['decision_deadline']} budget={usd(r['budget_usd'])} "
          f"objective={r['objective']} value={r['outcome_value_usd']} incentive={r['incentive_cost_usd']}")
    print(f"   success={r['success_event']}  secondary={r['secondary_metric']} {r['secondary_operator']} {r['secondary_limit_pct']:g}%")
    w(r["question"])
    print("-- scopes")
    for s in view.scopes():
        print(f"   {s['scope_id']:<11} elig={s['eligible']} cap={s['max_spend_usd']} {s['country']}/{s['region']} | {s['audience'][:50]} | "
              f"{s['channel']} {s['device']} {s['os']} {s['language']} {s['age_band']}")
    plan = plan or solver_plan(view)
    print("-- candidate metrics (eligible scopes, deliveries <= as_of)")
    for m in plan["decision_metrics"]:
        p, s = m["primary"], m["secondary"]
        lim = limit_in_force(view, m["scope"]["scope_id"], m["ad_variant_id"])
        cap = spend_cap(lim, m)
        print(f"   {m['ad_variant_id']:<7}@{m['scope']['scope_id']:<10} spend={usd(m['spend_usd']):>7} q={m['qualifying_outcomes']} "
              f"{p['name'][:4]}={p['value']}({p['status'][:4]}) sec={pct(s['value'])}[{m.get('_num')}/{m.get('_den')}]({s['status'][:4]}) "
              f"meets={s['meets_limit']} dels={','.join(m['_deliveries'])} lim={lim['limit_id'] if lim else '-'} cap={cap}")
        if lim:
            w(lim["reason"], "        ")
    for sc in view.scopes():
        if sc["eligible"] != 1:
            for d in view.deliveries(scope_id=sc["scope_id"]):
                print(f"   (ineligible {sc['scope_id']}) {d['ad_id']} {d['delivery_id']} spend={d['spend_usd']}")
    for c in plan["comparisons"]:
        print(f"-- comparison {c.get('comparison_id')} [{c['status']}]")
        w(c.get("finding") or c.get("decision_rule") or "", "     ")
    peers = view.peer_ads()
    if peers:
        print("-- peer ads:", ", ".join(f"{a['ad_id']}({a['brand']})" for a in peers))
    ads = sorted({m["ad_variant_id"] for m in plan["decision_metrics"]})
    print("-- ads")
    for a in ads:
        ad = view.ad(a)
        print(f"   {a}: cta={ad['cta']} media={ad['media_path'] or 'text-only'}")
        w(str(ad["ad_copy"]), "        ")
    print("-- plan")
    print("   allocations:", json.dumps([(a["ad_variant_id"], a["scope"]["scope_id"], a["allocation_usd"]) for a in plan["allocations"]]),
          " unallocated:", plan["unallocated_budget_usd"])
    tr = plan.get("_trace", {})
    if tr.get("excluded"):
        print("   excluded:", json.dumps(tr["excluded"])[:600])
    if tr.get("consensus"):
        print("   consensus:", json.dumps(tr["consensus"])[:400])
    w("rationale: " + plan["rationale"], "   ")
