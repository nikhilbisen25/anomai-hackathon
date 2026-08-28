"""Golden-output tests for Agent_03, the Root Cause Diagnostics agent.

Captures the full observable behaviour of
`backend.agents.orchestrator.RootCauseDiagnosticsAgent.execute` against three
fixture inputs: both the returned diagnostics list AND the mutated AgentNode
(status, timestamps, payloads, logs, insights), since the pipeline reads both.

Goldens are committed. They are only rewritten when UPDATE_GOLDEN=1 is set
explicitly -- a missing or mismatched golden fails the run rather than being
silently refreshed.

    Regenerate (review the diff before committing):
        UPDATE_GOLDEN=1 pytest tests/test_agent03_diagnostics_golden.py
"""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from golden_utils import assert_matches_golden as _assert_matches_golden
from golden_utils import canonical

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "agent03"
GOLDEN_DIR = Path(__file__).parent / "golden" / "agent03"

FIXTURES = [
    "01_mixed_severities",
    "02_no_anomalies_present",
    "03_boundaries_and_id_fallback",
]

def load_fixture(name):
    """Build the input DataFrame. Keys starting with _ are fixture annotations."""
    payload = json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))
    records = [
        {k: v for k, v in record.items() if not k.startswith("_")}
        for record in payload["records"]
    ]
    return pd.DataFrame(records)


def run_diagnostics(df):
    """Invoke the agent and capture everything a caller can observe."""
    from backend.agents.orchestrator import RootCauseDiagnosticsAgent

    agent = RootCauseDiagnosticsAgent()
    returned = agent.execute(df)
    return canonical({"returned_diagnostics": returned, "node": agent.node.to_dict()})


def assert_matches_golden(name, actual):
    _assert_matches_golden(GOLDEN_DIR, name, actual)


IMPLEMENTATIONS = ["legacy", "adk"]


@pytest.fixture
def use_implementation(monkeypatch):
    """Select which implementation the agent dispatches to."""

    def _select(impl):
        if impl == "adk":
            monkeypatch.setenv("ADK_DIAGNOSTICS_ENABLED", "true")
        else:
            monkeypatch.delenv("ADK_DIAGNOSTICS_ENABLED", raising=False)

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
    actual = run_diagnostics(load_fixture(fixture_name))
    assert_matches_golden(fixture_name, actual)


@pytest.mark.parametrize("fixture_name", FIXTURES)
def test_legacy_and_adk_are_equivalent(fixture_name, frozen_clock, use_implementation):
    """Direct equivalence, independent of the golden files.

    Catches the case where both paths drift together -- a shared regression that
    comparing each against the same golden would still flag, but which this
    states directly.
    """
    use_implementation("legacy")
    legacy = run_diagnostics(load_fixture(fixture_name))

    use_implementation("adk")
    adk = run_diagnostics(load_fixture(fixture_name))

    if adk != legacy:
        legacy_diags = legacy["returned_diagnostics"]
        adk_diags = adk["returned_diagnostics"]
        detail = [
            f"diagnostics count: legacy {len(legacy_diags)} vs adk {len(adk_diags)}"
        ]
        for i, (a, b) in enumerate(zip(legacy_diags, adk_diags)):
            for key in sorted(set(a) | set(b)):
                if a.get(key) != b.get(key):
                    detail.append(
                        f"diagnostics[{i}].{key}: legacy {a.get(key)!r} vs adk {b.get(key)!r}"
                    )
        for key in sorted(set(legacy["node"]) | set(adk["node"])):
            if legacy["node"].get(key) != adk["node"].get(key):
                detail.append(f"node.{key}: legacy vs adk differ")
        pytest.fail(f"ADK path diverged from legacy on {fixture_name}:\n  " + "\n  ".join(detail))


