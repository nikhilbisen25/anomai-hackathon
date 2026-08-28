"""Agent_05 (Audit & Governance Compliance) on the Google ADK runtime.

Migrated from the hand-written implementation in
`backend.agents.orchestrator.AuditGovernanceAgent`. Enabled by the
ADK_GOVERNANCE_ENABLED feature flag, which defaults to false.

Scope of the migration, and why it is drawn where it is:

* This is a *runtime* migration. The audit and SLA rules are reimplemented here
  independently of the original ladder -- sharing the code would make the
  equivalence assertion vacuous -- but they produce identical output, which is
  what lets the golden test compare the two paths.

* This module reads no clock. Every wall-clock value (the node start/end
  timestamps, the per-log timestamps, and the orchestration run id) is produced
  on the orchestrator side and passed in. Two implementations that each call
  datetime.now() independently can never be asserted equivalent; keeping a
  single clock is what makes the comparison meaningful.

* `diagnostics` is passed as a COUNT. The original only ever reads
  len(diagnostics), for the SLA check; nothing inspects a diagnostic's contents.

Known duplication: the sync/async bridge below is a second copy of the one in
diagnostics_adk.py. They were deliberately not merged, because doing so would
have meant editing Agent_03, which was out of scope for this change. Worth
hoisting into a shared backend/agents/adk_runtime.py when both are settled.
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

APP_NAME = "anomai-governance"
USER_ID = "anomai-pipeline"
SESSION_ID = "governance-session"

STATE_INPUT_KEY = "governance_request"
STATE_OUTPUT_KEY = "governance_result"

# Grade applied to every audited action. Note this is unconditional: see
# `build_audit_entry`.
AUDIT_STATUS_VERIFIED = "COMPLIANT_AND_VERIFIED"

SLA_COMPLIANT = "100% SLA COMPLIANT"
SLA_BREACHED = "ACTION REQUIRED"

HEALTH_SCORE_PASS = 100.0
HEALTH_SCORE_FAIL = 85.0


# ---------------------------------------------------------------------------
# Governance rules
# ---------------------------------------------------------------------------


def build_audit_entry(receipt: Dict[str, Any]) -> Dict[str, Any]:
    """Turn one remediation receipt into a tamper-evident audit record.

    Two behaviours are carried over from the original verbatim and are NOT
    defects introduced here (see docs/02-agent05-adk-migration.md):

    * `status` is hardcoded to COMPLIANT_AND_VERIFIED regardless of the
      receipt's own status, so a PENDING_USER_APPROVAL action -- one that was
      staged and never executed -- is still recorded as verified.
    * The four indexed keys are required. A receipt missing any of them raises
      KeyError rather than being skipped or recorded as malformed.
    """
    return {
        "audit_id": f"AUDIT_{receipt['action_id']}",
        "timestamp": receipt["timestamp"],
        "record_id": receipt["record_id"],
        "action": receipt["action_name"],
        "status": AUDIT_STATUS_VERIFIED,
        "risk_mitigated_usd": receipt.get("mitigated_risk_usd", 0.0),
    }


def evaluate_sla(diagnostics_count: int, receipts_count: int) -> Dict[str, Any]:
    """Grade the run.

    The original criterion is pure arity: every diagnostic must have produced a
    receipt. It does not inspect whether those actions actually executed, and
    0 == 0 grades an empty run fully compliant.
    """
    sla_pass = diagnostics_count == receipts_count
    health_score = HEALTH_SCORE_PASS if sla_pass else HEALTH_SCORE_FAIL
    return {
        "sla_pass": sla_pass,
        "sla_compliance": SLA_COMPLIANT if sla_pass else SLA_BREACHED,
        "health_score": health_score,
    }


def summarize_mitigation(
    ingest_stats: Dict[str, Any],
    ml_stats: Dict[str, Any],
    receipts_count: int,
    audit_entries: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Roll the run up into the financial summary the dashboard reads."""
    return {
        "total_budget_analyzed": ingest_stats.get("total_spend", 0.0),
        "total_anomalies_detected": ml_stats.get("anomalies_detected", 0),
        "total_actions_executed": receipts_count,
        # sum() over an empty sequence returns int 0, not 0.0. Preserved.
        "total_saved_risk_usd": sum(e["risk_mitigated_usd"] for e in audit_entries),
    }


# Registered so an LlmAgent can drive the same governance primitives later.
GOVERNANCE_TOOLS = [
    FunctionTool(build_audit_entry),
    FunctionTool(evaluate_sla),
    FunctionTool(summarize_mitigation),
]


