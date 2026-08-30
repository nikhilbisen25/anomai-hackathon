"""The human-in-the-loop half of Agent_04.

Today a remediation is one atomic act: the operator clicks, /api/execute_action
calls SIMULATOR.remediate(), and the money is banked. `execution_mode` is
stored on the simulator and echoed in state, but nothing reads it -- so the
"Hybrid Guarded Mode" and "Manual Approval Only" the settings screen offers are
labels over identical behaviour.

This module supplies the other option: the agent proposes a plan, a human ticks
the steps that change something, and only then does anything run.

The lifecycle, and the invariants each transition holds:

    PROPOSED   steps expanded from the playbook. READ steps arrive approved
               (approving a read adds friction without adding control); every
               WRITE step arrives unapproved.
    APPROVED   at least one WRITE step has been ticked. Ticking is additive and
               explicit -- there is no "approve all" that a caller could reach
               by accident.
    EXECUTED   every step ran.
    PARTIALLY_EXECUTED
               approved steps ran, unapproved WRITE steps were skipped. This is
               a legitimate resting state, not a failure: it is what "I want
               steps 1-4 but not the refund claim" looks like.
    REJECTED   nothing ran and nothing will.

Two invariants matter more than the rest, and both are tested:

  * An unapproved WRITE step never executes, under any mode.
  * No mitigated risk is banked until the plan actually executes. A proposed
    plan reports 0.0, matching how `stage_action` in remediation_adk.py already
    treats a staged receipt.

State lives in a process-local dict, consistent with SIMULATOR and ACTIONS_TAKEN
elsewhere in this demo. It does not survive a restart and is not shared between
workers; both are fine for a single-process demo and would not be for a
deployment.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

from backend.agents.remediation_playbook import READ, WRITE, resolve_category, steps_for

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

STATUS_PROPOSED = "PROPOSED"
STATUS_APPROVED = "APPROVED"
STATUS_EXECUTED = "EXECUTED"
STATUS_PARTIAL = "PARTIALLY_EXECUTED"
STATUS_REJECTED = "REJECTED"

STEP_PENDING = "PENDING"
STEP_DONE = "DONE"
STEP_SKIPPED = "SKIPPED"

MODE_AUTOPILOT = "autopilot"
MODE_HYBRID = "hybrid"
MODE_MANUAL = "manual"

_TRUTHY = {"1", "true", "yes", "on"}


def gate_enabled() -> bool:
    """Feature flag for routing /api/execute_action through this module.

    Defaults to false, so the existing one-click path is untouched until a
    deployment opts in. The plan endpoints themselves are always available --
    they add a second route to remediation rather than changing the first.

    Read per call rather than cached at import, matching
    _adk_remediation_enabled() in backend/agents/orchestrator.py, so it can be
    flipped in a running process and in tests.
    """
    return os.environ.get("REMEDIATION_PLAN_GATE_ENABLED", "false").strip().lower() in _TRUTHY


def requires_review(mode: str, financial_risk_usd: float, burn_threshold: float) -> bool:
    """Whether a remediation should be staged for review rather than executed.

    This is where the settings screen's own copy is finally honoured:

      autopilot  never review -- "without human intervention".
      manual     always review -- "zero automated action execution".
      hybrid     review when the money at stake clears the burn threshold --
                 "auto-mitigate routine spend leaks; stage critical outages".
    """
    normalised = (mode or MODE_HYBRID).strip().lower()
    if normalised == MODE_AUTOPILOT:
        return False
    if normalised == MODE_MANUAL:
        return True
    return float(financial_risk_usd or 0.0) >= float(burn_threshold or 0.0)


def _now() -> str:
    return datetime.now().strftime(TIMESTAMP_FORMAT)


class RemediationPlanStore:
    """Process-local store of proposed and executed plans."""

    def __init__(self) -> None:
        self._plans: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    # --- Lifecycle ---------------------------------------------------------

    def propose(
        self,
        record_id: str,
        action: str,
        category: Optional[str] = None,
        financial_risk_usd: float = 0.0,
        execution_mode: str = MODE_HYBRID,
        proposed_by: str = "Agent_04_Remediation",
    ) -> Dict[str, Any]:
        """Expand an action into steps and stage it for review."""
        plan_id = f"PLAN_{record_id}_{int(time.time() * 1000) % 100000}"
        resolved_category = resolve_category(category, action)

        steps = []
        for step in steps_for(category, action):
            step_id = f"{plan_id}_S{step['ordinal']}"
            steps.append({
                **step,
                "step_id": step_id,
                # READ steps arrive approved; WRITE steps never do.
                "approved": step["effect"] == READ,
                "status": STEP_PENDING,
                "executed_at": None,
            })

        plan = {
            "plan_id": plan_id,
            "record_id": record_id,
            "action": action,
            "category": resolved_category,
            "status": STATUS_PROPOSED,
            "execution_mode": (execution_mode or MODE_HYBRID).strip().lower(),
            "proposed_by": proposed_by,
            "proposed_at": _now(),
            "executed_at": None,
            "financial_risk_usd": float(financial_risk_usd or 0.0),
            # Nothing has run, so nothing is mitigated. Mirrors stage_action().
            "mitigated_risk_usd": 0.0,
            "steps": steps,
        }
        with self._lock:
            self._plans[plan_id] = plan
        return plan

    def get(self, plan_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._plans.get(plan_id)

    def list(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            plans = list(self._plans.values())
        if status:
            wanted = status.strip().upper()
            plans = [p for p in plans if p["status"] == wanted]
        return sorted(plans, key=lambda p: p["proposed_at"], reverse=True)

    def approve_steps(self, plan_id: str, step_ids: Iterable[str]) -> Dict[str, Any]:
        """Tick the named steps. Additive: previously approved steps stay approved.

        Raises KeyError for an unknown plan and ValueError for a step id that is
        not in it -- a silent no-op here would look identical to an approval
        that landed, which is the wrong failure mode for a permission gate.
        """
        plan = self._require_open(plan_id)
        wanted = set(step_ids)
        known = {s["step_id"] for s in plan["steps"]}
        unknown = wanted - known
        if unknown:
            raise ValueError(f"steps not in plan {plan_id}: {sorted(unknown)}")

        with self._lock:
            for step in plan["steps"]:
                if step["step_id"] in wanted:
                    step["approved"] = True
            if any(s["approved"] for s in plan["steps"] if s["effect"] == WRITE):
                plan["status"] = STATUS_APPROVED
        return plan

    def revoke_steps(self, plan_id: str, step_ids: Iterable[str]) -> Dict[str, Any]:
        """Untick steps. READ steps cannot be revoked -- they change nothing."""
        plan = self._require_open(plan_id)
        wanted = set(step_ids)

        with self._lock:
            for step in plan["steps"]:
                if step["step_id"] in wanted and step["effect"] == WRITE:
                    step["approved"] = False
            if not any(s["approved"] for s in plan["steps"] if s["effect"] == WRITE):
                plan["status"] = STATUS_PROPOSED
        return plan

    def reject(self, plan_id: str, reason: str = "") -> Dict[str, Any]:
        plan = self._require_open(plan_id)
        with self._lock:
            plan["status"] = STATUS_REJECTED
            plan["rejected_at"] = _now()
            plan["rejection_reason"] = reason
            for step in plan["steps"]:
                if step["status"] == STEP_PENDING:
                    step["status"] = STEP_SKIPPED
        return plan

    def execute(self, plan_id: str) -> Dict[str, Any]:
        """Run the approved steps in order; skip the rest.

        Returns the plan. The caller is responsible for whatever the final
        WRITE step means in the simulator -- this module decides *whether*
        something may run, not what running it does.
        """
        plan = self._require_open(plan_id)

        with self._lock:
            executed_writes = 0
            for step in plan["steps"]:
                if step["approved"]:
                    step["status"] = STEP_DONE
                    step["executed_at"] = _now()
                    if step["effect"] == WRITE:
                        executed_writes += 1
                else:
                    # An unapproved step is skipped, never run. This is the
                    # invariant the whole module exists for.
                    step["status"] = STEP_SKIPPED

            skipped_writes = [
                s for s in plan["steps"]
                if s["effect"] == WRITE and s["status"] == STEP_SKIPPED
            ]
            plan["status"] = STATUS_PARTIAL if skipped_writes else STATUS_EXECUTED
            plan["executed_at"] = _now()
            plan["executed_write_count"] = executed_writes
            plan["skipped_write_count"] = len(skipped_writes)
            # Risk is credited only for a plan that ran every mutating step.
            # A partial plan left something unfixed, so claiming the full
            # saving would overstate what the operator actually authorised.
            plan["mitigated_risk_usd"] = (
                plan["financial_risk_usd"] if not skipped_writes else 0.0
            )
        return plan

    def clear(self) -> None:
        """Drop every plan. For tests and for /api/mock/reset."""
        with self._lock:
            self._plans.clear()

    # --- Helpers -----------------------------------------------------------

    def _require_open(self, plan_id: str) -> Dict[str, Any]:
        plan = self.get(plan_id)
        if plan is None:
            raise KeyError(plan_id)
        if plan["status"] in (STATUS_EXECUTED, STATUS_PARTIAL, STATUS_REJECTED):
            raise ValueError(f"plan {plan_id} is already {plan['status']}")
        return plan


def summarise(plan: Dict[str, Any]) -> Dict[str, Any]:
    """Counts a reviewer wants before reading the step list."""
    steps = plan["steps"]
    return {
        "total": len(steps),
        "read_only": sum(1 for s in steps if s["effect"] == READ),
        "needs_approval": sum(1 for s in steps if s["requires_approval"]),
        "approved": sum(1 for s in steps if s["approved"]),
        "awaiting_approval": sum(
            1 for s in steps if s["requires_approval"] and not s["approved"]
        ),
        "estimated_seconds": sum(s["est_seconds"] for s in steps if s["approved"]),
    }


# Process-wide singleton, alongside SIMULATOR.
PLAN_STORE = RemediationPlanStore()
