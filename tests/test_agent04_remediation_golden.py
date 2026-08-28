"""Golden-output tests for Agent_04, the Autonomous Remediation agent.

Captures the full observable behaviour of
`backend.agents.orchestrator.AutonomousRemediationAgent.execute` against three
fixture inputs: both the returned receipt list AND the mutated AgentNode
(status, timestamps, payloads, logs, insights), since Agent_05 consumes the
receipts and run_pipeline serialises the node.

Goldens are committed and only rewritten under an explicit UPDATE_GOLDEN=1.

    Regenerate (review the diff before committing):
        UPDATE_GOLDEN=1 pytest tests/test_agent04_remediation_golden.py
"""

import json
import sys
from pathlib import Path

import pytest

from golden_utils import assert_matches_golden as _assert_matches_golden
from golden_utils import canonical

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "agent04"
GOLDEN_DIR = Path(__file__).parent / "golden" / "agent04"

FIXTURES = [
    "01_auto_execute_dispatch",
    "02_staged_for_manual_approval",
    "03_no_diagnostics_to_action",
]


def load_fixture(name):
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


def run_remediation(payload):
    """Invoke the agent and capture everything a caller can observe."""
    from backend.agents.orchestrator import AutonomousRemediationAgent

    agent = AutonomousRemediationAgent()
    returned = agent.execute(
        diagnostics=payload["diagnostics"],
        auto_execute=payload["auto_execute"],
    )
    return canonical({"returned_receipts": returned, "node": agent.node.to_dict()})


def assert_matches_golden(name, actual):
    _assert_matches_golden(GOLDEN_DIR, name, actual)


IMPLEMENTATIONS = ["legacy", "adk"]


@pytest.fixture
def use_implementation(monkeypatch):
    """Select which implementation the agent dispatches to."""

    def _select(impl):
        if impl == "adk":
            monkeypatch.setenv("ADK_REMEDIATION_ENABLED", "true")
        else:
            monkeypatch.delenv("ADK_REMEDIATION_ENABLED", raising=False)

    return _select


@pytest.mark.parametrize("fixture_name", FIXTURES)
@pytest.mark.parametrize("impl", IMPLEMENTATIONS)
def test_matches_golden(impl, fixture_name, frozen_clock, use_implementation):
    """Both implementations must reproduce the SAME golden.

    The goldens were generated from the legacy path before the ADK agent
    existed and have not been regenerated since; the ADK path has to meet them
    as they stand.
    """
    use_implementation(impl)
    actual = run_remediation(load_fixture(fixture_name))
    assert_matches_golden(fixture_name, actual)


@pytest.mark.parametrize("fixture_name", FIXTURES)
def test_legacy_and_adk_are_equivalent(fixture_name, frozen_clock, use_implementation):
    """Direct equivalence, independent of the golden files."""
    from golden_utils import structural_diff

    use_implementation("legacy")
    legacy = run_remediation(load_fixture(fixture_name))

    use_implementation("adk")
    adk = run_remediation(load_fixture(fixture_name))

    if adk != legacy:
        pytest.fail(
            f"ADK path diverged from legacy on {fixture_name}:\n  "
            + "\n  ".join(structural_diff(adk, legacy))
        )


@pytest.mark.parametrize("fixture_name", FIXTURES)
@pytest.mark.parametrize("impl", IMPLEMENTATIONS)
def test_output_is_deterministic(impl, fixture_name, frozen_clock, use_implementation):
    """Two runs over the same input must be identical.

    Guards the golden files themselves: if this fails, the goldens are not a
    stable contract and any equivalence result built on them is meaningless.
    """
    use_implementation(impl)
    payload = load_fixture(fixture_name)
    assert run_remediation(payload) == run_remediation(payload)


@pytest.mark.parametrize("impl", IMPLEMENTATIONS)
def test_auto_execute_flag_flips_both_branches(impl, frozen_clock, use_implementation):
    """auto_execute must drive status, banked risk and message text on both paths.

    The fixtures pin each branch separately; this pins that the SAME input
    flipped between modes produces the two different outcomes, so a path that
    ignored auto_execute could not pass.
    """
    use_implementation(impl)
    payload = load_fixture("02_staged_for_manual_approval")

    staged = run_remediation(payload)
    auto = run_remediation({**payload, "auto_execute": True})

    staged_receipts = staged["returned_receipts"]
    auto_receipts = auto["returned_receipts"]

    assert {r["status"] for r in staged_receipts} == {"PENDING_USER_APPROVAL"}
    assert {r["status"] for r in auto_receipts} == {"EXECUTED_AUTOMATICALLY"}

    # Staged actions bank nothing; executed ones bank the diagnostic's risk.
    assert [r["mitigated_risk_usd"] for r in staged_receipts] == [0.0, 0.0, 0.0]
    assert [r["mitigated_risk_usd"] for r in auto_receipts] == [990.0, 500.0, 42.5]

    assert staged["node"]["output_payload"]["total_mitigated_risk_usd"] == 0.0
    assert auto["node"]["output_payload"]["total_mitigated_risk_usd"] == 1532.5


