"""Generate evaluation/usage_report.md from the token ledger of a run.

  python3 code/evaluation/usage.py --ledger code/evaluation/runs/ledger-<run>.jsonl --requests 500
"""
import argparse
import collections
import json
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from agent.llm import PRICES  # noqa: E402

FIELDS = ["input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"]


def build(ledger, n_requests, title_note=""):
    rows = [json.loads(line) for line in Path(ledger).read_text(encoding="utf-8").splitlines() if line.strip()] if Path(ledger).exists() else []
    if not rows:
        return ("# Token usage and cost\n\n"
                f"The run that produced this output.csv made **0 model calls** ({n_requests} requests, deterministic solver mode "
                "`python3 code/main.py --mode solver`). Total tokens: 0. Estimated cost: $0.00 (per request: 0 tokens, $0.00).\n")
    by = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        k = (r["model"], r["purpose"])
        by[k]["calls"] += 1
        by[k]["served_from_cache"] += bool(r.get("cache_hit"))
        for f in FIELDS:
            by[k][f] += r.get(f, 0)
        by[k]["cost_micro"] += round((r.get("cost_usd") or 0) * 1e6)
    models = collections.defaultdict(lambda: collections.Counter())
    for (m, _), c in by.items():
        models[m].update(c)
    tot = collections.Counter()
    for c in models.values():
        tot.update(c)
    tok = lambda c: sum(c[f] for f in FIELDS)
    usd = lambda c: c["cost_micro"] / 1e6
    from agent.llm import provider
    names = {"openai": "OpenAI (Responses API)", "gemini": "Google Gemini API (generateContent)",
             "anthropic": "Anthropic (Messages API)"}
    providers = ", ".join(sorted({names[provider(m)] for m in models})) or "none (no model calls)"
    lines = ["# Token usage and cost", "",
             f"Run ledger: `{Path(ledger).name}`. Requests in the run: {n_requests}. Provider: {providers}. {title_note}", "",
             "Input tokens are split into uncached input, cache writes (prompt caching of the system prompt and tool schemas) and cache reads. "
             "`served from cache` counts calls answered from the on-disk response cache during this run; their tokens and cost are "
             "those of the original API call that produced the cached response.", "",
             "## Per model", "",
             "| model | calls | served from cache | input | cache write | cache read | output | total tokens | est. cost (USD) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for m, c in sorted(models.items()):
        lines.append(f"| {m} | {c['calls']} | {c['served_from_cache']} | {c['input_tokens']:,} | {c['cache_creation_input_tokens']:,} | "
                     f"{c['cache_read_input_tokens']:,} | {c['output_tokens']:,} | {tok(c):,} | {usd(c):.4f} |")
    lines.append(f"| **total** | {tot['calls']} | {tot['served_from_cache']} | {tot['input_tokens']:,} | {tot['cache_creation_input_tokens']:,} | "
                 f"{tot['cache_read_input_tokens']:,} | {tot['output_tokens']:,} | {tok(tot):,} | {usd(tot):.4f} |")
    lines += ["", "## Per model and purpose", "", "| model | purpose | calls | total tokens | est. cost (USD) |", "|---|---|---|---|---|"]
    for (m, p), c in sorted(by.items()):
        lines.append(f"| {m} | {p} | {c['calls']} | {tok(c):,} | {usd(c):.4f} |")
    n = max(1, n_requests)
    lines += ["", "## Per request (averaged over the requests in the run)", "",
              f"- Model calls per request: {tot['calls'] / n:.2f}",
              f"- Input tokens per request (uncached + cache write + cache read): {(tot['input_tokens'] + tot['cache_creation_input_tokens'] + tot['cache_read_input_tokens']) / n:,.0f}",
              f"- Output tokens per request: {tot['output_tokens'] / n:,.0f}",
              f"- Total tokens per request: {tok(tot) / n:,.0f}",
              f"- Estimated cost per request: ${usd(tot) / n:.4f}",
              f"- Estimated total cost: ${usd(tot):.2f}", "",
              "## Prices used (USD per million tokens: input / cache write 5m / cache read / output)", ""]
    for m, p in PRICES.items():
        lines.append(f"- {m}: {p[0]} / {p[1]} / {p[2]} / {p[3]}")
    lines += ["", "Source: https://platform.claude.com/docs/en/about-claude/pricing, fetched 2026-12-12 (the page shows no last-updated date)."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--requests", type=int, default=500)
    ap.add_argument("--out", type=Path, default=CODE / "evaluation" / "usage_report.md")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    a.out.write_text(build(a.ledger, a.requests, a.note), encoding="utf-8")
    print(f"wrote {a.out}")
