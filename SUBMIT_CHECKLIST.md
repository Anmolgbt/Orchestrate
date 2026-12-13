# Submission checklist (after the API key arrives)

## Final submission (no model; what was submitted)

1. Upload `code.zip` and `output.csv` (built and verified: `package.py code` reproduces output.csv byte for byte from the unzipped archive).
2. claude.ai → Settings → Privacy → Export data; download the zip from the email.
3. From the repository root: `python3 code/scripts/package.py transcript ~/Downloads/<export>.zip` (stages only this challenge's chats
   into agent-trace/claude-ai/, replaces keys with [REDACTED], notes it in log.txt, builds chat_transcript.zip). Upload chat_transcript.zip.

## Gemini free route (did not work here: "free tier is not available for this project")

1. **Get a free key:** aistudio.google.com → *Get API key* → *Create API key* (Google account only, no card). Copy it.
2. **On your computer:** Python 3.10+ and ffmpeg (Mac `brew install ffmpeg`, Windows `winget install ffmpeg`, Linux `sudo apt install ffmpeg`).
   Unzip the project, `cd hackerrank-orchestrate-december26`, then `pip install -r code/requirements.txt`.
3. **Add the key:** create `code/.env` containing one line, `GEMINI_API_KEY=<your key>` (git-ignored, never zipped).
4. **Check:** `python3 code/scripts/preflight.py` — every line must say PASS (it sends one tiny request to each of the four models).
5. **Run** (Mac/Linux): `WORKERS=2 python3 code/scripts/finish.py --only smoke,full,replay,evaluate,docs,package`
   (Windows PowerShell: `$env:WORKERS=2; python code/scripts/finish.py --only smoke,full,replay,evaluate,docs,package`).
   The agent runs the 500 scored cases, most important first (60 where a creative check decides money, then 198 with constraints or
   analysis asks, then 242 plain). If the free daily quota runs out, the remaining cases use the solver and the run still finishes.
   The free daily quota resets at 13:30 IST (midnight Pacific): run the same command again then and it continues where it stopped
   (finished calls come from the cache, free).
6. **If quota and time remain:** `python3 code/scripts/finish.py --only samples,hand,judge,docs,package` adds the agent's own scoreboard rows.
7. Then steps 5–8 below (transcripts, transcript zip, upload). Do not edit `output.csv` by hand.

The paid steps below are the same pipeline with an OpenAI or Anthropic key (change the model ids in `code/models.json`).

Everything below runs from the repository root of this checkout (branch `solution`).

**Running from the project zip on your own machine:** unzip it, `cd hackerrank-orchestrate-december26`, then `pip install -r code/requirements.txt` and make sure `ffmpeg`/`ffprobe` are on PATH (`python3 code/scripts/preflight.py --offline` checks all of this). Keep appending to `log.txt` in this folder for any new coding session.

1. **Set the key** (never in a committed file): `export OPENAI_API_KEY=...` or put `OPENAI_API_KEY=...` in `code/.env` (models in `code/models.json`; for Anthropic models set `ANTHROPIC_API_KEY` and the model ids instead) (git-ignored, excluded from code.zip).
2. **Run the pipeline:** `python3 code/scripts/finish.py` (it never spends more than `budget_usd` in `code/models.json`, default $20; set it to about two thirds of your credit, e.g. `LLM_BUDGET_USD=20` for $30 of credits, and also set a budget limit on the OpenAI project page)
   - Stops early if preflight or the 3-case smoke run fails; fix, then resume with `--from <stage>`.
   - Optional: `pip install faster-whisper` **before** the `index` stage to add audio transcripts (weights download from Hugging Face). The index is cached per asset, so an index built without it stays without transcripts; delete `code/cache/media/index/` and rerun `--only index` to rebuild.
   - Budget: the in-loop repair turn and the creative index add calls; plan for about 20–30% above the earlier $40–80 estimate.
   - Fail-closed sign-offs: 60 scored cases have a fundable pair that needs a passing creative verdict before it gets money (none of the 37 samples do, so the samples run cannot show this). After `smoke` and `hand`, check the printed `verdict_unclear` and `pairs_blocked_unverified` counts; if unclear verdicts block money, look at those traces before the full run.
   - Suggested: `WORKERS=6 python3 code/scripts/finish.py`. Optional: `WORKERS=12` for a faster full run; `ABLATE_LARGE=1` adds the escalation-model ablation (about 2x Sonnet cost on 63 cases).
   - A new key may have low rate limits: if you see many 429 retries, stop and resume with `WORKERS=3 python3 code/scripts/finish.py --from full` (finished cases come from the cache).
   - If a model name is not available to your key, set `AGENT_MODEL` / `VISION_MODEL` / `JUDGE_MODEL` in `code/.env`; preflight tells you which one failed.
3. **Review** `code/evaluation/results.json`, the README results block, `code/evaluation/evaluation.md` (one verdict per case) and `code/evaluation/usage_report.md`.
   - Read every case where the agent's money differs from the solver's (`consensus` and `rules_intent_diff` in `code/traces/`), and record what you changed in DECISIONS.md.
   - If the agent scores below `Solver + pattern reader` on the hand labels, investigate the failing cases first (`python3 code/main.py --explain case_X`). If you cannot fix them, submit the solver output instead (`python3 code/main.py --mode solver`).
4. **Commit** the README/DECISIONS updates on `solution`.
5. **Export the coding-agent transcripts:** the build ran in a hosted Claude Code session (no local JSONL) and the review ran in a claude.ai chat. Export both from claude.ai into `agent-trace/claude-code/` and `agent-trace/claude-ai-chat/`, redact any API key you pasted, then add a short note to `log.txt` naming the export formats.
6. **Build the transcript zip:** `python3 code/scripts/package.py transcript` (secret scan, then `agent-trace.zip` and `chat_transcript.zip` with `log.txt` and `agent-trace.zip` at the root).
7. **Build and verify the code zip and the CSV:** `python3 code/scripts/package.py output && python3 code/scripts/package.py code`. The code step unzips the archive to a temp folder and reproduces `output.csv` from it with zero API calls.
8. **Upload** `code.zip`, `output.csv` and `chat_transcript.zip` on the challenge page (or via Orchestrate MCP). Check the file list and warnings before the final submit. The challenge closes Dec 13, 6:00 PM IST; the AI interview window closes 7:00 PM IST.

**Fallback (no key):** the current `output.csv`, `code/traces/`, `code/evaluation/evaluation.md` and `code/evaluation/usage_report.md` come from `python3 code/main.py --mode solver` and already form a valid submission; then do steps 5–8.
