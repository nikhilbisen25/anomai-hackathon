"""Every scenario the UI can inject must actually produce an anomaly.

The bug this suite exists for: the dashboard offers six injectable scenarios,
`inject_anomaly()` accepts any string without validation, and `step()` had
branches for only four of them. Injecting PAYMENT_DECLINE or LATENCY_SPIKE set
`active_anomaly` on the simulator -- so the banner claimed an incident was live
-- while every tick fell through to the healthy branch and drew normal
conversions from the CSV stream. The tick even reported `active_anomaly: NONE`,
so the history contradicted the banner.

INJECTABLE_SCENARIOS is the contract. If a new scenario button is added to the
frontend without a matching branch in the engine, the structural test below
fails rather than the demo silently showing healthy data under a red banner.
"""

import pytest

from backend.simulator.engine import CampaignSimulator

# Every scenario string the frontend can POST to /api/mock/inject.
#   Dashboard.tsx      -> 500_OUTAGE, BOT_FLOOD, PIXEL_LOOP, PAYMENT_DECLINE, LATENCY_SPIKE
#   SimulatorView.tsx  -> 500_OUTAGE, BOT_FLOOD, PIXEL_LOOP, CPA_SPIKE
INJECTABLE_SCENARIOS = [
    "500_OUTAGE",
    "BOT_FLOOD",
    "PIXEL_LOOP",
    "CPA_SPIKE",
    "PAYMENT_DECLINE",
    "LATENCY_SPIKE",
]

# Scenarios whose defining symptom is that conversions stop. A payment
# processor refusing cards and a checkout returning 500 both mean the shopper
# cannot buy, so a tick that reports healthy conversions is wrong by definition.
CONVERSION_KILLING = ["500_OUTAGE", "PAYMENT_DECLINE"]


def _sim():
    sim = CampaignSimulator()
    for _ in range(3):
        sim.step()
    return sim


def _inject_and_tick(scenario, ticks=6):
    """Inject, then collect the ticks the graph would draw."""
    sim = _sim()
    sim.inject_anomaly(scenario)  # performs one step of its own
    out = [sim.history[-1]]       # history appends, so newest is last
    for _ in range(ticks - 1):
        sim.step()
        out.append(sim.history[-1])
    return sim, out


# ------------------------------------------------------------- the contract


@pytest.mark.parametrize("scenario", INJECTABLE_SCENARIOS)
def test_injected_scenario_flags_every_tick_as_anomalous(scenario):
    _, ticks = _inject_and_tick(scenario)
    assert all(t["is_anomaly"] for t in ticks), (
        f"{scenario} produced healthy ticks: the graph draws a normal line "
        f"while the banner says an incident is live"
    )


@pytest.mark.parametrize("scenario", INJECTABLE_SCENARIOS)
def test_tick_reports_the_scenario_that_was_injected(scenario):
    """History must agree with the banner about which incident is live."""
    _, ticks = _inject_and_tick(scenario)
    for t in ticks:
        assert t["active_anomaly"] == scenario, (
            f"injected {scenario} but the tick reported {t['active_anomaly']}"
        )


@pytest.mark.parametrize("scenario", INJECTABLE_SCENARIOS)
def test_injected_scenario_scores_above_the_noise_floor(scenario):
    """A healthy tick scores 0.02-0.06. An incident must be far above that."""
    _, ticks = _inject_and_tick(scenario)
    for t in ticks:
        assert t["anomaly_score"] > 0.5, f"{scenario} scored {t['anomaly_score']}"


@pytest.mark.parametrize("scenario", CONVERSION_KILLING)
def test_conversions_collapse_when_customers_cannot_pay(scenario):
    """The symptom the operator is looking at on the chart."""
    _, ticks = _inject_and_tick(scenario)
    healthy_baseline = 8  # the CSV stream runs well above this
    for t in ticks:
        assert t["conversions"] < healthy_baseline, (
            f"{scenario} reported {t['conversions']} conversions -- customers "
            f"cannot complete payment, so this must collapse"
        )
        assert t["revenue"] < 200.0, f"{scenario} reported revenue {t['revenue']}"


