"""Agent_04's review-and-approve path.

The property under test throughout is that a step which mutates a live system
does not run until a human ticked it. Everything else here -- playbook
resolution, status transitions, the mode gate -- exists to support that one
guarantee, so most tests end by asserting on what did *not* happen.

The second property, easy to lose in a demo that likes big numbers: a plan
banks mitigated risk only when every mutating step actually ran. A plan where
the operator approved the diagnosis but declined the fix has saved nothing.
"""

import pytest
from fastapi.testclient import TestClient

from backend import auth, main
from backend.agents import remediation_playbook as playbook
from backend.agents.remediation_plan import (
    PLAN_STORE,
    STATUS_APPROVED,
    STATUS_EXECUTED,
    STATUS_PARTIAL,
    STATUS_PROPOSED,
    STATUS_REJECTED,
    STEP_DONE,
    STEP_SKIPPED,
    gate_enabled,
    requires_review,
)
from backend.agents.remediation_playbook import READ, WRITE
from backend.simulator.engine import SIMULATOR

GTM_ACTION = "Audit GTM Tag Fire-Once Rule"
OUTAGE_ACTION = "Pause Campaign Ad Budget"


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def admin():
    return {"Authorization": f"Bearer {auth.issue_token(auth.USERS['admin@anomai.io'])}"}


@pytest.fixture(autouse=True)
def clean_state():
    """PLAN_STORE and SIMULATOR are both process-wide singletons."""
    PLAN_STORE.clear()
    SIMULATOR.reset_baseline()
    SIMULATOR.execution_mode = "hybrid"
    SIMULATOR.burn_threshold = 500.0
    yield
    PLAN_STORE.clear()
    SIMULATOR.reset_baseline()
    SIMULATOR.execution_mode = "hybrid"
    SIMULATOR.burn_threshold = 500.0


def _propose(**kwargs):
    defaults = dict(
        record_id="REC_1",
        action=GTM_ACTION,
        category=playbook.CATEGORY_GTM_LOOP,
        financial_risk_usd=500.0,
    )
    defaults.update(kwargs)
    return PLAN_STORE.propose(**defaults)


def _writes(plan):
    return [s for s in plan["steps"] if s["effect"] == WRITE]


def _reads(plan):
    return [s for s in plan["steps"] if s["effect"] == READ]


# --- The playbooks ---------------------------------------------------------


@pytest.mark.parametrize("category", sorted(playbook.PLAYBOOKS))
def test_every_write_step_requires_approval_and_every_read_step_does_not(category):
    for step in playbook.PLAYBOOKS[category]:
        assert step["requires_approval"] is (step["effect"] == WRITE), (
            f"{category} step {step['ordinal']} is a {step['effect']} but "
            f"requires_approval={step['requires_approval']}"
        )


@pytest.mark.parametrize("category", sorted(playbook.PLAYBOOKS))
def test_every_step_is_ordered_and_named(category):
    steps = playbook.PLAYBOOKS[category]
    assert [s["ordinal"] for s in steps] == list(range(1, len(steps) + 1))
    for step in steps:
        assert step["title"] and step["system"] and step["detail"]


@pytest.mark.parametrize("category", sorted(playbook.PLAYBOOKS))
def test_every_write_step_says_how_to_undo_it(category):
    """A reviewer's first question about a mutating step is whether it can be
    taken back. A WRITE with no rollback is a step nobody can safely tick."""
    for step in playbook.PLAYBOOKS[category]:
        if step["effect"] == WRITE:
            assert step["rollback"], f"{category} step {step['ordinal']} has no rollback"
            assert step["reversible"] is True


def test_the_gtm_playbook_reads_before_it_publishes():
    """The container is inspected and the duplication multiple established
    before anything is changed -- the correction is sized from evidence."""
    steps = playbook.steps_for(playbook.CATEGORY_GTM_LOOP)
    first_write = next(s["ordinal"] for s in steps if s["effect"] == WRITE)
    assert all(s["effect"] == READ for s in steps if s["ordinal"] < first_write)
    assert steps[-1]["effect"] == READ, "the plan should end by verifying the fix"


def test_an_unknown_category_falls_back_on_the_action_string():
    steps = playbook.steps_for(None, GTM_ACTION)
    assert steps == playbook.steps_for(playbook.CATEGORY_GTM_LOOP)


def test_an_unrecognisable_diagnostic_falls_back_to_a_read_only_plan():
    """Falling back to a playbook that changes something would mean an
    unrecognised diagnostic could propose a live mutation."""
    steps = playbook.steps_for("SOMETHING_NEW", "do the needful")
    assert steps, "fallback produced no steps at all"
    assert all(s["effect"] == READ for s in steps)


