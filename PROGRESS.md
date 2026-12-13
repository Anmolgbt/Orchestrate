# PROGRESS (resume point: read this, SUBMIT_CHECKLIST.md and log.txt, then continue)

## Current turn (2026-12-12 ~20:00 IST): "Fix everything from the review" (3 review docs uploaded)
Work list (tick as done):
- [x] P0-5 jsonschema in requirements.txt
- [x] P0-6 intent_rules.diff skips falsy rule values
- [x] P0-4 media cache: lock + atomic writes; finish.py `index` stage builds the creative index for all 88 assets sequentially
- [x] P0-1 A/B auditor: arm_diff (copy, CTA, media, played window, assignment); single = 1 diff; varied from diff; clean pool when
      assignment differs; language check (copy script vs scope language); get_ab_test returns numbers + diff, no credit sentence;
      tests case_77 (2 diffs), case_41 (1 diff)
- [x] P0-2 packages (case_293 -> both $60 standalones; case_442 -> $42+$58 bundle, $20 left): intent packages/package_conflicts/
      package_limits, subset enumeration, validator accepts only a feasible subset, pattern reader, tests
- [x] P0-3 + fail-closed compliance in agent mode (conditional limits + question-level creative_requirements); review feedback
      when funded pairs lack verdicts; smoke adds case_61; `keep` creative rec for "keep visible" questions
- [x] P1 fallback rationale (decision first, <=45 words, deadline/pending), proposed-test drafts use the question's draft idea,
      test-slot parsing (fits_deadline), keep/copy-line recs, blocking-limit refs for unfunded pairs
- [x] Watchlist ("what would change the plan") + benchmark comparability tool
- [x] Evaluator: credit-claim FAIL, package FAIL, creative reference check, twin consistency, ask coverage, judge text corruptions
- [x] Evaluator-in-the-loop repair turn (agent mode), portfolio summary
- [x] Audio transcripts (faster-whisper if available) in the creative index
- [x] Paperwork: hand-label wording, append review log entry, transcript export notes
- [x] Regenerate solver artifacts, docs, zip; verify from a clean unzip

## Status 2026-12-13 ~06:30 IST: final submission is the no-model run (D-022)
No zero-cost model access (OpenAI: no credits; Gemini: free tier unavailable for the project). Remaining: upload code.zip and
output.csv; export the claude.ai chats and run `package.py transcript <export>`; upload chat_transcript.zip by 18:00 IST.

## Paid path (only with API credits) — see SUBMIT_CHECKLIST.md
- `python3 code/scripts/finish.py` (preflight, tests, creative index, 5-case smoke, samples, hand, judge calibration, full run, replay,
  evaluate with judge + ask coverage, ablations, docs/portfolio, package), then read agent-vs-solver money disagreements,
  record D-016+, export both hosted transcripts, package transcript, upload.

## Done before this turn
- Deterministic core, agent loop, vision compliance, evaluator, pipeline (finish.py), packaging; 23 tests; solver fallback valid.