@pytest.mark.parametrize("scenario", INJECTABLE_SCENARIOS)
def test_spend_continues_during_every_incident(scenario):
    """The whole thesis: the outage does not stop the spend."""
    _, ticks = _inject_and_tick(scenario)
    assert all(t["spend"] > 0 for t in ticks), (
        f"{scenario} reported zero spend; the incident would be self-limiting"
    )


# ------------------------------------------- the four that already worked


@pytest.mark.parametrize(
    "scenario,http,convs",
    [
        ("500_OUTAGE", 500, 0),
        ("BOT_FLOOD", 200, None),
        ("PIXEL_LOOP", 200, None),
        ("CPA_SPIKE", 200, 1),
    ],
)
def test_preexisting_scenarios_are_unchanged(scenario, http, convs):
    """Pins the four branches that already worked, so the fix cannot move them."""
    _, ticks = _inject_and_tick(scenario, ticks=4)
    for t in ticks:
        assert t["http_status"] == http
        if convs is not None:
            assert t["conversions"] == convs


def test_500_outage_still_reports_zero_conversions_and_no_revenue():
    _, ticks = _inject_and_tick("500_OUTAGE", ticks=4)
    for t in ticks:
        assert t["conversions"] == 0
        assert t["revenue"] == 0.0
        assert t["cvr"] == 0.0


# ------------------------------------------------ the two that were missing


def test_payment_decline_reports_402_and_suppressed_conversions():
    """402 is the processor refusing the card, not the site being down."""
    _, ticks = _inject_and_tick("PAYMENT_DECLINE", ticks=8)
    assert all(t["http_status"] == 402 for t in ticks)
    # A 71% decline rate means a minority of cards still clear -- so this is a
    # collapse, not a hard zero. A hard zero would also contradict the
    # storefront, which models the same incident at ~7% of healthy throughput.
    assert all(t["conversions"] <= 2 for t in ticks)
    assert any(t["conversions"] == 0 for t in ticks), "most ticks should be zero"
    # Clicks keep arriving and keep costing money.
    assert all(t["clicks"] > 10 for t in ticks)
    assert all(t["cpa"] > 50 for t in ticks), "cost per acquisition must blow out"


def test_latency_spike_reports_slow_but_healthy_responses():
    """200s, not errors -- the site works, it is just too slow to use."""
    _, ticks = _inject_and_tick("LATENCY_SPIKE", ticks=8)
    assert all(t["http_status"] == 200 for t in ticks)
    assert all(t["latency_ms"] > 5000 for t in ticks), "the defining symptom"
    assert all(t["conversions"] <= 3 for t in ticks)
    # Traffic falls away because people leave before the page paints.
    assert all(t["bounce_rate"] > 0.7 for t in ticks)


# --------------------------------------------------------------- diagnostics


@pytest.mark.parametrize("scenario", INJECTABLE_SCENARIOS)
def test_every_scenario_produces_a_diagnostic_for_the_alerts_panel(scenario):
    """Without this the incident never reaches the Alerts tab or remediation."""
    sim, _ = _inject_and_tick(scenario)
    assert sim.latest_diagnostic is not None, f"{scenario} produced no diagnostic"
    diag = sim.latest_diagnostic
    assert diag.get("root_cause"), f"{scenario} diagnostic has no root cause"
    assert diag.get("recommended_action_code"), f"{scenario} diagnostic has no action code"
    assert float(diag.get("financial_risk_usd", 0)) > 0


@pytest.mark.parametrize("scenario", INJECTABLE_SCENARIOS)
def test_pipeline_status_reflects_the_incident(scenario):
    sim, _ = _inject_and_tick(scenario)
    assert sim.pipeline_status == "ANOMALY_CONFIRMED"


def test_reset_clears_an_injected_scenario():
    sim, _ = _inject_and_tick("PAYMENT_DECLINE")
    sim.reset_baseline()
    assert sim.active_anomaly == "NONE"
    sim.step()
    assert sim.history[-1]["is_anomaly"] is False