def test_steps_are_copies_so_a_caller_cannot_edit_the_catalogue():
    steps = playbook.steps_for(playbook.CATEGORY_GTM_LOOP)
    steps[0]["requires_approval"] = True

    assert playbook.PLAYBOOKS[playbook.CATEGORY_GTM_LOOP][0]["requires_approval"] is False


# --- Which mode reviews ----------------------------------------------------


@pytest.mark.parametrize("risk", [0.0, 499.0, 500.0, 100_000.0])
def test_autopilot_never_reviews(risk):
    assert requires_review("autopilot", risk, 500.0) is False


@pytest.mark.parametrize("risk", [0.0, 499.0, 500.0, 100_000.0])
def test_manual_always_reviews(risk):
    assert requires_review("manual", risk, 500.0) is True


def test_hybrid_reviews_only_above_the_burn_threshold():
    assert requires_review("hybrid", 499.0, 500.0) is False
    assert requires_review("hybrid", 500.0, 500.0) is True
    assert requires_review("hybrid", 12_000.0, 500.0) is True


def test_an_unknown_mode_is_treated_as_hybrid():
    assert requires_review("", 12_000.0, 500.0) is True
    assert requires_review("", 10.0, 500.0) is False


# --- Proposing -------------------------------------------------------------


def test_a_proposed_plan_pre_approves_reads_and_nothing_else():
    plan = _propose()

    assert plan["status"] == STATUS_PROPOSED
    assert all(s["approved"] for s in _reads(plan))
    assert not any(s["approved"] for s in _writes(plan))


def test_a_proposed_plan_has_banked_nothing():
    plan = _propose(financial_risk_usd=24_500.0)

    assert plan["mitigated_risk_usd"] == 0.0
    assert all(s["executed_at"] is None for s in plan["steps"])


def test_approving_a_write_step_moves_the_plan_to_approved():
    plan = _propose()
    first_write = _writes(plan)[0]

    plan = PLAN_STORE.approve_steps(plan["plan_id"], [first_write["step_id"]])

    assert plan["status"] == STATUS_APPROVED


def test_approving_an_unknown_step_is_an_error_not_a_silent_no_op():
    plan = _propose()

    with pytest.raises(ValueError):
        PLAN_STORE.approve_steps(plan["plan_id"], ["PLAN_bogus_S99"])


def test_revoking_the_last_write_returns_the_plan_to_proposed():
    plan = _propose()
    write_ids = [s["step_id"] for s in _writes(plan)]
    PLAN_STORE.approve_steps(plan["plan_id"], write_ids)

    plan = PLAN_STORE.revoke_steps(plan["plan_id"], write_ids)

    assert plan["status"] == STATUS_PROPOSED
    assert not any(s["approved"] for s in _writes(plan))


def test_a_read_step_cannot_be_revoked():
    """Read steps change nothing, so there is no permission to withdraw."""
    plan = _propose()
    read_ids = [s["step_id"] for s in _reads(plan)]

    plan = PLAN_STORE.revoke_steps(plan["plan_id"], read_ids)

    assert all(s["approved"] for s in _reads(plan))


# --- Executing -------------------------------------------------------------


def test_an_unapproved_write_step_is_skipped_never_run():
    """The invariant the whole module exists for."""
    plan = _propose()

    plan = PLAN_STORE.execute(plan["plan_id"])

    for step in _writes(plan):
        assert step["status"] == STEP_SKIPPED
        assert step["executed_at"] is None
    assert all(s["status"] == STEP_DONE for s in _reads(plan))
    assert plan["status"] == STATUS_PARTIAL


def test_a_partly_approved_plan_banks_nothing():
    plan = _propose(financial_risk_usd=24_500.0)
    PLAN_STORE.approve_steps(plan["plan_id"], [_writes(plan)[0]["step_id"]])

    plan = PLAN_STORE.execute(plan["plan_id"])

    assert plan["status"] == STATUS_PARTIAL
    assert plan["mitigated_risk_usd"] == 0.0, "a half-applied fix claimed the full saving"
    assert plan["skipped_write_count"] == len(_writes(plan)) - 1


def test_a_fully_approved_plan_runs_every_step_and_banks_the_risk():
    plan = _propose(financial_risk_usd=24_500.0)
    PLAN_STORE.approve_steps(plan["plan_id"], [s["step_id"] for s in _writes(plan)])

    plan = PLAN_STORE.execute(plan["plan_id"])

    assert plan["status"] == STATUS_EXECUTED
    assert plan["skipped_write_count"] == 0
    assert plan["mitigated_risk_usd"] == 24_500.0
    assert all(s["status"] == STEP_DONE for s in plan["steps"])


