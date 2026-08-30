"""HTTP round-trip coverage for the simulator's /api/mock/* endpoints.

Every other test in this suite calls handlers as plain functions, which never
exercises routing, the auth dependency, body validation, or the JSON that
actually reaches the browser. These endpoints are the ones the demo runs on --
the dashboard and the storefront both read /api/mock/state and so cannot
disagree -- which makes them the ones worth driving over HTTP.

Several tests here pin behaviour that is questionable rather than correct:
unvalidated scenario strings, a silently ignored action code, and a simulator
any authenticated user can mutate. Each is called out where it appears. They
record what the code does today, so a deliberate change shows up as a failure.
"""

from typing import Any, Dict, List, Tuple

import pytest
from fastapi.testclient import TestClient

from backend import auth, main
from backend.simulator.engine import SIMULATOR

# (method, path, body) for every mock route, including the two aliases that
# share a single handler.
MOCK_ROUTES: List[Tuple[str, str, Dict[str, Any]]] = [
    ("GET", "/api/mock/state", {}),
    ("POST", "/api/mock/inject", {"scenario": "500_OUTAGE"}),
    ("POST", "/api/mock/reset", {}),
    ("POST", "/api/mock/remediate", {"action_code": "PAUSE_BUDGET"}),
    ("POST", "/api/mock/purchase", {}),
    ("POST", "/api/mock/checkout", {}),
    ("POST", "/api/mock/burst", {}),
    ("POST", "/api/mock/toggle_auto", {"enabled": True}),
]

CHECKOUT_ALIASES = ["/api/mock/purchase", "/api/mock/checkout"]


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as test_client:
        yield test_client


def _headers(email: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {auth.issue_token(auth.USERS[email])}"}


@pytest.fixture
def admin() -> Dict[str, str]:
    return _headers("admin@anomai.io")


@pytest.fixture(autouse=True)
def reset_simulator():
    """SIMULATOR is a process-wide singleton shared by every request and every
    test, so an injected anomaly would otherwise leak into the next test."""
    SIMULATOR.reset_baseline()
    yield
    SIMULATOR.reset_baseline()


def _call(client: TestClient, method: str, path: str, body: Dict[str, Any], headers=None):
    if method == "GET":
        return client.get(path, headers=headers)
    return client.post(path, json=body, headers=headers)


# --- Authentication --------------------------------------------------------


@pytest.mark.parametrize("method,path,body", MOCK_ROUTES)
def test_mock_endpoints_reject_anonymous_requests(client, method, path, body):
    res = _call(client, method, path, body)
    assert res.status_code == 401, f"{path} served an unauthenticated caller"


@pytest.mark.parametrize("method,path,body", MOCK_ROUTES)
def test_mock_endpoints_reject_a_forged_token(client, method, path, body):
    forged = {"Authorization": "Bearer not.a.real.token"}
    res = _call(client, method, path, body, headers=forged)
    assert res.status_code == 401, f"{path} accepted a forged token"


# --- /api/mock/state -------------------------------------------------------


def test_state_returns_the_payload_the_dashboard_renders(client, admin):
    res = client.get("/api/mock/state", headers=admin)
    assert res.status_code == 200

    body = res.json()
    # The keys the dashboard and the storefront actually read.
    for key in ["active_anomaly", "active_remediation", "active_brand", "kpis",
                "history", "latest_tick", "auto_remediate_enabled", "pipeline_status"]:
        assert key in body, f"/api/mock/state stopped returning {key}"
    assert body["active_anomaly"] == "NONE"
    assert isinstance(body["history"], list) and body["history"]


def test_state_advances_the_simulation(client, admin):
    before = SIMULATOR.tick_counter

    client.get("/api/mock/state", headers=admin)
    client.get("/api/mock/state", headers=admin)

    assert SIMULATOR.tick_counter == before + 2, "polling state did not step the simulator"


# --- /api/mock/inject ------------------------------------------------------


def test_inject_sets_the_active_anomaly(client, admin):
    res = client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)

    assert res.status_code == 200
    assert res.json()["active_anomaly"] == "500_OUTAGE"
    assert SIMULATOR.active_anomaly == "500_OUTAGE"


def test_inject_clears_a_remediation_that_is_still_standing(client, admin):
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)
    client.post("/api/mock/remediate", json={"action_code": "PAUSE_BUDGET"}, headers=admin)
    assert SIMULATOR.active_remediation != "NONE"

    res = client.post("/api/mock/inject", json={"scenario": "BOT_FLOOD"}, headers=admin)

    assert res.json()["active_remediation"] == "NONE", (
        "a new incident inherited the previous incident's remediation"
    )


def test_inject_defaults_to_no_anomaly_when_the_body_is_empty(client, admin):
    res = client.post("/api/mock/inject", json={}, headers=admin)

    assert res.status_code == 200
    assert res.json()["active_anomaly"] == "NONE"


def test_inject_with_no_body_at_all_is_a_validation_error(client, admin):
    res = client.post("/api/mock/inject", headers=admin)

    assert res.status_code == 422


# CURRENT BEHAVIOUR, not an endorsement: `scenario` is a free-form string
# written straight into shared process state and echoed to every connected
# client. The storefront renders an unknown key as a generic warning incident.
def test_inject_accepts_an_unrecognised_scenario_verbatim(client, admin):
    res = client.post("/api/mock/inject", json={"scenario": "NOT_A_REAL_SCENARIO"}, headers=admin)

    assert res.status_code == 200
    assert res.json()["active_anomaly"] == "NOT_A_REAL_SCENARIO"


