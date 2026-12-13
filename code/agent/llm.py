"""LLM client (Gemini generateContent API, OpenAI Responses API or Anthropic Messages API, chosen by model id; Chat
Completions for OpenAI-compatible gateways) with a disk cache, replay mode,
prompt caching and a token/cost ledger. Callers always speak the Anthropic-style message/tool format; the OpenAI path
converts requests and responses at the edge, so the agent loop and tools are provider-neutral.

- Every request is keyed by a SHA-256 of its full JSON body; responses are stored in code/cache/llm/.
- LLM_REPLAY=1 serves only from the cache (zero API calls) and fails loudly on a miss.
- The ledger records one JSON line per call (model, tokens, cache hit/miss) for usage_report.md.
"""
import hashlib
import json
import os
import threading
import time
from pathlib import Path

from .store import CODE_DIR

CACHE_DIR = Path(os.environ.get("LLM_CACHE_DIR", CODE_DIR / "cache" / "llm"))
LEDGER = Path(os.environ.get("LEDGER_PATH", CODE_DIR / "evaluation" / "runs" / "ledger.jsonl"))
_CFG = json.loads((CODE_DIR / "models.json").read_text()) if (CODE_DIR / "models.json").exists() else {}
AGENT_MODEL = os.environ.get("AGENT_MODEL", _CFG.get("agent", "claude-sonnet-5-5"))
ESCALATION_MODEL = os.environ.get("ESCALATION_MODEL", _CFG.get("escalation", "claude-opus-5-5"))
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", _CFG.get("judge", "claude-haiku-5-5"))
VISION_MODEL = os.environ.get("VISION_MODEL", _CFG.get("vision", AGENT_MODEL))
REASONING_EFFORT = os.environ.get("OPENAI_REASONING_EFFORT", "low")
# Hard cap on LIVE spend, summed across every run (cache hits are free). Past it, no new call is made: the caller's
# fallback (the deterministic solver) takes over. 0 = no cap.
BUDGET_USD = float(os.environ.get("LLM_BUDGET_USD", _CFG.get("budget_usd", 0)) or 0)
SPEND_FILE = Path(os.environ.get("LLM_SPEND_FILE", CODE_DIR / "cache" / "spend.json"))
BUDGET_MARGIN = 0.5  # room for calls already in flight on parallel workers

# USD per million tokens: base input, 5-minute cache write, cache read, output.
# Source: platform.claude.com/docs/en/about-claude/pricing, fetched 2026-12-12 (page shows no last-updated date).
PRICES = {
    "claude-sonnet-5-5": (2.00, 2.50, 0.10, 10.00),
    "claude-opus-5-5": (4.00, 5.00, 0.20, 20.00),
    "claude-haiku-5-5": (0.10, 0.125, 0.01, 0.50),
    "claude-fable-5-2": (8.00, 10.00, 0.20, 40.00),
    # OpenAI standard tier (no cache-write surcharge): developers.openai.com/api/docs/pricing, fetched 2026-12-13.
    "gpt-6.3-astra": (8.00, 8.00, 0.40, 40.00),
    "gpt-6.2-sol": (2.00, 2.00, 0.10, 10.00),
    "gpt-6.1-terra": (1.00, 1.00, 0.05, 5.00),
    "gpt-6-luna": (0.10, 0.10, 0.01, 0.50),
}
PRICES.update({m: tuple(v) for m, v in _CFG.get("prices", {}).items()})  # e.g. free-tier Gemini models at $0

_lock = threading.Lock()
_client = None
_oa = {}
_exhausted = threading.Event()  # set once the provider says the quota is used up; later calls fail fast to the solver
KEY_VAR = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
BASE_URL = {"openai": os.environ.get("LLM_OPENAI_BASE_URL", "https://api.openai.com/v1"),
            "gemini": os.environ.get("LLM_GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")}


def provider(model):
    if model.startswith("gemini"):
        return "gemini"
    return "openai" if model.startswith(("gpt-", "o1", "o3", "o4", "chatgpt")) else "anthropic"


def has_key():
    return any(os.environ.get(v) for v in KEY_VAR.values())


class ReplayMiss(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def spent_usd():
    return json.loads(SPEND_FILE.read_text())["live_usd"] if SPEND_FILE.exists() else 0.0


def _add_spend(usd):
    with _lock:
        total = spent_usd() + (usd or 0)
        SPEND_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = SPEND_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"live_usd": round(total, 6), "budget_usd": BUDGET_USD}))
        tmp.replace(SPEND_FILE)


