"""Remediation approval flow.

Two halves, in the order the project's working rules require:

  1. CHARACTERISATION -- pins the behaviour of SIMULATOR.remediate() as it
     stands *before* the approval flow existed. Nothing in this half asserts
     anything new; it exists so that adding the approval path cannot silently
     move the one-click path. If these fail, the default path regressed.

  2. THE NEW PATH -- the plan catalogue and the staged executor, which only
     run when ANOMAI_APPROVAL_FLOW_ENABLED is set. With the flag off the
     server must behave exactly as it did before.
"""

import os
import re

import pytest

from backend.simulator.engine import CampaignSimulator

ACTION_CODES = ["PAUSE_BUDGET", "ENABLE_BOT_SHIELD", "AUDIT_GTM_PIXEL", "LOWER_BIDS"]

# Fields whose value is derived from the wall clock or a counter. The
# characterisation compares their *shape*, not their value.
VOLATILE = {"id", "receipt_id", "hash", "fullHash", "timestamp"}


def _sim():
    """A simulator with a settled tick history, like a live session."""
    sim = CampaignSimulator()
    for _ in range(3):
        sim.step()
    return sim


def _stable(receipt):
    return {k: v for k, v in receipt.items() if k not in VOLATILE}


# ------------------------------------------------------------------ 1. before


