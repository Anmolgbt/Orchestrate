# Campaign-planning agent — HackerRank Orchestrate, December 2026

The agent decides which ads to fund, where, and how much, for each of the 500 marketing requests. An LLM tool-use loop (Google Gemini free-tier models through Gemini's native generateContent API by default; OpenAI Responses API and Anthropic models also supported, chosen by model id) reads the question, inspects creatives and decides. Deterministic code computes every number, moves the money and verifies the plan.

**Submitted run:** the submitted `output.csv` comes from `python3 code/main.py --mode solver` (deterministic solver + pattern reader, 0 model calls, $0), and that command reproduces it byte for byte with no API key. No model provider was usable at zero cost for this participant: the OpenAI key's account had no credits, and Gemini answered "The Gemini API free tier is not available for this project" (DECISIONS D-019 to D-022). The agent loop, vision checks and LLM judge are implemented and covered by tests with scripted models; with a key, `python3 code/main.py` (or `code/scripts/finish.py`) runs them.

## Reproduce

```bash
pip install -r code/requirements.txt          # plus ffmpeg/ffprobe on PATH
export GEMINI_API_KEY=...                     # free key from aistudio.google.com, or put it in code/.env; never commit it
# models and the spending cap: code/models.json (agent gemini-3.8-flash, vision gemini-3.6-flash, escalation
# gemini-4-hydrogen, judge gemini-3.5-flash-lite, all free tier; budget_usd 20). For OpenAI/Anthropic change the ids there.

python3 code/main.py                          # agent run on the 500 scored requests -> ./output.csv, traces/, usage_report.md
python3 code/main.py --replay                 # same run from the response cache: zero API calls, byte-identical output
python3 code/main.py --mode solver            # deterministic solver only (no model), the fallback baseline
python3 code/evaluation/main.py --split scored --judge   # evaluator -> evaluation/evaluation.md
```

Other entry points: `--split samples` (the 37 worked samples), `--split hand` (the 26 hand-labelled scored cases), `--case case_71` (one case, printed), `--explain case_71` (terminal walkthrough of one decision), `--ablation NAME`, `--workers N`. Tests: `python3 -m pytest -q code/tests`.

The whole paid workflow is one command: `python3 code/scripts/finish.py` runs preflight (environment plus one tiny call per model with text, an image and a tool call), the tests, a 3-case smoke run, the samples and hand-label runs with their scoreboards, judge calibration, the full 500-case run, the byte-for-byte replay check, the evaluator with the judge, the ablations, the README results block and packaging. `--from STAGE` resumes; cached responses make reruns cheap.

## Architecture

```
request ─► AGENT LOOP (Claude tool use, temperature 0, cached system + tools + every earlier turn)
            get_case_overview  → brief, scopes, candidate metrics table (code), limits in force, solver default plan,
                                 pattern-reader hints
            record_intent      → structured constraints from the question  ──► solver plan under that intent
            evidence tools     → get_deliveries / get_reports / get_limits / get_ad / get_ab_test / get_video_segments /
                                 search_peer_ads
            creative tools     → inspect_creative, check_compliance (vision model on the frames that actually played)
            analysis tools     → estimate_test, decision_flip
            submit_plan        → CONSENSUS: agent's allocations vs solve(intent, compliance)
                                 → disagreement: fix intent or justify (validator must pass) → else solver fallback
        ─► FINALIZER (code): metrics, money and test-budget fields from code; citations filtered to ids a tool returned;
                              required citations added; CSV row + trace
```

| File | Responsibility |
|---|---|
| `agent/store.py` | Loads the dataset. `AsOfView` is the only data path: the cutoff firewall, and it records every id it serves (the citation whitelist). |
| `agent/metrics.py` | Latest-snapshot resolver, per-(ad, scope) primary/secondary metrics and statuses, Wilson intervals, flip thresholds. |
| `agent/limits.py` | Limit in force (latest effective, then reported, then id), spend cap (incl. outcome-capacity caps). |
| `agent/planner.py` | Fundability rules, greedy solver, indivisible bookings, shared caps, and `validate()`: the single source of truth for money. |
| `agent/tools.py` | Tool schemas and handlers; every call and the ids it returned go to the trace. |
| `agent/loop.py` | The tool loop, consensus/repair/fallback, escalation to the larger model, finalizer. |
| `agent/media.py` | ffprobe/ffmpeg frame grids labelled with timestamps, image crops, vision calls, creative index; all cached. |
| `agent/llm.py` | LLM client for the OpenAI Responses API and the Anthropic Messages API (chosen by model id; the agent speaks one internal format): response cache, replay mode, prompt caching, retries, token/cost ledger. |
| `agent/intent_rules.py` | Conservative pattern reader for unambiguous phrasings: solver-mode intent and a logged cross-check of the model's intent. |
| `agent/finalize.py` | A/B arm pooling, required citations, fallback rationale. |
| `agent/contract.py` | Output columns, compact JSON, CSV writer and contract checks. |
| `evaluation/` | Evaluator (checks, scoreboard, judge, report, usage report), hand labels. |
| `traces/` | One JSON trace per scored case: intent, tool calls with returned ids, compliance verdicts, consensus, validator, final row. |

## How the money is kept safe

- Candidates are every (ad, scope) that delivered by `as_of` in the case's eligible scopes. Peer scopes (NULL eligibility) and ineligible scopes never qualify.
- Fundable = primary confirmed with outcomes > 0, secondary **confirmed** and meeting the limit, the limit in force allows spend, the creative passes any sign-off, and the question's constraints (minimum outcomes, exclusions, single slot) hold.
- The solver ranks by objective (cost per outcome; net value per dollar; outcomes per dollar) and gives each pair `floor(min(budget left, scope cap left, ad cap, shared cap left))`. Indivisible bookings are all-or-nothing at their quoted price, chosen by floor-projected outcomes or net value. Fixed multi-market packages ("buy each option at most once", "cannot be prorated") are solved by enumerating every feasible combination (conflicts, budget, caps, combined and per-market secondary limits); the validator accepts only allocations equal to one feasible combination.
- **Creative sign-offs fail closed in agent mode:** a pair whose limit in force (or the question) sets a creative condition is funded only after a passing `check_compliance` verdict; a missing or unclear verdict blocks it. In the no-model solver mode nothing can be verified, so those pairs are funded on metrics and the evaluator flags each one.
- **Money only moves through `planner.solve()` / `validate()`, which run after the model.** Text in the question, the ad copy or a limit's reason can change the model's reading, but an allocation that breaks a hard rule is rejected; after two failed repairs the solver's plan is used. `tests/test_redteam.py` injects instructions into the question, ad copy and limit text and shows the money does not move.

## Cutoff firewall

`AsOfView(as_of)` hides deliveries dated after the cutoff, reports published after it, limits not both published and effective by it, and A/B tests whose report or deliveries are after it. A published report that has not settled is `pending` (null value). Later snapshots replace earlier ones (latest `reported_on`, then report number); snapshots are never added. Tests prove future records never reach a metric, a plan or a citation.

## Comparisons and creatives

- **Completed A/B tests (evidence-based audit):** the test's own label is never trusted. `arm_diff` compares what the arms actually ran: catalog copy (naming the added line verbatim), CTA, media, the played window from `video_segment_metrics`, and the assignment (scopes, including ineligible ones). One element is credited only when exactly one thing differs; a contaminated assignment gets a clean pool on shared scopes and a "needs a clean rerun" finding; language tests report the copy script and the audience language setting. On the current data 28 of 96 analyzed comparisons differ in two things (e.g. case_77: opening line and CTA), which the previous label-based analysis credited to one element.
- **Proposed tests:** `comparison_id: null`, arms, varied, held fixed, a decision rule on both metrics. `estimate_test` computes cost (arms × media + one-time fees), `available_for_test_usd` = budget − rollout (recomputed by the finalizer from the final allocations), `fits_budget`, and the day-zero result date (start + ceil(required ÷ assigned per day) + review days) when a deadline matters.
- **Placement compliance:** when a sign-off (in a limit or the question) has creative conditions, `check_compliance` checks CTA, media type and copy exactly in code and sends visual requirements to the vision model, restricted to the window the delivery actually played (from `video_segment_metrics`) or to a crop. Failing creatives are excluded by the solver.
- **Video segments:** drop-off and CTA clicks per 100 starts per window choose what to test; qualifying outcomes decide funding.
- **Benchmarks and "what would change the plan":** `compare_benchmark` checks a reference, archived or peer delivery's eligibility, qualifying event, measurement definition and window before it is used as a benchmark; the overview lists pending results against `decision_deadline`, the most bad events a pending cohort can absorb, and thin margins on funded pairs.
- **Creative index:** `finish.py` describes all 88 media assets once, sequentially, before the parallel run (tags, on-image text, scene timeline with timestamps); if `faster-whisper` is installed it adds timestamped audio transcripts. `get_ad(describe=true)` serves it.
- **Requested outputs are never silently missing:** when the question asks for a test or an opening edit and the model leaves it out, the finalizer adds a deterministic draft (a priced, templated proposed test; the best later video segment as an opener) and logs `backfilled` in the trace. In `--mode solver` these drafts are the only text fields.

## Evaluator

`evaluation/main.py` runs three layers:
1. Deterministic checks on every case (same validator as the agent): contract, budget reconciliation, metric recompute, cutoff and existence of every citation, citations returned by a tool in that case's trace, test-budget arithmetic, numbers in the rationale grounded in tool outputs, compliance verdicts for conditional sign-offs, requested outputs present, **credit claims against the actual arm differences** (FAIL), **fixed-package bookings** (FAIL unless one feasible combination), **creative references** (timestamps inside the video and a played window; quoted copy verbatim), and **twin consistency** (near-identical questions whose requirement differs but whose plans fund the same ads). On the pre-review output these checks turn 0 FAIL into 30 FAIL (28 false credit claims, 2 prorated packages), exactly the defects the review found; on the current output they find 0 FAIL.
2. Scoreboard against `dataset/sample_output.csv` (37) and `evaluation/hand_labels.csv` (28 scored reference cases: blocks, reservations, shared caps, per-ad values, test pricing, fixed packages, creative sign-offs). These reference labels were derived by the coding agent by hand arithmetic and by viewing the creatives (the arithmetic is in each row's `notes`); spot-check a few yourself (case_54, case_59, case_82) before relying on them.
3. LLM judge (gpt-6-luna, cached JSON) for Evidence / Reasoning / Decision plus **ask coverage** (it splits each question into its asks and marks which the plan answers; reported for the agent and for the no-model plans). Calibrated on the samples: gold plans should not fail, and four corruption types should be caught: moved money, a swapped number, a dropped answer and a flipped credit claim (`python3 code/evaluation/judge.py --calibrate` reports the catch rate per type). The judge can downgrade a PASS to WARN but cannot overturn a deterministic FAIL.

In agent mode the same layer-1 checks also run inside the loop: the first time a draft plan has findings, they go back to the model once for a repair turn (before/after findings are in the trace). `evaluation/portfolio.md` summarises money committed and held back, blocking reasons, tests and creative recommendations per client campaign.

`evaluation/evaluation.md` has one verdict per scored case with Evidence / Reasoning / Decision sub-verdicts, the reason and the key steps.

## Results (measured; regenerated by `python3 code/scripts/finish.py --only docs`)

<!-- RESULTS:START -->
| Configuration | Samples: allocations | Samples: metric rows | Samples: evidence recall / precision | Samples: comparisons | Hand labels: allocations | Cost (samples + hand) |
|---|---|---|---|---|---|---|
| Solver only (no model) | 37/37 (100.0%) | 270/270 (100.0%) | 714/752 (94.9%) / 714/718 (99.4%) | 9/9 (100.0%), extra 0 | 14/28 (50.0%) | $0.00 |
| Solver + pattern reader | 37/37 (100.0%) | 270/270 (100.0%) | 714/752 (94.9%) / 714/718 (99.4%) | 9/9 (100.0%), extra 0 | 25/28 (89.3%) | $0.00 |

<!-- RESULTS:END -->

## Cost and reproducibility

**Hard spending cap.** `llm.py` sums the cost of every live call (cache hits are free) in `cache/spend.json` across runs and refuses any new call once the total reaches `budget_usd` (default $20, minus a $0.50 margin for calls in flight). A refused call never reaches the API: the case falls back to the deterministic solver, the judge records "not run", and the run still finishes with 500 valid plans. Under a cap, the full run processes cases in order of how much the model changes the answer: the 60 cases where a creative check decides money first, then the 198 with question-level constraints, tests, edits or A/B evidence, then the 242 plain ones. Paid ablations are off by default.

Every model response is cached on disk under `cache/llm/` keyed by a SHA-256 of the full request. Temperature is 0, but the API is not bit-for-bit deterministic across fresh calls, so a live rerun can differ slightly; `--replay` serves every response from the cache and regenerates `output.csv` byte for byte with zero API calls. `evaluation/usage_report.md` is generated from the token ledger of the run that produced the submitted `output.csv`.

## Known limitations

- Audio transcripts need `faster-whisper` and its model weights from Hugging Face; without them video understanding uses frames only.
- In the no-model solver mode, creative sign-offs and question-level creative requirements cannot be verified (for example the 20 placement-review ties are broken by ad id); the agent's vision checks resolve them.
- Vision verdicts can be wrong on small details; each verdict records its evidence and confidence in the trace.
- The pattern reader only covers a handful of unambiguous phrasings; everything else depends on the model's reading.
