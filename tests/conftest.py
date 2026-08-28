"""Shared test setup.

Puts the repository root on sys.path so `import backend.*` resolves, and
provides the frozen clock the golden tests depend on.
"""

import sys
from datetime import datetime
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Every agent in backend/agents/orchestrator.py stamps datetime.now() into
# start_time, end_time and every log line, and derives duration_ms from
# time.time(). None of that is deterministic, so a golden test cannot compare
# raw output without pinning both clocks.
#
# Both are frozen to CONSTANTS rather than to advancing counters on purpose:
# an advancing counter would make the output depend on how many times each
# implementation happens to call the clock, which would turn a harmless
# difference in call count into a spurious equivalence failure. With constants,
# duration_ms is 0.0 and every timestamp is identical on both paths, so any
# diff the test reports is a real behavioural diff.
#
# Note this freezes the clock, it does not exclude the fields. start_time,
# end_time, duration_ms and the log timestamps are all still compared.

FROZEN_INSTANT = datetime(2026, 8, 28, 12, 0, 0, 500000)
FROZEN_MONOTONIC = 1_772_280_000.0


class FrozenDatetime(datetime):
    """Stands in for the `datetime` name inside the agent module."""

    @classmethod
    def now(cls, tz=None):
        return FROZEN_INSTANT


class FrozenTime:
    """Stands in for the `time` module inside the agent module."""

    @staticmethod
    def time():
        return FROZEN_MONOTONIC


# ADK modules that read the clock themselves and so must be frozen to the SAME
# constants as the orchestrator, or the two paths would sample different clocks
# and could never be asserted equivalent.
#
# Only backend.agents.remediation_adk is listed: diagnostics_adk and
# governance_adk deliberately read no clock and take every wall-clock value from
# the caller. Agent_04 cannot do that, because the original samples the clock
# once per receipt inside its loop.
_CLOCK_READING_ADK_MODULES = ["backend.agents.remediation_adk"]


@pytest.fixture(autouse=True)
def hermetic_ai(monkeypatch):
    """No test may reach a live model unless it opts in.

    backend/config.py loads .env at import for local runs, and that .env sets
    VERTEX_DIAGNOSTICS_ENABLED=true plus a real API key. Without this fixture the
    golden tests inherit both and start making live network calls -- which was
    observed as the suite jumping from 1.2s to 17.7s. Tests that want the feature
    on set the variable themselves via monkeypatch, which still works because
    monkeypatch applies after this fixture.
    """
    for name in (
        "VERTEX_DIAGNOSTICS_ENABLED",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_GENAI_USE_VERTEXAI",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def frozen_clock(monkeypatch):
    """Freeze the clock as seen by the agent implementations.

    Patches module-level names rather than the real `datetime` and `time`
    modules, so nothing outside the patched modules is affected.
    """
    import importlib

    from backend.agents import orchestrator

    monkeypatch.setattr(orchestrator, "datetime", FrozenDatetime)
    monkeypatch.setattr(orchestrator, "time", FrozenTime)

    for module_name in _CLOCK_READING_ADK_MODULES:
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            # google-adk is optional; the flag-off path does not need it.
            continue
        monkeypatch.setattr(module, "datetime", FrozenDatetime, raising=False)
        monkeypatch.setattr(module, "time", FrozenTime, raising=False)

    return FROZEN_INSTANT
