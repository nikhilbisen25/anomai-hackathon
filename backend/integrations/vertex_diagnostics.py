"""Model-generated root-cause narratives via Vertex AI Gemini, on Google ADK.

This is the module that makes the "AI-guided strategy" claim true. Before it,
every root-cause string in the product came from an if/elif threshold ladder;
the one function that called a model (`gemini.analyze_anomalies_with_gemini`)
was dead code and its `vertexai` dependency was not installed.

Enabled by VERTEX_DIAGNOSTICS_ENABLED, default false.

Design notes worth reading before changing this:

* **The model writes prose, not decisions.** `primary_action`, `category`,
  `severity` and `financial_risk_usd` stay deterministic, because they feed
  Agent_04's remediation and Agent_05's audit trail. If a model picked the
  action, the audit chain would become unauditable and a hallucinated action
  code could be dispatched. The model's output schema simply has no field for
  an action, so this is a guardrail by construction, not by prompt.

* **Every failure degrades to the deterministic text.** Timeout, bad JSON,
  empty string, wrong type, missing credentials, quota exhaustion — all of them
  return None and the caller keeps the ladder's wording. The feature can never
  take the product down.

* **Results are cached.** The dashboard polls every 3 seconds; a model call per
  poll would exhaust quota and burn budget for identical inputs. Cached on a
  signature of the anomaly's identity and metrics.

* **Transport is google-genai via ADK, not the legacy `vertexai` SDK.**
  google-genai ships with google-adk, so Vertex needs no additional dependency.
  Selected with GOOGLE_GENAI_USE_VERTEXAI=TRUE plus GOOGLE_CLOUD_PROJECT and
  GOOGLE_CLOUD_LOCATION.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import threading
import time
import uuid
from typing import Any, Callable, Dict, Optional

log = logging.getLogger("anomai.vertex_diagnostics")

_TRUTHY = {"1", "true", "yes", "on"}

# --- Configuration ---------------------------------------------------------

# Verified live on 2026-08-28 against the public Gemini API. gemini-2.5-flash
# now returns 404 ("no longer available to new users") and the API itself points
# to gemini-3.6-flash. gemini-3.6-pro is not served on v1beta for this key.
DEFAULT_MODEL = "gemini-3.6-flash"

# Deliberately independent of the Cloud Run region (Terraform defaults that to
# asia-south1). Vertex model coverage is regional and does not match Cloud Run's
# footprint, so pinning them together would couple a model outage to the app.
DEFAULT_LOCATION = "us-central1"

# Measured: a single gemini-3.6-flash call through the ADK agent/runner stack
# takes ~8s. An 8s budget therefore timed out on the very first request, so this
# carries real headroom. Enrichment runs in the background, so a long timeout
# costs latency nowhere.
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_CACHE_TTL_SECONDS = 300
CACHE_MAX_ENTRIES = 512

# Only the worst N anomalies in a response get a model narrative. See max_items().
DEFAULT_MAX_ITEMS = 6
DEFAULT_CONCURRENCY = 6

MAX_ROOT_CAUSE_CHARS = 420
MAX_NARRATIVE_CHARS = 260

APP_NAME = "anomai-diagnostics-llm"
USER_ID = "anomai-pipeline"

SYSTEM_INSTRUCTION = """\
You are a senior performance-marketing incident analyst. You are given telemetry \
for one campaign that an isolation-forest detector has already flagged, together \
with the failure mode our rules engine classified it as.

Write the incident explanation. Reply with a single JSON object and nothing else:

{"root_cause": "...", "narrative": "..."}

- root_cause: what went wrong and why, in at most two sentences. Cite the actual \
numbers you were given.
- narrative: the operator's next move, in one sentence.