@pytest.mark.parametrize("code", ACTION_CODES)
def test_one_click_remediate_receipt_shape_is_unchanged(code):
    """The receipt the existing one-click path emits, field by field.

    remediate() returns the whole simulator state, not the receipt; the receipt
    is left on .latest_receipt and pushed onto .audit_log. That indirection is
    itself part of the behaviour being pinned.
    """
    sim = _sim()
    state = sim.remediate(code, triggered_by="USER_OPERATOR")
    assert "kpis" in state, "remediate() returns get_full_state(), not the receipt"
    receipt = sim.latest_receipt
    assert receipt is sim.audit_log[0]

    # Volatile fields exist and are well-formed.
    assert re.fullmatch(r"ACT-\d{6}", receipt["id"])
    assert re.fullmatch(r"REC_\d{1,6}", receipt["receipt_id"])
    assert re.fullmatch(r"sha256:[0-9a-f]{4}\.\.\.[0-9a-f]{4}", receipt["hash"])
    assert re.fullmatch(r"[0-9a-f]{64}", receipt["fullHash"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", receipt["timestamp"])

    stable = _stable(receipt)
    assert stable["action_code"] == code
    assert stable["status"] == "VERIFIED & LOCKED"
    assert stable["sla_compliance"] == "100% SLA COMPLIANT"
    assert stable["campaign"] == "CMP_0002"
    assert stable["actor"] == "Human Operator (Admin Approval)"
    assert stable["actorType"] == "human"
    assert stable["policy"] == stable["action_name"]
    assert isinstance(stable["rescued"], float)
    assert stable["rescued"] == stable["mitigated_risk_usd"]

    # The approval flow must not add keys to the one-click receipt.
    assert set(receipt) == {
        "id", "receipt_id", "hash", "fullHash", "timestamp", "action_code",
        "action_name", "policy", "actor", "actorType", "campaign", "fleet",
        "rescued", "mitigated_risk_usd", "status", "sla_compliance", "details",
    }


@pytest.mark.parametrize(
    "code,expected_state",
    [
        ("PAUSE_BUDGET", "BUDGET_PAUSED"),
        ("ENABLE_BOT_SHIELD", "BOT_SHIELD_ACTIVE"),
        ("AUDIT_GTM_PIXEL", "PIXEL_DEDUPLICATED"),
        ("LOWER_BIDS", "BIDS_LOWERED"),
    ],
)
def test_one_click_remediate_sets_active_remediation(code, expected_state):
    sim = _sim()
    sim.remediate(code, triggered_by="USER_OPERATOR")
    assert sim.active_remediation == expected_state


def test_one_click_remediate_appends_to_audit_and_mitigated():
    sim = _sim()
    before_audit = len(sim.audit_log)
    before_mit = len(sim.mitigated_alerts)
    sim.remediate("PAUSE_BUDGET", triggered_by="USER_OPERATOR")
    assert len(sim.audit_log) == before_audit + 1
    assert len(sim.mitigated_alerts) == before_mit + 1
    # Newest first.
    assert sim.audit_log[0]["action_code"] == "PAUSE_BUDGET"


def test_actor_attribution_is_a_substring_test_for_AGENT():
    """Attribution keys off `"AGENT" in triggered_by.upper()` and nothing else."""
    sim = _sim()
    sim.remediate("PAUSE_BUDGET", triggered_by="AUTONOMOUS_AGENT")
    assert sim.latest_receipt["actor"] == "Agent_04_Remediation"
    assert sim.latest_receipt["actorType"] == "agent"

    sim.remediate("PAUSE_BUDGET", triggered_by="USER_OPERATOR")
    assert sim.latest_receipt["actor"] == "Human Operator (Admin Approval)"
    assert sim.latest_receipt["actorType"] == "human"


@pytest.mark.parametrize("trigger", ["AUTONOMOUS_GUARDRAILS_HYBRID",
                                     "AUTONOMOUS_GUARDRAILS_AUTOPILOT"])
def test_KNOWN_BUG_autonomous_remediation_is_signed_as_a_human(trigger):
    """The autonomous path is mis-attributed to a human in the audit ledger.

    Dashboard.tsx sends `AUTONOMOUS_GUARDRAILS_${mode}` when the guardrails
    fire with no operator involved. That string contains no "AGENT", so the
    substring rule above lands on the human branch: an action no person took
    is signed "Human Operator (Admin Approval)" in the governance ledger.

    This test asserts the WRONG behaviour on purpose, so the bug is recorded
    rather than silently carried. When it is fixed, invert these assertions --
    do not delete the test.
    """
    sim = _sim()
    sim.remediate("PAUSE_BUDGET", triggered_by=trigger)
    assert sim.latest_receipt["actor"] == "Human Operator (Admin Approval)"
    assert sim.latest_receipt["actorType"] == "human"


# -------------------------------------------------------------- 2. the plans


def test_every_action_code_has_a_plan():
    from backend.agents import remediation_plans as rp

    for code in ACTION_CODES:
        plan = rp.plan_for(code)
        assert plan["action_code"] == code
        assert plan["steps"], f"{code} has no steps"


def test_plan_steps_are_well_formed():
    from backend.agents import remediation_plans as rp

    for code in ACTION_CODES:
        plan = rp.plan_for(code)
        seen = set()
        for step in plan["steps"]:
            assert step["id"] not in seen, "step ids must be unique within a plan"
            seen.add(step["id"])
            assert step["kind"] in {"read", "compute", "write"}
            assert step["risk"] in {"none", "low", "high"}
            assert isinstance(step["required"], bool)
            assert isinstance(step["reversible"], bool)
            assert step["title"] and step["detail"]
            # Only writes name an external system and a scope.
            if step["kind"] == "write":
                assert step["system"] and step["scope"]
                assert step["simulated"] is True, (
                    "every write must be marked simulated -- this build makes no "
                    "outbound ad-platform calls and must not imply otherwise"
                )


def test_plans_end_by_writing_the_audit_receipt():
    from backend.agents import remediation_plans as rp

    for code in ACTION_CODES:
        assert rp.plan_for(code)["steps"][-1]["id"] == "audit_receipt"


def test_the_receipt_step_is_not_optional():
    from backend.agents import remediation_plans as rp

    for code in ACTION_CODES:
        last = rp.plan_for(code)["steps"][-1]
        assert last["required"] is True


def test_high_risk_steps_are_never_preselected():
    """A destructive step must be an explicit choice, not a default."""
    from backend.agents import remediation_plans as rp

    for code in ACTION_CODES:
        for step in rp.plan_for(code)["steps"]:
            if step["risk"] == "high":
                assert step["default_approved"] is False, (
                    f"{code}/{step['id']} is high risk and must default to unchecked"
                )


def test_gtm_plan_names_the_container_work():
    """The GTM pixel-loop path is the worked example in the UI."""
    from backend.agents import remediation_plans as rp

    steps = rp.plan_for("AUDIT_GTM_PIXEL")["steps"]
    ids = [s["id"] for s in steps]
    assert "read_container" in ids
    assert "publish_version" in ids

    publish = next(s for s in steps if s["id"] == "publish_version")
    assert publish["risk"] == "high"
    assert publish["kind"] == "write"
    assert "tagmanager" in publish["scope"]


def test_unknown_action_code_still_yields_a_usable_plan():
    from backend.agents import remediation_plans as rp

    plan = rp.plan_for("SOME_FUTURE_ACTION")
    assert plan["steps"][-1]["id"] == "audit_receipt"
    assert plan["generic"] is True


# ----------------------------------------------------------- 3. the executor


def test_executing_an_approved_subset_reports_each_step():
    from backend.agents import remediation_plans as rp

    plan = rp.plan_for("AUDIT_GTM_PIXEL")
    approved = [s["id"] for s in plan["steps"] if s["default_approved"]]
    result = rp.execute_plan("AUDIT_GTM_PIXEL", approved)

    assert [s["id"] for s in result["steps"]] == [s["id"] for s in plan["steps"]]
    for step in result["steps"]:
        assert step["outcome"] in {"executed", "skipped"}
        if step["id"] in approved:
            assert step["outcome"] == "executed"
        else:
            assert step["outcome"] == "skipped"


def test_declining_a_required_step_is_refused():
    from backend.agents import remediation_plans as rp

    with pytest.raises(ValueError, match="required"):
        rp.execute_plan("PAUSE_BUDGET", [])


def test_execute_plan_rejects_unknown_step_ids():
    from backend.agents import remediation_plans as rp

    plan = rp.plan_for("PAUSE_BUDGET")
    approved = [s["id"] for s in plan["steps"] if s["required"]]
    with pytest.raises(ValueError, match="unknown"):
        rp.execute_plan("PAUSE_BUDGET", approved + ["not_a_step"])


# ---------------------------------------------------------------- 4. the flag


def test_approval_flow_is_off_by_default(monkeypatch):
    monkeypatch.delenv("ANOMAI_APPROVAL_FLOW_ENABLED", raising=False)
    from backend.agents import remediation_plans as rp

    assert rp.approval_flow_enabled() is False


@pytest.mark.parametrize("raw,expected", [("1", True), ("true", True), ("TRUE", True),
                                          ("0", False), ("no", False), ("", False)])
def test_approval_flow_flag_parsing(monkeypatch, raw, expected):
    monkeypatch.setenv("ANOMAI_APPROVAL_FLOW_ENABLED", raw)
    from backend.agents import remediation_plans as rp

    assert rp.approval_flow_enabled() is expected


# ------------------------------------------------------------- 5. the routes


ADMIN = {"email": "admin@anomai.io", "role": "admin",
         "scope": {"brands": ["Nike", "Apple", "Spotify"], "campaigns": None}}


def test_routes_404_when_the_flag_is_off(monkeypatch):
    """With the default configuration the feature is unreachable, not just hidden."""
    import asyncio

    from fastapi import HTTPException

    import backend.main as api
    from backend.schemas.models import StagedRemediateRequest

    monkeypatch.delenv("ANOMAI_APPROVAL_FLOW_ENABLED", raising=False)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(api.get_remediation_plan(action_code="PAUSE_BUDGET", user=ADMIN))
    assert exc.value.status_code == 404

    with pytest.raises(HTTPException) as exc:
        asyncio.run(api.mock_remediate_staged(
            StagedRemediateRequest(action_code="PAUSE_BUDGET", approved_steps=[]), user=ADMIN))
    assert exc.value.status_code == 404


def test_plan_route_returns_the_plan_when_enabled(monkeypatch):
    import asyncio

    import backend.main as api

    monkeypatch.setenv("ANOMAI_APPROVAL_FLOW_ENABLED", "1")
    plan = asyncio.run(api.get_remediation_plan(action_code="AUDIT_GTM_PIXEL", user=ADMIN))
    assert plan["action_code"] == "AUDIT_GTM_PIXEL"
    assert plan["totals"]["high_risk"] >= 1
    assert "no outbound call" in plan["simulated_notice"].lower()


def test_declining_every_write_records_the_review_without_mitigating(monkeypatch):
    """A review that approves nothing must not mark the incident mitigated."""
    import asyncio

    import backend.main as api
    from backend.agents import remediation_plans as rp
    from backend.schemas.models import StagedRemediateRequest

    monkeypatch.setenv("ANOMAI_APPROVAL_FLOW_ENABLED", "1")
    before = api.SIMULATOR.active_remediation

    reads_only = [s["id"] for s in rp.plan_for("PAUSE_BUDGET")["steps"] if s["kind"] != "write"]
    out = asyncio.run(api.mock_remediate_staged(
        StagedRemediateRequest(action_code="PAUSE_BUDGET", approved_steps=reads_only), user=ADMIN))

    assert out["result"]["state_changing"] is False
    assert out["result"]["writes_executed"] == 0
    assert api.SIMULATOR.active_remediation == before, "no write approved, so nothing changed"


def test_approving_a_write_mitigates_and_annotates_the_receipt(monkeypatch):
    import asyncio

    import backend.main as api
    from backend.agents import remediation_plans as rp
    from backend.schemas.models import StagedRemediateRequest

    monkeypatch.setenv("ANOMAI_APPROVAL_FLOW_ENABLED", "1")
    plan = rp.plan_for("AUDIT_GTM_PIXEL")
    # Everything except the high-risk publish.
    approved = [s["id"] for s in plan["steps"] if s["risk"] != "high"]

    out = asyncio.run(api.mock_remediate_staged(
        StagedRemediateRequest(action_code="AUDIT_GTM_PIXEL", approved_steps=approved),
        user=ADMIN))

    assert out["result"]["state_changing"] is True
    assert out["result"]["high_risk_executed"] == 0
    assert api.SIMULATOR.active_remediation == "PIXEL_DEDUPLICATED"

    approval = api.SIMULATOR.latest_receipt["approval"]
    assert approval["mode"] == "staged_review"
    assert approval["approved_by"] == "admin@anomai.io"
    assert "publish_version" in approval["declined_steps"]
    assert approval["simulated"] is True


def test_staged_route_rejects_a_withheld_required_step(monkeypatch):
    import asyncio

    from fastapi import HTTPException

    import backend.main as api
    from backend.schemas.models import StagedRemediateRequest

    monkeypatch.setenv("ANOMAI_APPROVAL_FLOW_ENABLED", "1")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(api.mock_remediate_staged(
            StagedRemediateRequest(action_code="PAUSE_BUDGET", approved_steps=["read_campaign_state"]),
            user=ADMIN))
    assert exc.value.status_code == 400
    assert "required" in exc.value.detail


def test_ai_status_reports_the_flag(monkeypatch):
    """The dashboard reads the flag from here instead of probing a 404."""
    import asyncio

    import backend.main as api

    monkeypatch.delenv("ANOMAI_APPROVAL_FLOW_ENABLED", raising=False)
    assert asyncio.run(api.get_ai_status(user=ADMIN))["approval_flow_enabled"] is False

    monkeypatch.setenv("ANOMAI_APPROVAL_FLOW_ENABLED", "1")
    assert asyncio.run(api.get_ai_status(user=ADMIN))["approval_flow_enabled"] is True