def test_flag_defaults_to_false(monkeypatch):
    """The migration must be off unless explicitly switched on."""
    from backend.agents.orchestrator import _adk_remediation_enabled

    monkeypatch.delenv("ADK_REMEDIATION_ENABLED", raising=False)
    assert _adk_remediation_enabled() is False

    for value in ["false", "0", "no", "off", "", "  ", "maybe"]:
        monkeypatch.setenv("ADK_REMEDIATION_ENABLED", value)
        assert _adk_remediation_enabled() is False, value

    for value in ["true", "TRUE", " True ", "1", "yes", "on"]:
        monkeypatch.setenv("ADK_REMEDIATION_ENABLED", value)
        assert _adk_remediation_enabled() is True, value


def test_remediation_flag_is_independent_of_other_agent_flags(monkeypatch):
    """Three migrations now share one module; pin that their flags are separate."""
    from backend.agents.orchestrator import (
        _adk_diagnostics_enabled,
        _adk_governance_enabled,
        _adk_remediation_enabled,
    )

    monkeypatch.delenv("ADK_DIAGNOSTICS_ENABLED", raising=False)
    monkeypatch.delenv("ADK_GOVERNANCE_ENABLED", raising=False)
    monkeypatch.setenv("ADK_REMEDIATION_ENABLED", "true")

    assert _adk_remediation_enabled() is True
    assert _adk_diagnostics_enabled() is False
    assert _adk_governance_enabled() is False


def test_adk_path_is_actually_exercised(frozen_clock, monkeypatch):
    """Prove the flag routes into ADK.

    Without this, an equivalence pass would be vacuous if the flag silently
    failed to dispatch and both 'paths' were in fact the legacy loop.
    """
    from backend.agents import remediation_adk

    calls = []
    real = remediation_adk.run_remediation

    def spy(request):
        calls.append(request)
        return real(request)

    monkeypatch.setattr(remediation_adk, "run_remediation", spy)

    monkeypatch.delenv("ADK_REMEDIATION_ENABLED", raising=False)
    run_remediation(load_fixture("01_auto_execute_dispatch"))
    assert calls == [], "legacy path must not touch the ADK module"

    monkeypatch.setenv("ADK_REMEDIATION_ENABLED", "true")
    run_remediation(load_fixture("01_auto_execute_dispatch"))
    assert len(calls) == 1, "flag did not dispatch into the ADK implementation"
    assert len(calls[0]["diagnostics"]) == 4
    assert calls[0]["auto_execute"] is True


def test_legacy_path_does_not_require_google_adk(frozen_clock, monkeypatch):
    """The default path must run on a deployment that has never installed ADK."""
    import builtins

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.startswith("google.adk") or name == "backend.agents.remediation_adk":
            raise ImportError(f"simulated: {name} is not installed")
        return real_import(name, *args, **kwargs)

    monkeypatch.delenv("ADK_REMEDIATION_ENABLED", raising=False)
    monkeypatch.delitem(sys.modules, "backend.agents.remediation_adk", raising=False)
    monkeypatch.setattr(builtins, "__import__", blocked)

    actual = run_remediation(load_fixture("01_auto_execute_dispatch"))
    assert_matches_golden("01_auto_execute_dispatch", actual)


def test_adk_path_works_inside_a_running_event_loop(frozen_clock, monkeypatch):
    """The real call site is an `async def` FastAPI handler."""
    import asyncio

    monkeypatch.setenv("ADK_REMEDIATION_ENABLED", "true")
    payload = load_fixture("01_auto_execute_dispatch")

    async def call_from_async_context():
        return run_remediation(payload)

    actual = asyncio.run(call_from_async_context())
    assert_matches_golden("01_auto_execute_dispatch", actual)


@pytest.mark.parametrize("missing_key", ["id", "primary_action"])
def test_malformed_diagnostic_fails_identically_on_both_paths(
    missing_key, frozen_clock, use_implementation
):
    """A diagnostic missing a required key raises KeyError, not a silent skip."""
    payload = load_fixture("01_auto_execute_dispatch")
    payload["diagnostics"][0].pop(missing_key)

    errors = {}
    for impl in IMPLEMENTATIONS:
        use_implementation(impl)
        try:
            run_remediation(payload)
        except Exception as exc:
            errors[impl] = (type(exc).__name__, str(exc))
        else:
            errors[impl] = None

    assert errors["legacy"] == (
        "KeyError",
        repr(missing_key),
    ), f"unexpected legacy behaviour: {errors['legacy']}"
    assert errors["adk"] == errors["legacy"], (
        f"failure modes diverge for missing '{missing_key}': "
        f"legacy {errors['legacy']} vs adk {errors['adk']}"
    )