def compile_governance_summary(request: Dict[str, Any]) -> Dict[str, Any]:
    """Apply the full governance pass to one orchestration run."""
    # Indexed, not .get(..., default). Defensive coercion here would diverge
    # from the original: legacy raises TypeError on a None receipts list and
    # AttributeError on None stats, and the ADK path has to fail the same way.
    receipts: List[Dict[str, Any]] = request["action_receipts"]
    ingest_stats: Dict[str, Any] = request["ingest_stats"]
    ml_stats: Dict[str, Any] = request["ml_stats"]
    diagnostics_count: int = request["diagnostics_count"]

    audit_entries: List[Dict[str, Any]] = []
    logs: List[str] = []

    for receipt in receipts:
        audit_entries.append(build_audit_entry(receipt))
        logs.append(
            f"Logged compliance audit entry for {receipt['record_id']}: "
            f"'{receipt['action_name']}'"
        )

    sla = evaluate_sla(diagnostics_count, len(receipts))

    summary = {
        # Supplied by the caller; this module reads no clock.
        "orchestration_run_id": request["run_id"],
        "sla_compliance": sla["sla_compliance"],
        "system_health_score": f"{sla['health_score']}%",
        "total_audit_records": len(audit_entries),
        "audit_trail": audit_entries,
        "mitigation_summary": summarize_mitigation(
            ingest_stats, ml_stats, len(receipts), audit_entries
        ),
    }

    return {"summary": summary, "logs": logs}


# ---------------------------------------------------------------------------
# The ADK agent
# ---------------------------------------------------------------------------


class AuditGovernanceAdkAgent(BaseAgent):
    """Deterministic ADK agent: no model call, no nondeterminism.

    Input arrives in session state under `governance_request`; the compiled
    summary is handed back through an event state_delta, which is how an ADK
    agent passes results to whatever runs next.
    """

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        request: Dict[str, Any] = ctx.session.state[STATE_INPUT_KEY]
        result = compile_governance_summary(request)

        yield Event(
            author=self.name,
            invocation_id=ctx.invocation_id,
            actions=EventActions(state_delta={STATE_OUTPUT_KEY: result}),
        )


ADK_AGENT = AuditGovernanceAdkAgent(
    name="audit_governance",
    description=(
        "Verifies post-action stability, writes tamper-evident audit records, "
        "and grades enterprise SLA compliance for an orchestration run."
    ),
)


# ---------------------------------------------------------------------------
# Sync bridge
# ---------------------------------------------------------------------------

_RUNNER: Optional[Runner] = None
_SESSION_SERVICE: Optional[InMemorySessionService] = None
_RUNNER_LOCK = threading.Lock()


def _get_runner():
    """Build the Runner once per process.

    Per-call construction re-emits ADK's app-name inference warning on every
    invocation, and the pipeline runs on a 3-second dashboard poll.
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


def _run_coroutine_blocking(factory):
    """Run an async factory to completion from synchronous code.

    The pipeline is called from `async def` FastAPI handlers
    (POST /api/orchestrate_agents), so a loop is usually already running on this
    thread and asyncio.run would raise. Fall back to a dedicated thread in that
    case.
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

    thread = threading.Thread(target=_worker, name="adk-governance")
    thread.start()
    thread.join()

    if "error" in box:
        raise box["error"]
    return box["value"]


async def _invoke(request: Dict[str, Any]) -> Dict[str, Any]:
    runner, session_service = _get_runner()

    # A fresh session per invocation. Reusing one id against a shared service
    # would let state from the previous run leak into the next.
    session_id = f"{SESSION_ID}-{uuid.uuid4().hex}"

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=session_id,
        state={STATE_INPUT_KEY: request},
    )

    # ADK requires a message (or a resumed invocation_id) to open an invocation.
    # This agent takes its input from session state, so the message is only a
    # trigger.
    trigger = types.Content(
        role="user",
        parts=[types.Part(text="Audit the orchestration run in session state.")],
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
            "ADK governance agent produced no result event; "
            f"expected a state_delta carrying '{STATE_OUTPUT_KEY}'."
        )
    return result


def run_governance(request: Dict[str, Any]) -> Dict[str, Any]:
    """Compile the governance summary through the ADK runtime.

    `request` carries run_id, ingest_stats, ml_stats, diagnostics_count and
    action_receipts. Returns {"summary": {...}, "logs": [...]}.
    """
    return _run_coroutine_blocking(lambda: _invoke(request))