Rules:
- Use only the metrics provided. Never invent a number, a date, a vendor, or a \
system you were not told about.
- Do not recommend an action other than the candidate action supplied. You are \
explaining a decision that has already been made, not making it.
- No markdown, no code fences, no preamble.
"""


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default).strip() or default


def is_enabled() -> bool:
    """Read per call so the flag can be flipped in a running process."""
    return os.environ.get("VERTEX_DIAGNOSTICS_ENABLED", "false").strip().lower() in _TRUTHY


def model_id() -> str:
    return _env("VERTEX_DIAGNOSTICS_MODEL", DEFAULT_MODEL)


def auth_mode() -> str:
    """Which credential path google-genai will use.

    "vertex"  - service-account auth against Vertex AI (the deployed path)
    "api_key" - a Gemini API key (the local path)
    "none"    - nothing configured; enrich() will fail and fall back
    """
    if os.environ.get("GOOGLE_GENAI_USE_VERTEXAI", "").strip().upper() in {"TRUE", "1"}:
        return "vertex"
    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        return "api_key"
    return "none"


def status() -> Dict[str, Any]:
    """Everything needed to answer 'is the AI actually on?' without guessing."""
    with _cache_lock:
        cached = len(_cache)
    return {
        "enabled": is_enabled(),
        "auth_mode": auth_mode(),
        "model": model_id(),
        "timeout_seconds": _timeout(),
        "cache_ttl_seconds": _cache_ttl(),
        "cached_narratives": cached,
        "last_error": LAST_ERROR,
        "last_success": LAST_SUCCESS,
        "ready": is_enabled() and auth_mode() != "none",
    }


def _timeout() -> float:
    try:
        return float(_env("VERTEX_DIAGNOSTICS_TIMEOUT", str(DEFAULT_TIMEOUT_SECONDS)))
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def _cache_ttl() -> int:
    try:
        return int(_env("VERTEX_DIAGNOSTICS_CACHE_TTL", str(DEFAULT_CACHE_TTL_SECONDS)))
    except ValueError:
        return DEFAULT_CACHE_TTL_SECONDS


def max_items() -> int:
    """How many anomalies in one response get a model narrative.

    The detector flags ~150 anomalies per dataset at the default contamination.
    Explaining all of them is neither affordable nor useful -- an operator acts
    on the worst few. The rest keep their deterministic wording, which is
    accurate, just not prose.
    """
    try:
        return max(0, int(_env("VERTEX_DIAGNOSTICS_MAX_ITEMS", str(DEFAULT_MAX_ITEMS))))
    except ValueError:
        return DEFAULT_MAX_ITEMS


def _concurrency() -> int:
    try:
        return max(1, int(_env("VERTEX_DIAGNOSTICS_CONCURRENCY", str(DEFAULT_CONCURRENCY))))
    except ValueError:
        return DEFAULT_CONCURRENCY


# --- Test seam -------------------------------------------------------------
# None in production. When set, the ADK before-model callback returns this
# instead of calling Vertex, which lets the full agent/runner/event path be
# exercised offline with no credentials. See tests/test_vertex_diagnostics.py.
_model_stub: Optional[Callable[[Any], Any]] = None

# Last prompt sent, for debugging and for showing the real request during a demo.
LAST_PROMPT: Optional[str] = None

# Surfaced by status() and GET /api/ai_status so a failure is visible in the UI
# rather than silently degrading to deterministic text.
LAST_ERROR: Optional[str] = None
LAST_SUCCESS: Optional[str] = None


def set_model_stub(stub: Optional[Callable[[Any], Any]]) -> None:
    """Install (or clear) a canned model response. Tests only."""
    global _model_stub
    _model_stub = stub


# --- Cache -----------------------------------------------------------------

_cache: Dict[str, tuple] = {}
_cache_lock = threading.Lock()


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()


def reset_state(timeout: float = 15.0) -> None:
    """Wait for background work, then clear all module state.

    Enrichment runs on daemon threads, so without the drain a thread from one
    test can still be in flight when the next installs a different stub -- which
    showed up as a test that passed alone and failed in the suite.
    """
    drain(timeout)
    with _inflight_lock:
        _inflight.clear()
    reset_cache()
    reset_runner()
    set_model_stub(None)

    global LAST_ERROR, LAST_SUCCESS, LAST_PROMPT
    LAST_ERROR = None
    LAST_SUCCESS = None
    LAST_PROMPT = None


def _signature(context: Dict[str, Any]) -> str:
    """Stable key: same anomaly with the same numbers reuses the same narrative."""
    parts = [
        str(context.get("id", "")),
        str(context.get("category", "")),
        str(context.get("severity", "")),
        str(context.get("primary_action", "")),
    ]
    for field in ("spend", "clicks", "conversions", "cpa"):
        value = context.get(field)
        try:
            parts.append(f"{float(value):.4f}")
        except (TypeError, ValueError):
            parts.append(repr(value))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _cache_get(key: str) -> Optional[Dict[str, str]]:
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at < time.time():
            _cache.pop(key, None)
            return None
        return value


def _cache_put(key: str, value: Dict[str, str]) -> None:
    with _cache_lock:
        if len(_cache) >= CACHE_MAX_ENTRIES:
            # Cheap bound: drop the soonest-to-expire entry.
            oldest = min(_cache, key=lambda k: _cache[k][0])
            _cache.pop(oldest, None)
        _cache[key] = (time.time() + _cache_ttl(), value)
        log.debug("cached narrative %s", key[:12])


# --- Prompt ----------------------------------------------------------------


def build_prompt(context: Dict[str, Any]) -> str:
    """Render the telemetry the model is allowed to reason over."""

    def fmt(value, money=False):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "unknown"
        return f"${number:,.2f}" if money else f"{number:,.10g}"

    return (
        f"Campaign: {context.get('id', 'unknown')}\n"
        f"Channel: {context.get('source_channel', 'paid')}\n"
        f"Objective: {context.get('use_case', 'unknown')}\n"
        f"Observed at: {context.get('timestamp', 'unknown')}\n"
        f"\n"
        f"Spend: {fmt(context.get('spend'), money=True)}\n"
        f"Clicks: {fmt(context.get('clicks'))}\n"
        f"Conversions: {fmt(context.get('conversions'))}\n"
        f"Cost per acquisition: {fmt(context.get('cpa'), money=True)}\n"
        f"\n"
        f"Classified failure mode: {context.get('category', 'STATISTICAL_OUTLIER')}\n"
        f"Severity: {context.get('severity', 'unknown')}\n"
        f"Candidate action already selected: {context.get('primary_action', 'none')}\n"
    )


# --- ADK agent -------------------------------------------------------------

_agent = None
_runner = None
_session_service = None
_build_lock = threading.Lock()


def _before_model(callback_context, llm_request):
    """Record the outgoing prompt; short-circuit when a stub is installed.

    Returning an LlmResponse from this callback makes ADK skip the model call
    entirely, which is what makes the wiring testable without credentials.
    """
    global LAST_PROMPT
    try:
        contents = getattr(llm_request, "contents", None) or []
        chunks = []
        for content in contents:
            for part in (getattr(content, "parts", None) or []):
                if getattr(part, "text", None):
                    chunks.append(part.text)
        LAST_PROMPT = "\n".join(chunks) if chunks else None
    except Exception:  # observability must never break the request
        LAST_PROMPT = None

    if _model_stub is not None:
        return _model_stub(llm_request)
    return None


def _get_runner():
    """Build the agent and runner once per process."""
    global _agent, _runner, _session_service
    if _runner is None:
        with _build_lock:
            if _runner is None:
                from google.adk.agents import LlmAgent
                from google.adk.runners import Runner
                from google.adk.sessions import InMemorySessionService

                _agent = LlmAgent(
                    name="root_cause_narrator",
                    model=model_id(),
                    description=(
                        "Explains why a flagged marketing campaign anomaly happened, "
                        "given metrics and an already-classified failure mode."
                    ),
                    instruction=SYSTEM_INSTRUCTION,
                    before_model_callback=_before_model,
                )
                _session_service = InMemorySessionService()
                _runner = Runner(
                    app_name=APP_NAME,
                    agent=_agent,
                    session_service=_session_service,
                )
    return _runner, _session_service


def reset_runner() -> None:
    """Drop the cached agent so a changed model ID takes effect. Tests and reconfig."""
    global _agent, _runner, _session_service
    with _build_lock:
        _agent = None
        _runner = None
        _session_service = None


# --- Invocation ------------------------------------------------------------


async def _invoke(prompt: str) -> str:
    from google.genai import types

    runner, session_service = _get_runner()
    session_id = f"diag-{uuid.uuid4().hex}"

    await session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )

    message = types.Content(role="user", parts=[types.Part(text=prompt)])

    chunks = []
    try:
        async for event in runner.run_async(
            user_id=USER_ID, session_id=session_id, new_message=message
        ):
            content = getattr(event, "content", None)
            for part in (getattr(content, "parts", None) or []):
                text = getattr(part, "text", None)
                if text:
                    chunks.append(text)
    finally:
        # The session service is process-lived; sessions would otherwise pile up.
        try:
            await session_service.delete_session(
                app_name=APP_NAME, user_id=USER_ID, session_id=session_id
            )
        except Exception:
            log.debug("could not delete session %s", session_id, exc_info=True)

    return "".join(chunks)


def _run_blocking(coro_factory, timeout: float):
    """Run an async factory from sync code, with a timeout.

    The pipeline is called from `async def` FastAPI handlers, so a loop is
    usually already running on this thread and asyncio.run would raise.
    """

    async def _with_timeout():
        return await asyncio.wait_for(coro_factory(), timeout=timeout)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_with_timeout())

    box: Dict[str, Any] = {}

    def _worker():
        try:
            box["value"] = asyncio.run(_with_timeout())
        except BaseException as exc:
            box["error"] = exc

    thread = threading.Thread(target=_worker, name="vertex-diagnostics", daemon=True)
    thread.start()
    # Grace above the inner timeout so the thread reports its own failure.
    thread.join(timeout + 5)

    if thread.is_alive():
        raise TimeoutError("Vertex diagnostics worker did not finish in time")
    if "error" in box:
        raise box["error"]
    return box.get("value", "")


# --- Guardrails ------------------------------------------------------------

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)
_WS = re.compile(r"\s+")


def _clean(value: Any, cap: int) -> Optional[str]:
    if not isinstance(value, str):
        return None
    text = _WS.sub(" ", value).strip()
    if not text:
        return None
    if len(text) > cap:
        # Truncate on a word boundary. Visible (ellipsis), never silent.
        text = text[:cap].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return text


def parse_model_output(raw: str) -> Optional[Dict[str, str]]:
    """Validate the model's reply. Returns None if it cannot be trusted.

    Rejects anything that is not a JSON object carrying a usable `root_cause`.
    `narrative` is optional. Nothing else from the model is ever propagated --
    an unexpected key such as `primary_action` is dropped, not merged.
    """
    if not raw or not isinstance(raw, str):
        return None

    text = raw.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1)

    try:
        payload = json.loads(text)
    except (ValueError, TypeError):
        return None

    if not isinstance(payload, dict):
        return None

    root_cause = _clean(payload.get("root_cause"), MAX_ROOT_CAUSE_CHARS)
    if root_cause is None:
        return None

    result = {"root_cause": root_cause}
    narrative = _clean(payload.get("narrative"), MAX_NARRATIVE_CHARS)
    if narrative is not None:
        result["narrative"] = narrative
    return result


# --- Public entry point ----------------------------------------------------


async def _enrich_one(context: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """One anomaly, cache-aware. Never raises; None means 'keep the rules text'."""
    global LAST_ERROR, LAST_SUCCESS

    key = _signature(context)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    try:
        prompt = build_prompt(context)
        raw = await asyncio.wait_for(_invoke(prompt), timeout=_timeout())
    except Exception as exc:
        # Missing credentials, quota, timeout, transport, ADK import -- all here.
        LAST_ERROR = f"{type(exc).__name__}: {exc}"[:400]
        log.warning(
            "Gemini diagnostics unavailable for %s (%s); using deterministic text",
            context.get("id", "unknown"), LAST_ERROR,
        )
        return None

    parsed = parse_model_output(raw)
    if parsed is None:
        LAST_ERROR = f"unusable model output ({len(raw or '')} chars): {(raw or '')[:200]}"
        log.warning(
            "Gemini diagnostics returned unusable output for %s; using deterministic text",
            context.get("id", "unknown"),
        )
        return None

    LAST_ERROR = None
    LAST_SUCCESS = time.strftime("%Y-%m-%d %H:%M:%S")
    _cache_put(key, parsed)
    return parsed


def enrich(context: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Generate a root-cause narrative for one classified anomaly.

    Returns {"root_cause": str, "narrative": str?} or None. None means the
    caller keeps whatever deterministic text it already had -- every failure
    path returns None rather than raising.
    """
    if not is_enabled():
        return None
    try:
        return _run_blocking(lambda: _enrich_one(context), _timeout() + 5)
    except Exception as exc:
        LAST_ERROR_LOCAL = f"{type(exc).__name__}: {exc}"
        log.warning("Gemini diagnostics bridge failed (%s)", LAST_ERROR_LOCAL)
        return None


