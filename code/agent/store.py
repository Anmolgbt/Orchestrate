"""Dataset access. `AsOfView` is the only path agent code uses to read records: it is the cutoff firewall.

Hidden by the firewall: deliveries dated after `as_of`, reports published after `as_of`, limits that are not
both published and effective by `as_of`, A/B arms whose report or deliveries are after `as_of`.
A report that is published but not settled stays visible and is resolved as `pending` by metrics.py.
"""
import csv
import os
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("DATASET_DIR", CODE_DIR.parent / "dataset"))

TABLES = ["case_scopes", "delivery_report", "outcome_reports", "secondary_reports",
          "ad_limits", "ads", "ab_tests", "video_segment_metrics"]
FLOATS = ["budget_usd", "outcome_value_usd", "incentive_cost_usd", "secondary_limit_pct"]


def _num(v):
    return None if v in (None, "") else float(v)


class Store:
    """Loads every table once. Never reads sample_output.csv."""

    def __init__(self, data_dir=DATA_DIR):
        self.dir = Path(data_dir)
        self.t = {}
        for name in TABLES:
            con = sqlite3.connect(self.dir / f"{name}.sqlite")
            con.row_factory = sqlite3.Row
            self.t[name] = [dict(r) for r in con.execute(f"select * from {name}")]
            con.close()
        self.requests = {}
        self.split = {}
        for split, fname in [("scored", "marketing_requests.csv"), ("samples", "sample_marketing_requests.csv")]:
            with open(self.dir / fname, encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    for k in FLOATS:
                        r[k] = _num(r.get(k))
                    self.requests[r["case_id"]] = r
                    self.split.setdefault(split, []).append(r["case_id"])
        self.briefs = {}
        for p in sorted((self.dir / "campaign_briefs").glob("*.md")):
            text = p.read_text(encoding="utf-8")
            m = re.search(r"campaign_\d+", text)
            if m:
                self.briefs[m.group(0)] = text
        self._index()

    def _index(self):
        by = lambda rows, key: _group(rows, key)
        self.scope = {r["scope_id"]: r for r in self.t["case_scopes"]}
        self.scopes_by_case = by(self.t["case_scopes"], "case_id")
        self.delivery = {r["delivery_id"]: r for r in self.t["delivery_report"]}
        self.deliveries_by_scope = by(self.t["delivery_report"], "scope_id")
        self.deliveries_by_ad = by(self.t["delivery_report"], "ad_id")
        self.outcomes_by_delivery = by(self.t["outcome_reports"], "delivery_id")
        self.secondary_by_delivery = by(self.t["secondary_reports"], "delivery_id")
        self.limits_by_scope = by(self.t["ad_limits"], "scope_id")
        self.ad = {r["ad_id"]: r for r in self.t["ads"]}
        self.ads_by_campaign = by(self.t["ads"], "campaign_id")
        self.ab_by_delivery = by(self.t["ab_tests"], "delivery_id")
        self.ab_by_id = by(self.t["ab_tests"], "comparison_id")
        self.segments_by_delivery = by(self.t["video_segment_metrics"], "delivery_id")
        self.ids = set(self.scope) | set(self.delivery) | set(self.ad) | set(self.ab_by_id) | set(self.requests)
        for name, key in [("outcome_reports", "report_id"), ("secondary_reports", "report_id"),
                          ("ad_limits", "limit_id"), ("video_segment_metrics", "segment_report_id")]:
            self.ids |= {r[key] for r in self.t[name]}

    def view(self, case_id):
        return AsOfView(self, self.requests[case_id])


def _group(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out


class AsOfView:
    """Everything the agent may see for one request, cut at `as_of` (inclusive)."""

    def __init__(self, store, request):
        self.s = store
        self.req = request
        self.case_id = request["case_id"]
        self.as_of = request["as_of"]
        self.seen = {self.case_id}  # every record id this view has served: the citation whitelist

    def _saw(self, rows, key):
        self.seen.update(r[key] for r in rows)
        return rows

    def brief(self):
        return self.s.briefs.get(self.req["campaign_id"], "")

    def scopes(self):
        """All scopes attached to this case (eligible 1 and 0). Scopes are static, not dated."""
        return self._saw(sorted(self.s.scopes_by_case.get(self.case_id, []), key=_idkey("scope_id")), "scope_id")

    def eligible_scopes(self):
        return [s for s in self.scopes() if s["eligible"] == 1]

    def deliveries(self, scope_id=None, ad_id=None):
        rows = self.s.deliveries_by_scope.get(scope_id, []) if scope_id else self.s.deliveries_by_ad.get(ad_id, [])
        return self._saw(sorted((d for d in rows if d["delivery_date"] <= self.as_of
                                 and (ad_id is None or d["ad_id"] == ad_id)), key=_idkey("delivery_id")), "delivery_id")

    def delivery(self, delivery_id):
        d = self.s.delivery.get(delivery_id)
        return self._saw([d], "delivery_id")[0] if d and d["delivery_date"] <= self.as_of else None

    def outcome_reports(self, delivery_id, event=None):
        return self._saw([r for r in self.s.outcomes_by_delivery.get(delivery_id, [])
                          if r["reported_on"] <= self.as_of and (event is None or r["event"] == event)], "report_id")

    def secondary_reports(self, delivery_id, metric=None):
        return self._saw([r for r in self.s.secondary_by_delivery.get(delivery_id, [])
                          if r["reported_on"] <= self.as_of and (metric is None or r["metric"] == metric)], "report_id")

    def limits(self, scope_id, ad_id=None):
        """Limits both published and effective by the cutoff. Announced-for-later rows are hidden."""
        return self._saw([l for l in self.s.limits_by_scope.get(scope_id, [])
                          if l["effective_on"] <= self.as_of and l["reported_on"] <= self.as_of
                          and (ad_id is None or l["ad_id"] == ad_id)], "limit_id")

    def ad(self, ad_id):
        a = self.s.ad.get(ad_id)
        return self._saw([a], "ad_id")[0] if a else None

    def campaign_ads(self):
        return self._saw(sorted(self.s.ads_by_campaign.get(self.req["campaign_id"], []), key=_idkey("ad_id")), "ad_id")

    def ab_tests_for(self, delivery_ids):
        """Completed comparisons touching these deliveries, visible only when every arm is visible."""
        ids = sorted({a["comparison_id"] for d in delivery_ids for a in self.s.ab_by_delivery.get(d, [])})
        out = {}
        for cid in ids:
            rows = self.s.ab_by_id[cid]
            if all(r["reported_on"] <= self.as_of and self.delivery(r["delivery_id"]) for r in rows):
                out[cid] = sorted(rows, key=lambda r: (r["arm_id"], _idnum(r["delivery_id"])))
        self.seen.update(out)
        return out

    def segments(self, delivery_id):
        return self._saw(sorted((v for v in self.s.segments_by_delivery.get(delivery_id, [])
                                 if v["reported_on"] <= self.as_of), key=lambda v: v["segment_start_ms"]),
                         "segment_report_id")

    def peer_ads(self):
        return [a for a in self.campaign_ads() if a["ad_source"] == "peer"]


def _idnum(x):
    m = re.search(r"(\d+)$", x or "")
    return int(m.group(1)) if m else -1


def _idkey(field):
    return lambda r: _idnum(r[field])
