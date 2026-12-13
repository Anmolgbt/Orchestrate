# Interview notes

**What ran (say this plainly):** the submitted CSV comes from the deterministic solver + pattern reader, with 0 model calls. I tried three providers at zero cost: my OpenAI key had no credits, and Gemini's free tier was refused for my project. I chose not to pay. The LLM agent (15 tools, consensus with the solver, repair turn, vision compliance) and the LLM judge are built and tested with scripted models (42 tests), and one command runs them with a key. Because money only moves through `planner.solve()`/`validate()`, the model would change the reading of each question, never the money rules.

## 1. 30-second pitch
A Claude tool-use agent that reads each request, inspects the creative when a sign-off depends on it, and records its reading as structured intent. Deterministic code computes every metric and moves every dollar: the solver allocates under the agent's intent and the validator rejects anything that breaks a hard rule. The deterministic core reproduces all 37 worked samples exactly (allocations 37/37, unallocated 37/37, metric rows 270/270), and the evaluator checks every one of the 500 plans the same way.

## 2. Architecture (say it in mechanisms)
- "Every read goes through `AsOfView`; it hides anything dated after `as_of` and records the ids it served."
- "The model never writes an amount. It calls `record_intent`; `planner.solve()` turns intent plus compliance verdicts into money; `planner.validate()` runs after the model."
- "On `submit_plan`, the agent's allocations are compared with the solver's. A mismatch goes back to the model with both plans and the validator's findings. It must fix its intent or justify; an invalid plan is replaced by the solver's plan after two tries; a case that never submits escalates to the larger model once."
- "Citations are filtered to ids a tool returned in that case; the required set (case, scopes, latest reports per candidate delivery, binding limit and delivery per funded pair) is always added."

## 3. Safety
- Cutoff firewall (`store.py`), tested with future-dated deliveries, reports and limits (`tests/test_redteam.py`).
- Injection-proof money path: instructions injected into the question, ad copy and limit text do not move money; a fake model that obeys the injection is overruled by the validator (test).
- Untrusted model intent is type-coerced (`norm_intent`).
- Number grounding: the evaluator flags any number in a rationale or finding that does not appear in tool outputs or recomputed metrics.

## 4. Code map
`store.py` firewall · `metrics.py` snapshots and metrics · `limits.py` limit in force · `planner.py` solver + validator · `tools.py` tools · `loop.py` loop + consensus · `media.py` frames + vision · `llm.py` cache/replay/ledger · `intent_rules.py` pattern reader · `finalize.py` A/B pooling + refs · `contract.py` CSV · `evaluation/` checks, scoreboard, judge, reports.

## 5. Evaluation
- Layer 1 deterministic checks on all 500 (validator, metric recompute, cutoff, citation retrieval, budget, test arithmetic, number grounding, compliance verdicts present, requested outputs present).
- Layer 2 scoreboard: samples (37) and 28 reference-labelled scored cases (labels derived by the coding agent with the arithmetic in each row's notes; spot-check case_54, case_59, case_82 yourself before the interview).
- Layer 3 judge (gemini-3.5-flash-lite) calibrated on gold vs corrupted sample plans; if it was not run, the report says "Layer 3 was not run".

## 6. Production monitoring
Report-latency drift (share of pending secondaries), pending rate, compliance-failure rate, consensus disagreement rate, solver-fallback rate, judge drift against a fixed calibration set, cost per case and cache-hit rate from the ledger.

## 7. What is novel
- Evidence-based A/B auditor: "we don't trust a test's label; we diff the creatives, what played and who saw it" (`finalize.arm_diff`).
- Fail-closed creative compliance with an evaluator-in-the-loop repair turn.
- Vision compliance on the footage that actually played: `video_segment_metrics` gives each delivery's playback window; only those frames are inspected (case_71: the cheaper JBL arm played 31.7–35.8 s, side-profile shots the signed handoff rejects).
- Two independent readings of the question (model intent and a conservative pattern reader), compared and logged.
- Portable replay: vision calls are cached by semantic key (media, window, crop, question), so `--replay` reproduces the CSV on a machine without ffmpeg.

## 8. Regression stories (from DECISIONS.md)
1. README claimed "solver-only 18/26 on hand labels" before I measured it; the run said 14/26. Fixed the README; rule: no number without a command behind it.
2. Pattern reader (D-005): hand labels 14/26 → 23/26, samples unchanged at 37/37. Checked four cases by hand arithmetic (blocks floor(150×108/1453.08)=11 vs 7; reservations 21×(9.20−0.55)−135 = 46.65 vs 26).
3. Deterministic drafts (D-008): sample comparisons 2/9 → 9/9 with 0 extra, feasibility fields 0/6 → 6/6, allocations unchanged. Used in agent mode only to backfill what the model omits.
4. Review-driven A/B audit (D-009/D-014): the label-based analysis claimed single-element credit in 96/96 comparisons; diffing what the arms actually ran shows 28 differ in two things (case_77 opening line + CTA; case_219 treatment pooled an ineligible scope). The new evaluator check turns the old output from 0 FAIL into 30 FAIL (28 credit claims + 2 prorated packages) and the fixed output back to 0.
5. Fixed packages (D-010): case_293 booked $62 + $58, which is not a signed option; enumeration gives both $60 standalones (20 orders, 4/40 = 10%); its twin case_442 adds a 12% per-market cap, so the $42 + $58 bundle wins with $20 left.
6. Zero budget (D-019, D-020): the OpenAI key had no credits, so I added a Gemini free-tier path (request/response conversion to Gemini's native API at the edge, thought signatures carried across turns, per-role models so each has its own quota, a quota stop that hands remaining cases to the solver).

## 9. How I directed the AI
- Wrote the build prompt (scoring weights, rules, verified dataset facts, architecture) and approved the agent's plan, which put the deterministic baseline and a valid 500-row CSV first.
- Told it to build everything that does not need the API key while I obtained one.
- Required evidence for every claim: the agent re-verified my prompt's dataset facts (it found 270 metric rows, not the 266 I had written) and corrected its own README number (18 → 14) after measuring.
- Added a hard spend cap and cheaper models when the budget became zero, then chose the no-model submission over paying.

## 10. `--explain` demos
- Conditional sign-off: `python3 code/main.py --explain case_71`
- A/B credit audit: `python3 code/main.py --explain case_77`; fixed packages: `python3 code/main.py --explain case_293`
- Pending/blocks: `python3 code/main.py --explain case_54` (indivisible blocks) and a pending-secondary case such as `case_01` (samples).
