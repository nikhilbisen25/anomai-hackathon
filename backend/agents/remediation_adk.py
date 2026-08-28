"""Agent_04 (Autonomous Remediation) on the Google ADK runtime.

Migrated from the hand-written implementation in
`backend.agents.orchestrator.AutonomousRemediationAgent`. Enabled by the
ADK_REMEDIATION_ENABLED feature flag, which defaults to false.

Scope, and one way this differs from the Agent_03 and Agent_05 migrations:

* Runtime migration, not a behaviour change. The dispatch rules are
  reimplemented here independently -- sharing them with the legacy loop would
  make the equivalence assertion vacuous -- but they produce identical output.

* **This module DOES read the clock**, unlike diagnostics_adk.py and
  governance_adk.py, which take every wall-clock value from the caller. It has
  to: the original reads time.time() and datetime.now() once per receipt,
  INSIDE the loop, so hoisting those reads into the wrapper would change when
  they are sampled. Reading them here, at the same points and in the same
  order, is the faithful choice. tests/conftest.py freezes this module's clock
  alongside the orchestrator's so both paths still sample one logical clock.

* The rules are exposed as ADK FunctionTools so an LlmAgent can later decide
  which action to dispatch rather than following a fixed branch.

Known duplication: the sync/async bridge below is a third copy of the one in
diagnostics_adk.py and governance_adk.py. Not merged, because doing so would
mean editing Agents 03 and 05, which is out of scope here. All three should be
hoisted into backend/agents/adk_runtime.py once they settle.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from datetime import datetime
from typing import Any, AsyncGenerator, Dict, List, Optional

from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

import time

APP_NAME = "anomai-remediation"
USER_ID = "anomai-pipeline"
SESSION_ID = "remediation-session"

STATE_INPUT_KEY = "remediation_request"
STATE_OUTPUT_KEY = "remediation_result"

STATUS_EXECUTED = "EXECUTED_AUTOMATICALLY"
STATUS_STAGED = "PENDING_USER_APPROVAL"

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

# The suffix is milliseconds-since-epoch modulo 100000, so it repeats every 100
# seconds and is identical for every receipt built within the same millisecond.
ACTION_ID_MODULUS = 100000


def _mint_action_id(item_id: str) -> str:
    """Reproduce `f"ACT_{item_id}_{int(time.time()*1000)%100000}"`.

    Note this is NOT unique. Two diagnostics carrying the same id -- which
    happens whenever one campaign has several anomalous rows, since Agent_03
    derives its id from campaign_id -- produce byte-identical action_ids when
    dispatched in the same millisecond. Preserved; see the migration report.
    """
    return f"ACT_{item_id}_{int(time.time() * 1000) % ACTION_ID_MODULUS}"


def _now() -> str:
    return datetime.now().strftime(TIMESTAMP_FORMAT)


# ---------------------------------------------------------------------------
# Dispatch actions
# ---------------------------------------------------------------------------


def execute_action(item_id: str, action: str, risk: float) -> Dict[str, Any]:
    """Dispatch a remediation policy immediately and return its receipt.

    Clock reads are ordered action_id-then-timestamp to match the original.
    """
    action_id = _mint_action_id(item_id)
    return {
        "action_id": action_id,
        "record_id": item_id,
        "action_name": action,
        "status": STATUS_EXECUTED,
        "timestamp": _now(),
        "mitigated_risk_usd": risk,
        "message": f"Successfully executed policy action: '{action}'",
    }


def stage_action(item_id: str, action: str) -> Dict[str, Any]:
    """Stage a remediation policy for human approval and return its receipt.

    A staged action banks NO mitigated risk: the receipt records 0.0 regardless
    of the diagnostic's financial_risk_usd, because nothing was actually done.
    """
    action_id = _mint_action_id(item_id)
    return {
        "action_id": action_id,
        "record_id": item_id,
        "action_name": action,
        "status": STATUS_STAGED,
        "timestamp": _now(),
        "mitigated_risk_usd": 0.0,
        "message": f"Action staged for manual click: '{action}'",
    }


# Registered so an LlmAgent can choose between dispatching and staging later.
REMEDIATION_TOOLS = [
    FunctionTool(execute_action),
    FunctionTool(stage_action),
]


def dispatch_all(request: Dict[str, Any]) -> Dict[str, Any]:
    """Run the full remediation pass over one batch of diagnostics."""
    # Indexed, not .get(..., default): defensive coercion here would diverge
    # from the original, which raises on a None diagnostics list.
    diagnostics: List[Dict[str, Any]] = request["diagnostics"]
    auto_execute: bool = request["auto_execute"]

    receipts: List[Dict[str, Any]] = []
    logs: List[str] = []
    total_mitigated_risk_usd = 0.0

    for diagnostic in diagnostics:
        item_id = diagnostic["id"]
        action = diagnostic["primary_action"]
        risk = diagnostic.get("financial_risk_usd", 0.0)

        if auto_execute:
            logs.append(f"⚡ [AUTO-DISPATCH] Executing '{action}' on Target '{item_id}'...")
            total_mitigated_risk_usd += risk
            receipts.append(execute_action(item_id, action, risk))
        else:
            logs.append(
                f"⏸️ [STAGED] Staged action '{action}' for User Approval on Target '{item_id}'."
            )
            receipts.append(stage_action(item_id, action))

    return {
        "receipts": receipts,
        "logs": logs,
        # Unrounded. The caller rounds for output_payload but formats the raw
        # value for the insight line, and those can differ.
        "total_mitigated_risk_usd": total_mitigated_risk_usd,
    }


# ---------------------------------------------------------------------------
# The ADK agent
# ---------------------------------------------------------------------------


class AutonomousRemediationAdkAgent(BaseAgent):
    """Deterministic ADK agent: no model call, no nondeterminism beyond the clock.

    Input arrives in session state under `remediation_request`; the receipts are
    handed back through an event state_delta.
    """

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        request: Dict[str, Any] = ctx.session.state[STATE_INPUT_KEY]
        result = dispatch_all(request)

        yield Event(
            author=self.name,
            invocation_id=ctx.invocation_id,
            actions=EventActions(state_delta={STATE_OUTPUT_KEY: result}),
        )


ADK_AGENT = AutonomousRemediationAdkAgent(
    name="autonomous_remediation",
    description=(
        "Dispatches or stages remediation policies for diagnosed anomalies and "
        "emits a signed-off action receipt for each one."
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
    thread and asyncio.run would raise.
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

    thread = threading.Thread(target=_worker, name="adk-remediation")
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
        parts=[types.Part(text="Dispatch remediation for the diagnostics in session state.")],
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
            "ADK remediation agent produced no result event; "
            f"expected a state_delta carrying '{STATE_OUTPUT_KEY}'."
        )
    return result


def run_remediation(request: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch remediation through the ADK runtime.

    `request` carries `diagnostics` and `auto_execute`. Returns
    {"receipts": [...], "logs": [...], "total_mitigated_risk_usd": float}.
    """
    return _run_coroutine_blocking(lambda: _invoke(request))