def test_a_plan_cannot_be_executed_twice():
    plan = _propose()
    PLAN_STORE.execute(plan["plan_id"])

    with pytest.raises(ValueError):
        PLAN_STORE.execute(plan["plan_id"])


def test_a_rejected_plan_skips_everything_and_cannot_then_run():
    plan = _propose()

    plan = PLAN_STORE.reject(plan["plan_id"], reason="not during the sale")

    assert plan["status"] == STATUS_REJECTED
    assert all(s["status"] == STEP_SKIPPED for s in plan["steps"])
    with pytest.raises(ValueError):
        PLAN_STORE.execute(plan["plan_id"])


def test_every_playbook_that_mutates_maps_to_a_real_simulator_action_code():
    """A completed plan has to reach the simulator as a code it recognises, or
    the mitigation silently lands on the custom-policy branch and never shows."""
    recognised = {"PAUSE_BUDGET", "ENABLE_BOT_SHIELD", "AUDIT_GTM_PIXEL", "LOWER_BIDS"}

    for category, steps in playbook.PLAYBOOKS.items():
        code = playbook.action_code_for(category)
        if any(s["effect"] == WRITE for s in steps):
            assert code in recognised, f"{category} maps to {code!r}"
        else:
            assert code is None, f"{category} has no write steps but maps to {code!r}"


# --- Over HTTP -------------------------------------------------------------


PLAN_ROUTES = [
    ("POST", "/api/remediation/plans", {"record_id": "R", "action": GTM_ACTION}),
    ("GET", "/api/remediation/plans", None),
    ("GET", "/api/remediation/plans/PLAN_X", None),
    ("POST", "/api/remediation/plans/PLAN_X/approve", {"step_ids": []}),
    ("POST", "/api/remediation/plans/PLAN_X/revoke", {"step_ids": []}),
    ("POST", "/api/remediation/plans/PLAN_X/reject", {}),
    ("POST", "/api/remediation/plans/PLAN_X/execute", {}),
]


@pytest.mark.parametrize("method,path,body", PLAN_ROUTES)
def test_plan_routes_reject_anonymous_requests(client, method, path, body):
    res = client.get(path) if method == "GET" else client.post(path, json=body)
    assert res.status_code == 401, f"{path} served an unauthenticated caller"


def test_propose_returns_reviewable_steps_over_http(client, admin):
    res = client.post("/api/remediation/plans", json={
        "record_id": "CMP_0001",
        "action": GTM_ACTION,
        "category": playbook.CATEGORY_GTM_LOOP,
        "financial_risk_usd": 500.0,
    }, headers=admin)

    assert res.status_code == 200
    body = res.json()
    assert body["plan"]["status"] == STATUS_PROPOSED
    assert body["summary"]["awaiting_approval"] > 0
    assert body["summary"]["approved"] == body["summary"]["read_only"]
    assert body["would_require_review"] is True


def test_approving_steps_reduces_what_is_awaiting_approval(client, admin):
    plan = _propose()
    step_id = _writes(plan)[0]["step_id"]
    before = client.get(f"/api/remediation/plans/{plan['plan_id']}", headers=admin).json()

    res = client.post(f"/api/remediation/plans/{plan['plan_id']}/approve",
                      json={"step_ids": [step_id]}, headers=admin)

    assert res.status_code == 200
    assert res.json()["summary"]["awaiting_approval"] == before["summary"]["awaiting_approval"] - 1


def test_approving_a_step_from_another_plan_is_a_400(client, admin):
    plan = _propose()

    res = client.post(f"/api/remediation/plans/{plan['plan_id']}/approve",
                      json={"step_ids": ["PLAN_OTHER_S1"]}, headers=admin)

    assert res.status_code == 400


def test_an_unknown_plan_is_a_404(client, admin):
    res = client.get("/api/remediation/plans/PLAN_NOPE", headers=admin)
    assert res.status_code == 404


def test_executing_an_unapproved_plan_leaves_the_simulator_alone(client, admin):
    """The plan runs its read-only steps and reports partial. Because the fix
    never ran, the simulator must not show a remediation."""
    client.post("/api/mock/inject", json={"scenario": "PIXEL_LOOP"}, headers=admin)
    plan = _propose()

    res = client.post(f"/api/remediation/plans/{plan['plan_id']}/execute", headers=admin)

    assert res.status_code == 200
    assert res.json()["plan"]["status"] == STATUS_PARTIAL
    assert SIMULATOR.active_remediation == "NONE"
    assert SIMULATOR.active_anomaly == "PIXEL_LOOP", "the incident was cleared without a fix"


