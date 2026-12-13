"""Output contract: column order, compact JSON cells, CSV writing and contract checks."""
import csv
import io
import json

HEADER = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
          "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]
JSON_COLS = [c for c in HEADER if c.endswith("_json")]


def clean(obj):
    """Drop internal keys (leading underscore) recursively."""
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [clean(x) for x in obj]
    return obj


def jcell(arr):
    return json.dumps(clean(arr), ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def money(x):
    """Integer when whole, else 2 decimals."""
    x = round(float(x), 2)
    return int(x) if x == int(x) else x


def to_row(plan):
    return {
        "case_id": plan["case_id"],
        "allocations_json": jcell(plan["allocations"]),
        "unallocated_budget_usd": str(money(plan["unallocated_budget_usd"])),
        "decision_metrics_json": jcell(plan["decision_metrics"]),
        "creative_recommendations_json": jcell(plan.get("creative_recommendations", [])),
        "comparisons_json": jcell(plan.get("comparisons", [])),
        "evidence_refs_json": jcell(plan.get("evidence_refs", [])),
        "rationale": " ".join((plan.get("rationale") or "").split()),
    }


def write_csv(rows, path):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def check_csv(path, expected_ids):
    """Contract checks on a written file. Returns a list of problems (empty = valid)."""
    problems = []
    raw = open(path, "rb").read()
    if b"\r\n" in raw:
        problems.append("CRLF line endings")
    text = raw.decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(text)))
    header = text.split("\n", 1)[0]
    if header != ",".join(HEADER):
        problems.append(f"header mismatch: {header}")
    ids = [r["case_id"] for r in rows]
    if len(rows) != len(expected_ids):
        problems.append(f"{len(rows)} records, expected {len(expected_ids)}")
    if set(ids) != set(expected_ids) or len(set(ids)) != len(ids):
        problems.append(f"case_id coverage mismatch: missing {sorted(set(expected_ids) - set(ids))[:5]}, "
                        f"extra {sorted(set(ids) - set(expected_ids))[:5]}, dupes {len(ids) - len(set(ids))}")
    for r in rows:
        for c in JSON_COLS:
            try:
                v = json.loads(r[c])
            except Exception as e:  # noqa: BLE001 - report any parse failure
                problems.append(f"{r['case_id']}.{c}: invalid JSON ({e})")
                continue
            if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
                problems.append(f"{r['case_id']}.{c}: not an array of objects")
            if "\n" in r[c] or r[c] != jcell(v):
                problems.append(f"{r['case_id']}.{c}: not compact single-line JSON")
        try:
            float(r["unallocated_budget_usd"])
        except ValueError:
            problems.append(f"{r['case_id']}: unallocated_budget_usd not numeric")
    return problems
