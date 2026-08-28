"""Agent_03 (Root Cause Diagnostics) on the Google ADK runtime.

Migrated from the hand-written implementation in
`backend.agents.orchestrator.RootCauseDiagnosticsAgent`. Enabled by the
ADK_DIAGNOSTICS_ENABLED feature flag, which defaults to false.

Two notes on what this migration is and is not:

* It is a *runtime* migration, not a reasoning change. The classification rules
  are reimplemented here independently, but they produce byte-identical output
  to the original ladder, which is what lets the golden test assert equivalence
  between the two paths. Swapping the deterministic rules for a real LLM call is
  a separate change -- it would make output nondeterministic and equivalence
  unachievable by construction.

* The rules are exposed as ADK FunctionTools even though the deterministic agent
  calls the plain functions directly. Registering them as tools is what makes
  the eventual LlmAgent version (gap analysis claim 5, the "Gemini diagnostics"
  that today is an if/elif ladder with no model call) a drop-in: point an
  LlmAgent at DIAGNOSTIC_TOOLS and the same action recipes become callable by a
  model.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

APP_NAME = "anomai-diagnostics"
USER_ID = "anomai-pipeline"
SESSION_ID = "diagnostics-session"

STATE_INPUT_KEY = "anomaly_records"
STATE_OUTPUT_KEY = "diagnostics_result"

# Baseline unit acquisition cost used to size recoverable spend in the CPA
# branch, and the assumed cost of a fraudulent click in the bot-farm branch.
TARGET_CPA_USD = 25.0
FRAUDULENT_CLICK_COST_USD = 0.25
PIXEL_LOOP_FLAT_RISK_USD = 500.0
OUTLIER_RISK_FRACTION = 0.1


# ---------------------------------------------------------------------------
# Diagnostic rules, one per failure mode. Each returns a complete action recipe.
# ---------------------------------------------------------------------------


def diagnose_budget_drain(item_id: str, spend: float) -> Dict[str, Any]:
    """Spend is burning with zero conversions: funnel, landing page or gateway is down."""
    return {
        "id": item_id,
        "title": "Critical Ad Budget Drain / Zero Conversions",
        "severity": "🔴 CRITICAL",
        "severity_level": 1,
        "badge_color": "#dc3545",
        "category": "LANDING_PAGE_OR_GATEWAY_OUTAGE",
        "root_cause": "High budget burn with 0 conversions. Broken checkout funnel, HTTP 500 landing page, or payment API failure.",
        "financial_risk_usd": spend,
        "impact": f"Direct Wasted Spend: ${spend:,.2f} | 0 Conversions",
        "primary_action": "Pause Campaign Ad Budget",
        "secondary_actions": ["Inspect Destination URL Health", "Verify Payment Gateway API"],
        "confidence": 0.98,
    }


def diagnose_bot_farm(item_id: str, clicks: float, spend: float) -> Dict[str, Any]:
    """Click volume far outruns spend: automated traffic rather than real demand."""
    return {
        "id": item_id,
        "title": "Suspected Click Fraud / Bot Farm Traffic Spike",
        "severity": "🔴 CRITICAL",
        "severity_level": 1,
        "badge_color": "#dc3545",
        "category": "BOT_FARM_TRAFFIC",
        "root_cause": "Abnormal volume of incoming clicks with minimal spend. High probability of automated bot farm traffic.",
        "financial_risk_usd": clicks * FRAUDULENT_CLICK_COST_USD,
        "impact": f"High Velocity Inflow: {int(clicks):,} Clicks | Spend: ${spend:,.2f}",
        "primary_action": "Deploy Bot Shield & IP Block",
        "secondary_actions": ["Blacklist Publisher Placement", "File Ad Platform Refund Claim"],
        "confidence": 0.95,
    }


def diagnose_pixel_loop(item_id: str, conversions: float) -> Dict[str, Any]:
    """Conversion count exceeds physical plausibility: the tag is firing repeatedly."""
    return {
        "id": item_id,
        "title": "Conversion Tracking Tag Loop / Pixel Duplication",
        "severity": "🟠 HIGH WARNING",
        "severity_level": 2,
        "badge_color": "#fd7e14",
        "category": "GTM_TAG_LOOP",
        "root_cause": "Conversion volume spike exceeding physical limits. Duplicate GTM triggers or pixel firing on page reload.",
        "financial_risk_usd": PIXEL_LOOP_FLAT_RISK_USD,
        "impact": f"Distorted Telemetry: {int(conversions):,} Recorded Conversions",
        "primary_action": "Audit GTM Tag Fire-Once Rule",
        "secondary_actions": ["Debug Meta / GA4 Pixel", "Deduplicate Event Records"],
        "confidence": 0.94,
    }


def diagnose_cpa_escalation(
    item_id: str, spend: float, conversions: float, cpa: float
) -> Dict[str, Any]:
    """Unit acquisition cost has escalated past the target baseline."""
    wasted = max(spend - (conversions * TARGET_CPA_USD), 0.0)
    return {
        "id": item_id,
        "title": "Severe Cost-Per-Acquisition (CPA) Escalation",
        "severity": "🟠 HIGH WARNING",
        "severity_level": 2,
        "badge_color": "#fd7e14",
        "category": "CPA_ESCALATION",
        # NOTE: "target target" is a typo carried over verbatim from the original
        # implementation. Fixing it here would break golden equivalence, so it is
        # preserved deliberately; see the migration report.
        "root_cause": f"Unit acquisition cost spiked to ${cpa:,.2f}, exceeding target target baseline by over 4x.",
        "financial_risk_usd": wasted,
        "impact": f"Escalated Unit Cost: ${cpa:,.2f} per acquisition",
        "primary_action": "Lower Target CPA Bids & CPC Caps",
        "secondary_actions": ["Exclude Low-ROAS Audience Segments", "Reallocate Campaign Budget"],
        "confidence": 0.91,
    }


def diagnose_statistical_outlier(
    item_id: str, spend: float, clicks: float, conversions: float
) -> Dict[str, Any]:
    """No named failure mode matched; the row is simply outside the model boundary."""
    return {
        "id": item_id,
        "title": "Multi-Variate Feature Outlier Pattern",
        "severity": "🟡 WARNING",
        "severity_level": 3,
        "badge_color": "#ffc107",
        "category": "STATISTICAL_OUTLIER",
        "root_cause": "Metric combination falls outside the 95th percentile confidence boundary of the ML isolation model.",
        "financial_risk_usd": spend * OUTLIER_RISK_FRACTION,
        "impact": f"Spend: ${spend:,.2f} | Clicks: {int(clicks):,} | Conversions: {int(conversions):,}",
        "primary_action": "Monitor Campaign Metrics Next 24 Hours",
        "secondary_actions": ["Inspect Audience Targeting Parameters"],
        "confidence": 0.85,
    }


# Registered for the future LlmAgent path; the deterministic agent below calls
# the functions directly.
DIAGNOSTIC_TOOLS = [
    FunctionTool(diagnose_budget_drain),
    FunctionTool(diagnose_bot_farm),
    FunctionTool(diagnose_pixel_loop),
    FunctionTool(diagnose_cpa_escalation),
    FunctionTool(diagnose_statistical_outlier),
]


def _coerce(record: Dict[str, Any], key: str) -> float:
    """Numeric coercion matching the original `float(row.get(key, 0))`.

    A missing column yields 0.0; a present-but-null cell yields NaN, and every
    subsequent comparison against NaN is False, which drops the row to the
    statistical-outlier branch. That is existing behaviour, preserved.
    """
    return float(record.get(key, 0))


def resolve_item_id(row: Dict[str, Any], row_index: Any) -> str:
    """Reproduce `str(row.get("campaign_id", row.get("date", f"Record_{idx+1}")))`.

    Two details are load-bearing:

    * The fallback keys off column ABSENCE, not null-ness. When the column
      exists but the cell is null, the null is returned and stringified, exactly
      as pandas' Series.get does.
    * `row_index` is the pandas INDEX LABEL of the row, not its position in the
      filtered anomaly list. Those coincide only when the first rows of the
      frame happen to be the anomalous ones; using an enumerate counter here
      would silently diverge from the original as soon as a non-anomalous row
      precedes an anomalous one.
    """
    return str(row.get("campaign_id", row.get("date", f"Record_{row_index + 1}")))


def classify(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Apply the diagnostic ladder to one anomalous record.

    `entry` is {"index": <pandas index label>, "row": {<column>: <value>}}.

    Branch order and the strictness of every comparison are load-bearing: a row
    with spend of exactly 1000 must NOT match the budget-drain branch.
    """
    row = entry.get("row") or {}
    spend = _coerce(row, "spend")
    clicks = _coerce(row, "clicks")
    conversions = _coerce(row, "conversions")
    cpa = _coerce(row, "cpa_$")
    item_id = resolve_item_id(row, entry.get("index", 0))

    if spend > 1000 and conversions == 0:
        return diagnose_budget_drain(item_id, spend)
    if clicks > 5000 and spend < 100:
        return diagnose_bot_farm(item_id, clicks, spend)
    if conversions > 10000:
        return diagnose_pixel_loop(item_id, conversions)
    if cpa > 100:
        return diagnose_cpa_escalation(item_id, spend, conversions, cpa)
    return diagnose_statistical_outlier(item_id, spend, clicks, conversions)


