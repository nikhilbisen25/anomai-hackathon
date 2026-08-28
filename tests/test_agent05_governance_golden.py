"""Golden-output tests for Agent_05, the Audit & Governance Compliance agent.

Captures the full observable behaviour of
`backend.agents.orchestrator.AuditGovernanceAgent.execute` against three fixture
inputs: both the returned governance summary AND the mutated AgentNode (status,
timestamps, payloads, logs, insights), since run_pipeline serialises both.

Goldens are committed and only rewritten under an explicit UPDATE_GOLDEN=1.

    Regenerate (review the diff before committing):
        UPDATE_GOLDEN=1 pytest tests/test_agent05_governance_golden.py
"""

import json
import sys
from pathlib import Path

import pytest

from golden_utils import assert_matches_golden as _assert_matches_golden
from golden_utils import canonical

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "agent05"
GOLDEN_DIR = Path(__file__).parent / "golden" / "agent05"

FIXTURES = [
    "01_compliant_full_remediation",
    "02_sla_breach_and_staged_action",
    "03_empty_run_and_missing_stats",
]


def load_fixture(name):
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


def run_governance(payload):
    """Invoke the agent and capture everything a caller can observe."""
    from backend.agents.orchestrator import AuditGovernanceAgent

    agent = AuditGovernanceAgent()
    returned = agent.execute(
        ingest_stats=payload["ingest_stats"],
        ml_stats=payload["ml_stats"],
        diagnostics=payload["diagnostics"],
        action_receipts=payload["action_receipts"],
    )
    return canonical({"returned_summary": returned, "node": agent.node.to_dict()})


def assert_matches_golden(name, actual):
    _assert_matches_golden(GOLDEN_DIR, name, actual)


IMPLEMENTATIONS = ["legacy", "adk"]


@pytest.fixture
def use_implementation(monkeypatch):
    """Select which implementation the agent dispatches to."""

    def _select(impl):
        if impl == "adk":
            monkeypatch.setenv("ADK_GOVERNANCE_ENABLED", "true")
        else:
            monkeypatch.delenv("ADK_GOVERNANCE_ENABLED", raising=False)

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
    actual = run_governance(load_fixture(fixture_name))
    assert_matches_golden(fixture_name, actual)


@pytest.mark.parametrize("fixture_name", FIXTURES)
def test_legacy_and_adk_are_equivalent(fixture_name, frozen_clock, use_implementation):
    """Direct equivalence, independent of the golden files."""
    from golden_utils import structural_diff

    use_implementation("legacy")
    legacy = run_governance(load_fixture(fixture_name))

    use_implementation("adk")
    adk = run_governance(load_fixture(fixture_name))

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
    assert run_governance(payload) == run_governance(payload)


def test_flag_defaults_to_false(monkeypatch):
    """The migration must be off unless explicitly switched on."""
    from backend.agents.orchestrator import _adk_governance_enabled

    monkeypatch.delenv("ADK_GOVERNANCE_ENABLED", raising=False)
    assert _adk_governance_enabled() is False

    for value in ["false", "0", "no", "off", "", "  ", "maybe"]:
        monkeypatch.setenv("ADK_GOVERNANCE_ENABLED", value)
        assert _adk_governance_enabled() is False, value

    for value in ["true", "TRUE", " True ", "1", "yes", "on"]:
        monkeypatch.setenv("ADK_GOVERNANCE_ENABLED", value)
        assert _adk_governance_enabled() is True, value


def test_governance_flag_is_independent_of_diagnostics_flag(monkeypatch):
    """Agent_05's flag must not be entangled with Agent_03's.

    Both migrations live in the same module; this pins that enabling one does
    not enable the other.
    """
    from backend.agents.orchestrator import (
        _adk_diagnostics_enabled,
        _adk_governance_enabled,
    )

    monkeypatch.delenv("ADK_DIAGNOSTICS_ENABLED", raising=False)
    monkeypatch.setenv("ADK_GOVERNANCE_ENABLED", "true")
    assert _adk_governance_enabled() is True
    assert _adk_diagnostics_enabled() is False


def test_adk_path_is_actually_exercised(frozen_clock, monkeypatch):
    """Prove the flag routes into ADK.

    Without this, an equivalence pass would be vacuous if the flag silently
    failed to dispatch and both 'paths' were in fact the legacy implementation.
    """
    from backend.agents import governance_adk

    calls = []
    real = governance_adk.run_governance

    def spy(request):
        calls.append(request)
        return real(request)

    monkeypatch.setattr(governance_adk, "run_governance", spy)

    monkeypatch.delenv("ADK_GOVERNANCE_ENABLED", raising=False)
    run_governance(load_fixture("01_compliant_full_remediation"))
    assert calls == [], "legacy path must not touch the ADK module"

    monkeypatch.setenv("ADK_GOVERNANCE_ENABLED", "true")
    run_governance(load_fixture("01_compliant_full_remediation"))
    assert len(calls) == 1, "flag did not dispatch into the ADK implementation"
    assert calls[0]["diagnostics_count"] == 3
    assert len(calls[0]["action_receipts"]) == 3
    assert calls[0]["run_id"].startswith("RUN_")


def test_legacy_path_does_not_require_google_adk(frozen_clock, monkeypatch):
    """The default path must run on a deployment that has never installed ADK."""
    import builtins

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.startswith("google.adk") or name == "backend.agents.governance_adk":
            raise ImportError(f"simulated: {name} is not installed")
        return real_import(name, *args, **kwargs)

    monkeypatch.delenv("ADK_GOVERNANCE_ENABLED", raising=False)
    monkeypatch.delitem(sys.modules, "backend.agents.governance_adk", raising=False)
    monkeypatch.setattr(builtins, "__import__", blocked)

    actual = run_governance(load_fixture("01_compliant_full_remediation"))
    assert_matches_golden("01_compliant_full_remediation", actual)


def test_adk_path_works_inside_a_running_event_loop(frozen_clock, monkeypatch):
    """The real call site is an `async def` FastAPI handler.

    POST /api/orchestrate_agents is async, so by the time the ADK bridge runs
    there is already a loop on the thread and asyncio.run would raise.
    """
    import asyncio

    monkeypatch.setenv("ADK_GOVERNANCE_ENABLED", "true")
    payload = load_fixture("01_compliant_full_remediation")

    async def call_from_async_context():
        return run_governance(payload)

    actual = asyncio.run(call_from_async_context())
    assert_matches_golden("01_compliant_full_remediation", actual)


@pytest.mark.parametrize("missing_key", ["action_id", "timestamp", "record_id", "action_name"])
def test_malformed_receipt_fails_identically_on_both_paths(
    missing_key, frozen_clock, use_implementation
):
    """A receipt missing a required key raises KeyError, not a silent skip.

    Pins that the ADK path reproduces the failure mode, not just the happy path.
    """
    payload = load_fixture("01_compliant_full_remediation")
    payload["action_receipts"][0].pop(missing_key)

    errors = {}
    for impl in IMPLEMENTATIONS:
        use_implementation(impl)
        try:
            run_governance(payload)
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