@pytest.mark.parametrize("fixture_name", FIXTURES)
@pytest.mark.parametrize("impl", IMPLEMENTATIONS)
def test_output_is_deterministic(impl, fixture_name, frozen_clock, use_implementation):
    """Two runs over the same input must be identical.

    Guards the golden files themselves: if this fails, the goldens are not a
    stable contract and any equivalence result built on them is meaningless.
    """
    use_implementation(impl)
    df = load_fixture(fixture_name)
    assert run_diagnostics(df) == run_diagnostics(df)


def test_flag_defaults_to_false(monkeypatch):
    """The migration must be off unless explicitly switched on."""
    from backend.agents.orchestrator import _adk_diagnostics_enabled

    monkeypatch.delenv("ADK_DIAGNOSTICS_ENABLED", raising=False)
    assert _adk_diagnostics_enabled() is False

    for value in ["false", "0", "no", "off", "", "  ", "maybe"]:
        monkeypatch.setenv("ADK_DIAGNOSTICS_ENABLED", value)
        assert _adk_diagnostics_enabled() is False, value

    for value in ["true", "TRUE", " True ", "1", "yes", "on"]:
        monkeypatch.setenv("ADK_DIAGNOSTICS_ENABLED", value)
        assert _adk_diagnostics_enabled() is True, value


def test_legacy_path_does_not_require_google_adk(frozen_clock, monkeypatch):
    """The default path must run on a deployment that has never installed ADK.

    google-adk is intentionally not in requirements.txt, so this is the property
    that keeps the flag-off deployment working. Simulate the package being
    absent and assert the legacy path still reproduces its golden.
    """
    import builtins

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.startswith("google.adk") or name == "backend.agents.diagnostics_adk":
            raise ImportError(f"simulated: {name} is not installed")
        return real_import(name, *args, **kwargs)

    monkeypatch.delenv("ADK_DIAGNOSTICS_ENABLED", raising=False)
    monkeypatch.delitem(sys.modules, "backend.agents.diagnostics_adk", raising=False)
    monkeypatch.setattr(builtins, "__import__", blocked)

    actual = run_diagnostics(load_fixture("01_mixed_severities"))
    assert_matches_golden("01_mixed_severities", actual)


def test_adk_path_works_inside_a_running_event_loop(frozen_clock, monkeypatch):
    """The real call site is an `async def` FastAPI handler.

    POST /api/orchestrate_agents is async, so by the time the ADK bridge runs
    there is already a loop on the thread and asyncio.run would raise
    "cannot be called from a running event loop". Exercise that path explicitly
    and assert it still reproduces the golden.
    """
    import asyncio

    monkeypatch.setenv("ADK_DIAGNOSTICS_ENABLED", "true")
    df = load_fixture("01_mixed_severities")

    async def call_from_async_context():
        return run_diagnostics(df)

    actual = asyncio.run(call_from_async_context())
    assert_matches_golden("01_mixed_severities", actual)


def test_adk_path_is_actually_exercised(frozen_clock, monkeypatch):
    """Prove the flag routes into ADK.

    Without this, an equivalence pass would be vacuous if the flag silently
    failed to dispatch and both 'paths' were in fact the legacy ladder.
    """
    from backend.agents import diagnostics_adk

    calls = []
    real = diagnostics_adk.run_diagnostics

    def spy(entries):
        calls.append(entries)
        return real(entries)

    monkeypatch.setattr(diagnostics_adk, "run_diagnostics", spy)

    monkeypatch.delenv("ADK_DIAGNOSTICS_ENABLED", raising=False)
    run_diagnostics(load_fixture("01_mixed_severities"))
    assert calls == [], "legacy path must not touch the ADK module"

    monkeypatch.setenv("ADK_DIAGNOSTICS_ENABLED", "true")
    run_diagnostics(load_fixture("01_mixed_severities"))
    assert len(calls) == 1, "flag did not dispatch into the ADK implementation"
    # Non-anomalous rows are filtered out before ADK is handed anything.
    assert len(calls[0]) == 5
    assert calls[0][0]["row"]["campaign_id"] == "CMP_0001"