# ---------------------------------------------------------------------------
# The ADK agent
# ---------------------------------------------------------------------------


class RootCauseDiagnosticsAdkAgent(BaseAgent):
    """Deterministic ADK agent: no model call, no nondeterminism.

    ADK's BaseAgent is the supported extension point for exactly this -- an
    agent whose control flow is code rather than a model. Input arrives in
    session state under `anomaly_records`; the result is written back under
    `diagnostics_result` via an event state_delta, which is how an ADK agent
    hands results to whatever runs next.
    """

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        entries: List[Dict[str, Any]] = ctx.session.state.get(STATE_INPUT_KEY) or []

        diagnostics: List[Dict[str, Any]] = []
        logs: List[str] = []
        total_risk = 0.0

        for entry in entries:
            diag = classify(entry)
            total_risk += diag["financial_risk_usd"]
            logs.append(
                f"Diagnosed {diag['id']}: [{diag['severity']}] {diag['title']} "
                f"| Risk: ${diag['financial_risk_usd']:,.2f}"
            )
            diagnostics.append(diag)

        result = {
            "diagnostics": diagnostics,
            "logs": logs,
            "total_financial_risk_usd": total_risk,
        }

        yield Event(
            author=self.name,
            invocation_id=ctx.invocation_id,
            actions=EventActions(state_delta={STATE_OUTPUT_KEY: result}),
        )