def test_executing_a_fully_approved_plan_remediates_the_simulator(client, admin):
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)
    plan = _propose(action=OUTAGE_ACTION, category=playbook.CATEGORY_OUTAGE)
    client.post(f"/api/remediation/plans/{plan['plan_id']}/approve",
                json={"step_ids": [s["step_id"] for s in _writes(plan)]}, headers=admin)

    res = client.post(f"/api/remediation/plans/{plan['plan_id']}/execute", headers=admin)

    body = res.json()
    assert body["plan"]["status"] == STATUS_EXECUTED
    assert body["sim_state"]["active_remediation"] != "NONE"
    assert SIMULATOR.active_anomaly == "NONE"


def test_reset_clears_staged_plans(client, admin):
    _propose()

    client.post("/api/mock/reset", headers=admin)

    assert PLAN_STORE.list() == []


# --- The gate on /api/execute_action ---------------------------------------


def test_the_gate_is_off_by_default():
    assert gate_enabled() is False


def test_with_the_gate_off_execute_action_still_dispatches_immediately(client, admin):
    """The existing one-click path is unchanged until a deployment opts in --
    including in manual mode, which is what it did before this feature."""
    SIMULATOR.execution_mode = "manual"
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)

    res = client.post("/api/execute_action",
                      json={"id": "CMP_0001", "action": OUTAGE_ACTION}, headers=admin)

    assert res.status_code == 200
    assert res.json()["status"] == "success"
    assert PLAN_STORE.list() == []
    # It dispatched: the incident is cleared. Note that active_remediation stays
    # "NONE" here -- a pre-existing quirk, not a consequence of this feature.
    # /api/execute_action forwards the human-readable label the dashboard sends
    # ("Pause Campaign Ad Budget"), and SIMULATOR.remediate only recognises the
    # four action CODES, so this path always lands on its custom-policy branch.
    assert SIMULATOR.active_anomaly == "NONE"


def test_with_the_gate_on_manual_mode_stages_instead_of_dispatching(client, admin, monkeypatch):
    monkeypatch.setenv("REMEDIATION_PLAN_GATE_ENABLED", "true")
    SIMULATOR.execution_mode = "manual"
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)

    res = client.post("/api/execute_action",
                      json={"id": "CMP_0001", "action": OUTAGE_ACTION}, headers=admin)

    assert res.status_code == 202
    body = res.json()
    assert body["status"] == "staged"
    assert body["summary"]["awaiting_approval"] > 0
    assert SIMULATOR.active_remediation == "NONE", "manual mode dispatched anyway"
    assert len(PLAN_STORE.list()) == 1


def test_with_the_gate_on_autopilot_still_dispatches(client, admin, monkeypatch):
    monkeypatch.setenv("REMEDIATION_PLAN_GATE_ENABLED", "true")
    SIMULATOR.execution_mode = "autopilot"
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)

    res = client.post("/api/execute_action",
                      json={"id": "CMP_0001", "action": OUTAGE_ACTION,
                            "financial_risk_usd": 90_000.0}, headers=admin)

    assert res.status_code == 200
    assert PLAN_STORE.list() == []


def test_with_the_gate_on_hybrid_stages_only_above_the_burn_threshold(client, admin, monkeypatch):
    monkeypatch.setenv("REMEDIATION_PLAN_GATE_ENABLED", "true")
    SIMULATOR.execution_mode = "hybrid"

    routine = client.post("/api/execute_action",
                          json={"id": "CMP_0001", "action": OUTAGE_ACTION,
                                "financial_risk_usd": 120.0}, headers=admin)
    critical = client.post("/api/execute_action",
                           json={"id": "CMP_0002", "action": OUTAGE_ACTION,
                                 "financial_risk_usd": 24_500.0}, headers=admin)

    assert routine.status_code == 200, "a routine leak should not need a human"
    assert critical.status_code == 202, "a critical outage dispatched unattended"
    assert len(PLAN_STORE.list()) == 1


def test_a_staged_action_is_recorded_in_the_audit_log(client, admin, monkeypatch):
    monkeypatch.setenv("REMEDIATION_PLAN_GATE_ENABLED", "true")
    SIMULATOR.execution_mode = "manual"
    main.AUDIT_LOG.clear()

    client.post("/api/execute_action",
                json={"id": "CMP_0001", "action": OUTAGE_ACTION}, headers=admin)

    assert main.AUDIT_LOG[-1]["status"] == "Staged for approval"