def cost_usd(model, u):
    p = PRICES.get(model)
    if not p:
        return None
    return (u.get("input_tokens", 0) * p[0] + u.get("cache_creation_input_tokens", 0) * p[1]
            + u.get("cache_read_input_tokens", 0) * p[2] + u.get("output_tokens", 0) * p[3]) / 1e6


def _client_once():
    global _client
    if _client is None:
        import anthropic  # imported lazily: solver mode and replay need no SDK credentials
        # Explicit base URL: an inherited ANTHROPIC_BASE_URL (e.g. set by a coding harness) must not reroute the agent.
        _client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"), max_retries=8, timeout=300,
                                      base_url=os.environ.get("LLM_BASE_URL", "https://api.anthropic.com"))
    return _client


def _ledger(entry):
    with _lock:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with open(LEDGER, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


def call(purpose, case_id=None, **body):
    """One Messages API call. `body` is passed through (model, system, messages, tools, max_tokens...).
    Returns the response as a plain dict: {"content": [...], "stop_reason": ..., "usage": {...}}."""
    body.setdefault("temperature", 0)
    key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return call_keyed(purpose, case_id, key, body["model"], lambda: body)


def call_keyed(purpose, case_id, key, model, make_body):
    """Cached call under an explicit key. `make_body` runs only on a cache miss, so callers whose request bytes are
    not portable (rendered image grids) can key on their semantic inputs and replay without re-rendering."""
    path = CACHE_DIR / key[:2] / f"{key}.json"
    hit = path.exists()
    if hit:
        resp = json.loads(path.read_text(encoding="utf-8"))
    elif os.environ.get("LLM_REPLAY") == "1":
        raise ReplayMiss(f"replay cache miss for {purpose} {case_id} ({key[:12]})")
    else:
        if _exhausted.is_set():
            raise BudgetExceeded(f"provider quota exhausted earlier in this run ({purpose} {case_id})")
        if BUDGET_USD and model not in PRICES:  # an unpriced model would make the cap blind
            raise BudgetExceeded(f"no price for {model}: add it to code/models.json \"prices\" (0 for a free tier)")
        if BUDGET_USD and spent_usd() >= BUDGET_USD - BUDGET_MARGIN:
            raise BudgetExceeded(f"live spend ${spent_usd():.2f} reached the ${BUDGET_USD:g} cap ({purpose} {case_id})")
        body = make_body()
        body.setdefault("temperature", 0)
        t0 = time.time()
        resp = _create(body)
        resp["latency_s"] = round(time.time() - t0, 2)
        _add_spend(cost_usd(model, resp.get("usage", {})))
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(resp, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    u = resp.get("usage", {})
    _ledger({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "purpose": purpose, "case_id": case_id, "model": model,
             "cache_hit": hit, "input_tokens": u.get("input_tokens", 0), "output_tokens": u.get("output_tokens", 0),
             "cache_creation_input_tokens": u.get("cache_creation_input_tokens", 0),
             "cache_read_input_tokens": u.get("cache_read_input_tokens", 0), "cost_usd": cost_usd(model, u)})
    return resp


def _create(body):
    """One live call -> {"content": [anthropic-style blocks], "stop_reason", "model", "usage"}."""
    if provider(body["model"]) == "gemini":
        return _create_gemini(body)
    if provider(body["model"]) == "openai":
        return _create_openai(body)
    import anthropic
    try:
        r = _client_once().messages.create(**body)
    except anthropic.BadRequestError as e:
        if "temperature" not in str(e).lower():
            raise
        r = _client_once().messages.create(**{k: v for k, v in body.items() if k != "temperature"})
    return {"content": [_echo(b.model_dump(exclude_none=True)) for b in r.content], "stop_reason": r.stop_reason,
            "model": r.model, "usage": r.usage.model_dump(exclude_none=True)}


def _openai_once(prov="openai"):
    if prov not in _oa:
        import openai
        # Explicit base URL so an inherited OPENAI_BASE_URL cannot reroute the agent.
        _oa[prov] = openai.OpenAI(api_key=os.environ.get(KEY_VAR[prov]), max_retries=8, timeout=300, base_url=BASE_URL[prov])
    return _oa[prov]


def to_responses(body):
    """Anthropic-style request -> OpenAI Responses API request."""
    items = []
    for m in body["messages"]:
        content = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        if m["role"] == "assistant":
            text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
            if text:
                items.append({"role": "assistant", "content": [{"type": "output_text", "text": text}]})
            items += [{"type": "function_call", "call_id": b["id"], "name": b["name"], "arguments": json.dumps(b["input"])}
                      for b in content if b.get("type") == "tool_use"]
            continue
        items += [{"type": "function_call_output", "call_id": b["tool_use_id"],
                   "output": b["content"] if isinstance(b["content"], str) else json.dumps(b["content"])}
                  for b in content if b.get("type") == "tool_result"]
        parts = []
        for b in content:
            if b.get("type") == "text":
                parts.append({"type": "input_text", "text": b["text"]})
            elif b.get("type") == "image":
                src = b["source"]
                parts.append({"type": "input_image", "image_url": f"data:{src['media_type']};base64,{src['data']}"})
        if parts:
            items.append({"role": "user", "content": parts})
    req = {"model": body["model"], "input": items, "max_output_tokens": int(body.get("max_tokens", 4000)) + 8000,
           "reasoning": {"effort": REASONING_EFFORT}, "store": False}
    system = body.get("system")
    if system:
        req["instructions"] = system if isinstance(system, str) else "\n\n".join(b["text"] for b in system)
    if body.get("tools"):
        req["tools"] = [{"type": "function", "name": t["name"], "description": t["description"],
                         "parameters": t["input_schema"], "strict": False} for t in body["tools"]]
    tc = body.get("tool_choice")
    if tc and tc.get("type") == "tool":
        req["tool_choice"] = {"type": "function", "name": tc["name"]}
    return req


def from_responses(r):
    """OpenAI Responses API result (dict) -> the Anthropic-style response shape the agent loop reads."""
    content = []
    for it in r.get("output") or []:
        if it.get("type") == "message":
            text = "".join(c.get("text", "") for c in it.get("content") or [] if c.get("type") == "output_text")
            if text:
                content.append({"type": "text", "text": text})
        elif it.get("type") == "function_call":
            try:
                args = json.loads(it.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_unparsed_arguments": it.get("arguments")}
            content.append({"type": "tool_use", "id": it["call_id"], "name": it["name"], "input": args})
    u = r.get("usage") or {}
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
    usage = {"input_tokens": (u.get("input_tokens") or 0) - cached, "cache_read_input_tokens": cached,
             "cache_creation_input_tokens": 0, "output_tokens": u.get("output_tokens") or 0,
             "reasoning_tokens": (u.get("output_tokens_details") or {}).get("reasoning_tokens") or 0}
    stop = "tool_use" if any(b["type"] == "tool_use" for b in content) else ("max_tokens" if r.get("status") == "incomplete" else "end_turn")
    return {"content": content, "stop_reason": stop, "model": r.get("model"), "usage": usage}


def to_chat(body):
    """Anthropic-style request -> OpenAI-compatible Chat Completions request (Gemini, gateways)."""
    msgs = []
    system = body.get("system")
    if system:
        msgs.append({"role": "system", "content": system if isinstance(system, str) else "\n\n".join(b["text"] for b in system)})
    for m in body["messages"]:
        content = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        if m["role"] == "assistant":
            calls = [{"id": b["id"], "type": "function", "function": {"name": b["name"], "arguments": json.dumps(b["input"])}}
                     for b in content if b.get("type") == "tool_use"]
            text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
            msgs.append({"role": "assistant", "content": text or None, **({"tool_calls": calls} if calls else {})})
            continue
        msgs += [{"role": "tool", "tool_call_id": b["tool_use_id"],
                  "content": b["content"] if isinstance(b["content"], str) else json.dumps(b["content"])}
                 for b in content if b.get("type") == "tool_result"]
        parts = []
        for b in content:
            if b.get("type") == "text":
                parts.append({"type": "text", "text": b["text"]})
            elif b.get("type") == "image":
                src = b["source"]
                parts.append({"type": "image_url", "image_url": {"url": f"data:{src['media_type']};base64,{src['data']}"}})
        if parts:
            msgs.append({"role": "user", "content": parts})
    oa_reasoning = body["model"].startswith(("gpt-", "o1", "o3", "o4"))  # these take max_completion_tokens, no temperature
    req = {"model": body["model"], "messages": msgs,
           ("max_completion_tokens" if oa_reasoning else "max_tokens"): int(body.get("max_tokens", 4000)) + 8000}
    if REASONING_EFFORT:
        req["reasoning_effort"] = REASONING_EFFORT
    if "temperature" in body and not oa_reasoning:
        req["temperature"] = body["temperature"]
    if body.get("tools"):
        req["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                          "parameters": t["input_schema"]}} for t in body["tools"]]
    tc = body.get("tool_choice")
    if tc and tc.get("type") == "tool":
        req["tool_choice"] = {"type": "function", "function": {"name": tc["name"]}}
    return req


def from_chat(r):
    """Chat Completions result (dict) -> the Anthropic-style response shape the agent loop reads."""
    choice = (r.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    content = [{"type": "text", "text": msg["content"]}] if isinstance(msg.get("content"), str) and msg["content"] else []
    for i, call in enumerate(msg.get("tool_calls") or []):
        fn = call.get("function") or {}
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {"_unparsed_arguments": fn.get("arguments")}
        content.append({"type": "tool_use", "id": call.get("id") or f"call_{i}", "name": fn.get("name"), "input": args})
    u = r.get("usage") or {}
    cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    usage = {"input_tokens": (u.get("prompt_tokens") or 0) - cached, "cache_read_input_tokens": cached,
             "cache_creation_input_tokens": 0, "output_tokens": u.get("completion_tokens") or 0,
             "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0}
    stop = "tool_use" if any(b["type"] == "tool_use" for b in content) else (
        "max_tokens" if choice.get("finish_reason") == "length" else "end_turn")
    return {"content": content, "stop_reason": stop, "model": r.get("model"), "usage": usage}


def _create_openai(body):
    import openai
    prov = provider(body["model"])
    chat = os.environ.get("LLM_OPENAI_API") == "chat"
    req = to_chat(body) if chat else to_responses(body)
    client = _openai_once(prov)
    send = client.chat.completions.create if chat else client.responses.create
    for attempt in range(4):
        try:
            r = send(**req)
            break
        except openai.BadRequestError as e:
            bad = [k for k in ("reasoning_effort", "reasoning", "temperature") if k in req and k in str(e).lower()]
            if not bad:
                raise
            req.pop(bad[0])  # a model without that control
        except openai.RateLimitError as e:
            msg = str(e).lower()
            if attempt == 3 or any(s in msg for s in ("insufficient_quota", "perday", "per day")):
                _exhausted.set()  # daily/credit quota (or a limit that never clears): the rest of the run uses the solver
                raise BudgetExceeded(f"{prov} quota exhausted: {str(e)[:200]}") from e
            time.sleep(65)  # per-minute limit: wait out the window, then try again
    else:
        raise RuntimeError(f"{prov}: request rejected after dropping unsupported parameters")
    return from_chat(r.model_dump()) if chat else from_responses(r.model_dump())


def to_gemini(body):
    """Anthropic-style request -> native Gemini generateContent request. Function calls carry their thought signatures
    back (Gemini 3 requires them); tool results are matched to the function name by tool_use id."""
    contents, names = [], {}
    for m in body["messages"]:
        blocks = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        parts = []
        for b in blocks:
            sig = {"thoughtSignature": b["thought_signature"]} if b.get("thought_signature") else {}
            if b.get("type") == "text" and b.get("text"):
                parts.append({"text": b["text"], **sig})
            elif b.get("type") == "tool_use":
                names[b["id"]] = b["name"]
                call = {"name": b["name"], "args": b["input"], **({} if b["id"].startswith("gc_") else {"id": b["id"]})}
                parts.append({"functionCall": call, **sig})
            elif b.get("type") == "tool_result":
                out = b["content"] if isinstance(b["content"], str) else json.dumps(b["content"])
                try:
                    res = json.loads(out)
                except json.JSONDecodeError:
                    res = out
                tid = b["tool_use_id"]
                parts.append({"functionResponse": {"name": names.get(tid, "tool"), "response": res if isinstance(res, dict) else {"result": res},
                                                   **({} if tid.startswith("gc_") else {"id": tid})}})
            elif b.get("type") == "image":
                parts.append({"inlineData": {"mimeType": b["source"]["media_type"], "data": b["source"]["data"]}})
        if parts:
            contents.append({"role": "model" if m["role"] == "assistant" else "user", "parts": parts})
    # No temperature: Gemini 3 is tuned for its default; reproducibility comes from the response cache and --replay.
    cfg = {"maxOutputTokens": int(body.get("max_tokens", 4000)) + 8000}
    if REASONING_EFFORT:
        cfg["thinkingConfig"] = {"thinkingLevel": REASONING_EFFORT}
    req = {"contents": contents, "generationConfig": cfg}
    system = body.get("system")
    if system:
        req["systemInstruction"] = {"parts": [{"text": system if isinstance(system, str) else "\n\n".join(b["text"] for b in system)}]}
    if body.get("tools"):
        req["tools"] = [{"functionDeclarations": [{"name": t["name"], "description": t["description"],
                                                   "parametersJsonSchema": t["input_schema"]} for t in body["tools"]]}]
    tc = body.get("tool_choice")
    if tc and tc.get("type") == "tool":
        req["toolConfig"] = {"functionCallingConfig": {"mode": "ANY", "allowedFunctionNames": [tc["name"]]}}
    return req


def from_gemini(r, model):
    """generateContent result -> the Anthropic-style response shape the agent loop reads (signatures kept on blocks)."""
    cand = (r.get("candidates") or [{}])[0]
    content = []
    for i, part in enumerate((cand.get("content") or {}).get("parts") or []):
        if part.get("thought"):
            continue
        sig = {"thought_signature": part["thoughtSignature"]} if part.get("thoughtSignature") else {}
        if "functionCall" in part:
            fc = part["functionCall"]
            cid = fc.get("id") or "gc_" + hashlib.sha256(json.dumps(fc, sort_keys=True).encode()).hexdigest()[:10] + f"_{i}"
            content.append({"type": "tool_use", "id": cid, "name": fc["name"], "input": fc.get("args") or {}, **sig})
        elif part.get("text"):
            content.append({"type": "text", "text": part["text"], **sig})
    u = r.get("usageMetadata") or {}
    cached, thoughts = u.get("cachedContentTokenCount") or 0, u.get("thoughtsTokenCount") or 0
    usage = {"input_tokens": (u.get("promptTokenCount") or 0) - cached, "cache_read_input_tokens": cached,
             "cache_creation_input_tokens": 0, "output_tokens": (u.get("candidatesTokenCount") or 0) + thoughts,
             "reasoning_tokens": thoughts}
    stop = "tool_use" if any(b["type"] == "tool_use" for b in content) else (
        "max_tokens" if cand.get("finishReason") == "MAX_TOKENS" else "end_turn")
    return {"content": content, "stop_reason": stop, "model": r.get("modelVersion") or model, "usage": usage}


def _create_gemini(body):
    import ssl
    import urllib.error
    import urllib.request
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    req = to_gemini(body)
    url = f"{BASE_URL['gemini']}/models/{body['model']}:generateContent"
    # The key goes in x-goog-api-key: Google's AQ. keys are rejected as a Bearer token.
    headers = {"Content-Type": "application/json", "x-goog-api-key": os.environ.get(KEY_VAR["gemini"], "")}
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, json.dumps(req).encode(), headers), timeout=300, context=ctx) as f:
                return from_gemini(json.loads(f.read()), body["model"])
        except urllib.error.HTTPError as e:
            err = e.read().decode("utf-8", "replace")
            if e.code == 400 and "thinking" in err.lower() and "thinkingConfig" in req["generationConfig"]:
                req["generationConfig"].pop("thinkingConfig")  # a model without thinking levels
                continue
            if e.code == 429:
                if "perday" in err.lower() or attempt >= 4:
                    _exhausted.set()  # daily quota used up: the rest of the run uses the solver; rerun after the reset
                    raise BudgetExceeded(f"gemini quota exhausted: {err[:300]}") from None
                time.sleep(65)  # per-minute limit: wait out the window
                continue
            if e.code in (500, 502, 503, 504) and attempt < 7:
                time.sleep(min(60, 5 * 2 ** attempt))  # overloaded or transient
                continue
            raise RuntimeError(f"Gemini HTTP {e.code}: {err[:500]}") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt == 7:
                raise
            time.sleep(min(60, 5 * 2 ** attempt))
    raise RuntimeError("Gemini: no response after retries")


def _echo(block):
    """Keep only the fields the API accepts when a block is sent back in the next request."""
    keep = {"text": ("type", "text"), "tool_use": ("type", "id", "name", "input"),
            "thinking": ("type", "thinking", "signature"), "redacted_thinking": ("type", "data")}.get(block.get("type"))
    return {k: block[k] for k in keep if k in block} if keep else block


def text_of(resp):
    return "".join(b.get("text", "") for b in resp["content"] if b.get("type") == "text")


def available():
    return bool(os.environ.get(KEY_VAR[provider(AGENT_MODEL)])) or os.environ.get("LLM_REPLAY") == "1"