# --- /api/mock/reset -------------------------------------------------------


def test_reset_clears_the_anomaly_and_the_audit_trail(client, admin):
    client.post("/api/mock/inject", json={"scenario": "BOT_FLOOD"}, headers=admin)
    main.ACTIONS_TAKEN["stale"] = "entry"
    main.AUDIT_LOG.append({"stale": "entry"})

    res = client.post("/api/mock/reset", headers=admin)

    assert res.status_code == 200
    assert res.json()["active_anomaly"] == "NONE"
    assert SIMULATOR.active_anomaly == "NONE"
    assert main.ACTIONS_TAKEN == {}, "reset left action state behind"
    assert main.AUDIT_LOG == [], "reset left the audit log behind"


# --- /api/mock/remediate ---------------------------------------------------


def test_remediate_clears_the_anomaly_and_credits_mitigated_spend(client, admin):
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)
    before = SIMULATOR.total_mitigated_usd

    res = client.post("/api/mock/remediate", json={"action_code": "PAUSE_BUDGET"}, headers=admin)

    body = res.json()
    assert res.status_code == 200
    assert body["active_anomaly"] == "NONE"
    assert body["active_remediation"] == "BUDGET_PAUSED"
    assert SIMULATOR.total_mitigated_usd > before, "remediation credited no mitigated spend"


# CURRENT BEHAVIOUR: an action code the simulator does not recognise still
# returns 200 and still clears the incident, it just applies no remediation.
# A caller cannot tell "applied" from "ignored".
def test_remediate_with_an_unknown_action_code_reports_success(client, admin):
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)

    res = client.post("/api/mock/remediate", json={"action_code": "NOT_A_REAL_ACTION"}, headers=admin)

    assert res.status_code == 200
    assert res.json()["active_remediation"] == "NONE"


# --- /api/mock/purchase and /api/mock/checkout -----------------------------


@pytest.mark.parametrize("path", CHECKOUT_ALIASES)
def test_checkout_succeeds_when_the_store_is_healthy(client, admin, path):
    res = client.post(path, headers=admin)

    assert res.status_code == 200
    result = res.json()["checkout_result"]
    assert result["success"] is True
    assert result["status_code"] == 200
    assert result["order_value"] > 0


@pytest.mark.parametrize("path", CHECKOUT_ALIASES)
def test_checkout_fails_with_a_500_during_an_outage(client, admin, path):
    """The whole point of the demo: the shopper hits the incident the dashboard
    is showing. If these two disagree, the storefront is lying."""
    client.post("/api/mock/inject", json={"scenario": "500_OUTAGE"}, headers=admin)

    res = client.post(path, headers=admin)

    assert res.status_code == 200, "the API call succeeds; the checkout inside it is what fails"
    result = res.json()["checkout_result"]
    assert result["success"] is False
    assert result["status_code"] == 500


# --- /api/mock/burst -------------------------------------------------------


def test_burst_advances_the_requested_number_of_ticks(client, admin):
    before = SIMULATOR.tick_counter

    res = client.post("/api/mock/burst?count=5", headers=admin)

    assert res.status_code == 200
    assert SIMULATOR.tick_counter == before + 5


def test_burst_defaults_to_twenty_five_ticks(client, admin):
    before = SIMULATOR.tick_counter

    client.post("/api/mock/burst", headers=admin)

    assert SIMULATOR.tick_counter == before + 25


# CURRENT BEHAVIOUR: `count` is an unbounded int with no floor and no ceiling.
# A negative count is accepted and quietly does nothing.
def test_burst_with_a_negative_count_advances_nothing(client, admin):
    before = SIMULATOR.tick_counter

    res = client.post("/api/mock/burst?count=-5", headers=admin)

    assert res.status_code == 200
    assert SIMULATOR.tick_counter == before


def test_burst_rejects_a_non_numeric_count(client, admin):
    res = client.post("/api/mock/burst?count=lots", headers=admin)

    assert res.status_code == 422


# --- /api/mock/toggle_auto -------------------------------------------------


@pytest.mark.parametrize("enabled", [True, False])
def test_toggle_auto_sets_the_flag_explicitly(client, admin, enabled):
    res = client.post("/api/mock/toggle_auto", json={"enabled": enabled}, headers=admin)

    assert res.status_code == 200
    assert res.json()["auto_remediate_enabled"] is enabled
    assert SIMULATOR.auto_remediate_enabled is enabled


def test_toggle_auto_without_a_value_flips_the_flag(client, admin):
    client.post("/api/mock/toggle_auto", json={"enabled": False}, headers=admin)

    res = client.post("/api/mock/toggle_auto", json={}, headers=admin)

    assert res.json()["auto_remediate_enabled"] is True


# --- Tenancy ---------------------------------------------------------------


# CURRENT BEHAVIOUR, and the gap most worth closing: /api/switch_account checks
# the caller's brand scope before touching the simulator, precisely because it
# is shared process state. The mock endpoints do not. Any authenticated user of
# any brand can inject an incident into the stream every other brand is
# watching. This records that; it does not assert it is correct.
def test_any_authenticated_marketer_can_mutate_the_shared_simulator(client):
    spotify = _headers("spotify@anomai.io")

    res = client.post("/api/mock/inject", json={"scenario": "BOT_FLOOD"}, headers=spotify)

    assert res.status_code == 200
    assert SIMULATOR.active_anomaly == "BOT_FLOOD"
    assert SIMULATOR.active_brand == "Nike", (
        "the anomaly landed on whichever brand the shared simulator was already showing"
    )
