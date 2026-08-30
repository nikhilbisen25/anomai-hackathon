"""Review-and-approve remediation: the second route Agent_04 can take.

/api/execute_action stays what it is -- one click, immediate dispatch. These
endpoints add the path where the agent proposes and a human decides, without
changing the behaviour of the one that already exists.

Every route requires a token, like the rest of /api/*.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.agents.remediation_plan import (
    MODE_HYBRID,
    PLAN_STORE,
    requires_review,
    summarise,
)
from backend.agents.remediation_playbook import action_code_for
from backend.auth import current_user
from backend.simulator.engine import SIMULATOR

router = APIRouter(prefix="/api/remediation", tags=["remediation"])


class ProposePlanRequest(BaseModel):
    record_id: str
    action: str
    category: Optional[str] = None
    financial_risk_usd: float = 0.0


class ApproveStepsRequest(BaseModel):
    step_ids: List[str]


class RejectPlanRequest(BaseModel):
    reason: str = ""


def _envelope(plan: Dict[str, Any]) -> Dict[str, Any]:
    return {"plan": plan, "summary": summarise(plan)}


def _plan_or_404(plan_id: str) -> Dict[str, Any]:
    plan = PLAN_STORE.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"No remediation plan {plan_id}.")
    return plan


@router.post("/plans")
async def propose_plan(
    req: ProposePlanRequest,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    """Expand an action into reviewable steps and stage it.

    The plan records the execution mode in force when it was proposed, and
    whether that mode would have required review at all -- so a plan proposed
    under autopilot is still readable as "this would have run unattended".
    """
    mode = getattr(SIMULATOR, "execution_mode", MODE_HYBRID)
    plan = PLAN_STORE.propose(
        record_id=req.record_id,
        action=req.action,
        category=req.category,
        financial_risk_usd=req.financial_risk_usd,
        execution_mode=mode,
        proposed_by=user.get("email", "Agent_04_Remediation"),
    )
    body = _envelope(plan)
    body["would_require_review"] = requires_review(
        mode,
        req.financial_risk_usd,
        getattr(SIMULATOR, "burn_threshold", 0.0),
    )
    return body


@router.get("/plans")
async def list_plans(
    status: Optional[str] = None,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    plans = PLAN_STORE.list(status=status)
    return {"plans": plans, "count": len(plans)}


@router.get("/plans/{plan_id}")
async def get_plan(
    plan_id: str,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    return _envelope(_plan_or_404(plan_id))


@router.post("/plans/{plan_id}/approve")
async def approve_steps(
    plan_id: str,
    req: ApproveStepsRequest,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    _plan_or_404(plan_id)
    try:
        plan = PLAN_STORE.approve_steps(plan_id, req.step_ids)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _envelope(plan)


@router.post("/plans/{plan_id}/revoke")
async def revoke_steps(
    plan_id: str,
    req: ApproveStepsRequest,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    _plan_or_404(plan_id)
    try:
        plan = PLAN_STORE.revoke_steps(plan_id, req.step_ids)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _envelope(plan)


@router.post("/plans/{plan_id}/reject")
async def reject_plan(
    plan_id: str,
    req: RejectPlanRequest,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    _plan_or_404(plan_id)
    try:
        plan = PLAN_STORE.reject(plan_id, reason=req.reason)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _envelope(plan)


@router.post("/plans/{plan_id}/execute")
async def execute_plan(
    plan_id: str,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    """Run the approved steps. Unapproved mutating steps are skipped, not run.

    The simulator is only told a remediation happened when every mutating step
    in the plan actually ran. A partial plan left something unfixed, so
    crediting it as a completed mitigation would overstate the result.
    """
    plan = _plan_or_404(plan_id)
    try:
        plan = PLAN_STORE.execute(plan_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    action_code = action_code_for(plan["category"])
    if plan["skipped_write_count"] == 0 and plan["executed_write_count"] > 0 and action_code:
        SIMULATOR.remediate(action_code, triggered_by="USER_APPROVED_PLAN")

    body = _envelope(plan)
    body["sim_state"] = SIMULATOR.get_full_state()
    return body