async def _enrich_many(contexts, concurrency: int):
    semaphore = asyncio.Semaphore(concurrency)

    async def guarded(context):
        async with semaphore:
            return await _enrich_one(context)

    return await asyncio.gather(*(guarded(c) for c in contexts))


_inflight: set = set()
_inflight_lock = threading.Lock()


def drain(timeout: float = 30.0) -> bool:
    """Block until background enrichment finishes. Returns False on timeout.

    Used by tests to make the two-phase behaviour deterministic, and available
    as a warm-up hook before a demo so the first poll already has narratives.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        with _inflight_lock:
            if not _inflight:
                return True
        time.sleep(0.05)
    return False


def cached_only(contexts) -> list:
    """Return whatever is already cached. Never calls the model."""
    out = []
    for c in contexts:
        k = _signature(c)
        v = _cache_get(k)
        if v is None:
            log.debug("cache miss for %r", c.get("id"))
        out.append(v)
    return out


def warm_in_background(contexts) -> int:
    """Populate the cache for contexts that lack a narrative, off the request path.

    GET /api/data is polled every 3 seconds. Blocking it on an ~8s model call
    makes the dashboard unusable, so the request serves whatever is cached and
    this fills the gap; the narrative appears on a subsequent poll.

    Returns how many were scheduled. Keys already in flight are skipped, so a
    3-second poll cannot stampede the API with duplicate work.
    """
    if not is_enabled():
        return 0

    pending = []
    with _inflight_lock:
        for context in contexts:
            key = _signature(context)
            if key in _inflight or _cache_get(key) is not None:
                continue
            _inflight.add(key)
            pending.append((key, context))

    if not pending:
        return 0

    def _worker():
        try:
            enrich_many([c for _, c in pending])
        except Exception as exc:
            log.warning("background enrichment failed (%s: %s)", type(exc).__name__, exc)
        finally:
            with _inflight_lock:
                for key, _ in pending:
                    _inflight.discard(key)

    threading.Thread(target=_worker, name="gemini-warm", daemon=True).start()
    return len(pending)


def enrich_many(contexts) -> list:
    """Enrich a batch concurrently. Returns a list aligned with `contexts`.

    Sequential enrichment is not viable in the request path: GET /api/data
    flags ~150 anomalies on the demo dataset, and one call each took the
    endpoint past a 180-second timeout. Callers should cap the batch (see
    max_items) and this runs what remains concurrently.
    """
    contexts = list(contexts)
    if not contexts:
        return []
    if not is_enabled():
        return [None] * len(contexts)

    concurrency = max(1, min(_concurrency(), len(contexts)))
    # Generous ceiling: the per-item timeout already bounds each call.
    overall = _timeout() * (len(contexts) / concurrency + 1) + 10

    try:
        return _run_blocking(lambda: _enrich_many(contexts, concurrency), overall)
    except Exception as exc:
        log.warning("Gemini batch enrichment failed (%s: %s)", type(exc).__name__, exc)
        return [None] * len(contexts)