ADK_AGENT = RootCauseDiagnosticsAdkAgent(
    name="root_cause_diagnostics",
    description=(
        "Classifies anomalous marketing telemetry into named failure modes, "
        "quantifies budget at risk, and emits a structured remediation recipe."
    ),
)


# ---------------------------------------------------------------------------
# Sync bridge
# ---------------------------------------------------------------------------


def _run_coroutine_blocking(factory):
    """Run an async factory to completion from synchronous code.

    The pipeline is called from `async def` FastAPI handlers
    (POST /api/orchestrate_agents), so an event loop is usually already running
    on this thread and asyncio.run would raise. Fall back to a dedicated thread
    with its own loop in that case.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(factory())

    box: Dict[str, Any] = {}

    def _worker():
        try:
            box["value"] = asyncio.run(factory())
        except BaseException as exc:  # re-raised on the calling thread below
            box["error"] = exc

    thread = threading.Thread(target=_worker, name="adk-diagnostics")
    thread.start()
    thread.join()

    if "error" in box:
        raise box["error"]
    return box["value"]


_RUNNER: Optional[Runner] = None
_SESSION_SERVICE: Optional[InMemorySessionService] = None
_RUNNER_LOCK = threading.Lock()


def _get_runner():
    """Build the Runner once per process.

    Constructing a Runner per call worked but re-emitted ADK's app-name
    inference warning on every invocation, and the pipeline is called on a
    3-second dashboard poll.
    """
    global _RUNNER, _SESSION_SERVICE
    if _RUNNER is None:
        with _RUNNER_LOCK:
            if _RUNNER is None:
                _SESSION_SERVICE = InMemorySessionService()
                _RUNNER = Runner(
                    app_name=APP_NAME,
                    agent=ADK_AGENT,
                    session_service=_SESSION_SERVICE,
                )
    return _RUNNER, _SESSION_SERVICE


async def _invoke(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    runner, session_service = _get_runner()

    # A fresh session per invocation. Reusing one id against a shared service
    # would let state from the previous run leak into the next.
    session_id = f"{SESSION_ID}-{uuid.uuid4().hex}"

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=session_id,
        state={STATE_INPUT_KEY: records},
    )

    # ADK requires a message (or a resumed invocation_id) to open an invocation.
    # This agent takes its input from session state rather than from the message,
    # so the message is just the trigger.
    trigger = types.Content(
        role="user",
        parts=[types.Part(text="Diagnose the anomalous records in session state.")],
    )

    result: Optional[Dict[str, Any]] = None
    try:
        async for event in runner.run_async(
            user_id=USER_ID, session_id=session_id, new_message=trigger
        ):
            actions = getattr(event, "actions", None)
            delta = getattr(actions, "state_delta", None) if actions else None
            if delta and STATE_OUTPUT_KEY in delta:
                result = delta[STATE_OUTPUT_KEY]
    finally:
        # The session service is process-lived, so sessions would otherwise
        # accumulate for the lifetime of the container.
        await session_service.delete_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session_id
        )

    if result is None:
        raise RuntimeError(
            "ADK diagnostics agent produced no result event; "
            f"expected a state_delta carrying '{STATE_OUTPUT_KEY}'."
        )
    return result


def run_diagnostics(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Classify anomalous records through the ADK runtime.

    `entries` is one {"index": <pandas index label>, "row": {<column>: <value>}}
    per anomalous row, in frame order.

    Returns {"diagnostics": [...], "logs": [...], "total_financial_risk_usd": float}.
    """
    return _run_coroutine_blocking(lambda: _invoke(entries))
