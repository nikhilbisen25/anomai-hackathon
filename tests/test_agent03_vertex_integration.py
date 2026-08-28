"""Vertex enrichment as seen from the two live request paths.

Path 1: AuditGovernance -> Agent_03 in the orchestrator pipeline
        (POST /api/orchestrate_agents)
Path 2: gemini.get_ai_diagnostic (GET /api/data -- what the dashboard polls)

The load-bearing assertion is `test_broken_vertex_output_equals_the_golden`:
with the flag ON and the model failing, output must be byte-identical to the
pre-Vertex golden. That is what makes the feature safe to enable on demo day.
"""

import json

import pandas as pd
import pytest
from google.adk.models import LlmResponse
from google.genai import types

from backend.integrations import vertex_diagnostics as vd
from golden_utils import canonical
from test_agent03_diagnostics_golden import (
    GOLDEN_DIR,
    load_fixture,
    run_diagnostics,
)

MODEL_PAYLOAD = {
    "root_cause": "Checkout returned HTTP 500 after the 14:00 deploy, so all 200 paid clicks landed on a dead funnel.",
    "narrative": "Pause the budget and roll back the deploy before the next flight.",
}

# Fields the model must never be able to influence: Agent_04 dispatches on
# primary_action and Agent_05 audits the result.
STRUCTURAL_FIELDS = [
    "id", "title", "severity", "severity_level", "badge_color",
    "category", "financial_risk_usd", "impact", "primary_action",
    "secondary_actions", "confidence",
]


def _stub(text):
    def _s(llm_request):
        return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))
    return _s


@pytest.fixture(autouse=True)
def isolate_vertex(monkeypatch):
    monkeypatch.delenv("VERTEX_DIAGNOSTICS_ENABLED", raising=False)
    vd.reset_state()
    yield
    vd.reset_state()


def read_golden(name):
    return json.loads((GOLDEN_DIR / f"{name}.json").read_text(encoding="utf-8"))


# --- Path 1: the agent pipeline -------------------------------------------


def test_vertex_replaces_the_root_cause_prose(frozen_clock, monkeypatch):
    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))

    actual = run_diagnostics(load_fixture("01_mixed_severities"))
    diags = actual["returned_diagnostics"]

    assert len(diags) == 5
    for diag in diags:
        assert diag["root_cause"] == MODEL_PAYLOAD["root_cause"]
        assert diag["narrative"] == MODEL_PAYLOAD["narrative"]
        assert diag["diagnosis_source"] == "gemini"


def test_structural_fields_survive_enrichment_untouched(frozen_clock, monkeypatch):
    """Only prose may change. Everything the audit chain depends on must not."""
    baseline = read_golden("01_mixed_severities")["returned_diagnostics"]

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))
    enriched = run_diagnostics(load_fixture("01_mixed_severities"))["returned_diagnostics"]

    assert len(enriched) == len(baseline)
    for got, want in zip(enriched, baseline):
        for field in STRUCTURAL_FIELDS:
            assert got[field] == want[field], f"{field} changed under enrichment"


def test_totals_and_counts_are_unaffected(frozen_clock, monkeypatch):
    baseline = read_golden("01_mixed_severities")["node"]["output_payload"]

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))
    payload = run_diagnostics(load_fixture("01_mixed_severities"))["node"]["output_payload"]

    for key in ("total_diagnostics_generated", "total_financial_risk_usd",
                "critical_count", "warning_count"):
        assert payload[key] == baseline[key], f"{key} changed under enrichment"


def test_broken_vertex_output_equals_the_golden(frozen_clock, monkeypatch):
    """Flag ON, model failing -> byte-identical to the pre-Vertex golden.

    This is the property that makes the flag safe to leave on during a demo.
    """
    def exploding(llm_request):
        raise RuntimeError("503 UNAVAILABLE: model overloaded")

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(exploding)

    actual = run_diagnostics(load_fixture("01_mixed_severities"))
    expected = read_golden("01_mixed_severities")

    # The log lines legitimately differ (the agent records the attempt), so
    # compare everything else exactly.
    assert actual["returned_diagnostics"] == expected["returned_diagnostics"]
    assert actual["node"]["output_payload"] == expected["node"]["output_payload"]
    assert actual["node"]["insights"] == expected["node"]["insights"]
    assert actual["node"]["status"] == "SUCCESS"


def test_unusable_model_output_also_equals_the_golden(frozen_clock, monkeypatch):
    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub("I'm sorry, I can't help with that."))

    actual = run_diagnostics(load_fixture("01_mixed_severities"))
    expected = read_golden("01_mixed_severities")

    assert actual["returned_diagnostics"] == expected["returned_diagnostics"]


def test_agent_logs_record_whether_gemini_was_used(frozen_clock, monkeypatch):
    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))
    logs = " ".join(run_diagnostics(load_fixture("01_mixed_severities"))["node"]["logs"])
    assert "Gemini generated 5 root-cause narratives" in logs

    vd.reset_cache()
    vd.set_model_stub(_stub("garbage"))
    logs = " ".join(run_diagnostics(load_fixture("01_mixed_severities"))["node"]["logs"])
    assert "retained deterministic root-cause analysis" in logs


def test_no_anomalies_means_no_model_call(frozen_clock, monkeypatch):
    """Nothing flagged, nothing to explain, nothing to pay for."""
    calls = []

    def counting(llm_request):
        calls.append(llm_request)
        return LlmResponse(content=types.Content(
            role="model", parts=[types.Part(text=json.dumps(MODEL_PAYLOAD))]))

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(counting)

    run_diagnostics(load_fixture("02_no_anomalies_present"))
    assert calls == []


# --- Path 2: the dashboard -------------------------------------------------


def _dashboard_row():
    return pd.Series({
        "campaign_id": "CMP_0042",
        "timestamp": "2026-08-28 11:00:00",
        "use_case": "Retargeting",
        "spend": 1500.0,
        "clicks": 200,
        "conversions": 0,
        "cpa_$": 0.0,
    })


def test_dashboard_batch_enriches_and_reports_the_count(monkeypatch):
    from backend.integrations.gemini import apply_vertex_narratives, get_ai_diagnostic

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))

    # Two-phase by design: the first call schedules enrichment off the request
    # path and returns what is cached (nothing yet); a later poll applies it.
    diagnostics = [get_ai_diagnostic(_dashboard_row(), 0)]
    assert apply_vertex_narratives(diagnostics) == 0, "must not block the first poll"
    assert "diagnosis_source" not in diagnostics[0]

    assert vd.drain(timeout=15), "background enrichment did not finish"

    diagnostics = [get_ai_diagnostic(_dashboard_row(), 0)]
    applied = apply_vertex_narratives(diagnostics)

    assert applied == 1
    diag = diagnostics[0]
    assert diag["root_cause"] == MODEL_PAYLOAD["root_cause"]
    assert diag["narrative"].startswith("AI Agent Diagnosis: ")
    assert MODEL_PAYLOAD["narrative"] in diag["narrative"]
    assert diag["diagnosis_source"] == "gemini"


def test_dashboard_keeps_deterministic_fields_and_survives_failure(monkeypatch):
    from backend.integrations.gemini import apply_vertex_narratives, get_ai_diagnostic

    baseline = get_ai_diagnostic(_dashboard_row(), 0)

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))
    enriched = [get_ai_diagnostic(_dashboard_row(), 0)]
    apply_vertex_narratives(enriched)          # schedules
    assert vd.drain(timeout=15)
    enriched = [get_ai_diagnostic(_dashboard_row(), 0)]
    assert apply_vertex_narratives(enriched) == 1

    for field in ("id", "severity", "actions", "risk_usd", "status", "action_taken", "impact"):
        assert enriched[0][field] == baseline[field], f"{field} changed under enrichment"

    # With the model down, the payload is exactly the deterministic one.
    vd.reset_cache()
    vd.set_model_stub(lambda req: (_ for _ in ()).throw(RuntimeError("no credentials")))
    degraded = [get_ai_diagnostic(_dashboard_row(), 0)]
    apply_vertex_narratives(degraded)
    assert vd.drain(timeout=15)
    degraded = [get_ai_diagnostic(_dashboard_row(), 0)]
    assert apply_vertex_narratives(degraded) == 0
    assert degraded[0] == baseline


def test_dashboard_path_is_untouched_while_the_flag_is_off():
    from backend.integrations.gemini import apply_vertex_narratives, get_ai_diagnostic

    vd.set_model_stub(_stub(json.dumps(MODEL_PAYLOAD)))
    diagnostics = [get_ai_diagnostic(_dashboard_row(), 0)]

    assert apply_vertex_narratives(diagnostics) == 0
    assert "diagnosis_source" not in diagnostics[0]
    assert diagnostics[0]["root_cause"].startswith("High budget burn with 0 conversion returns")


def test_only_the_worst_n_are_enriched(monkeypatch):
    """The detector flags ~150 anomalies; only the worst few may cost a call."""
    from backend.integrations.gemini import apply_vertex_narratives

    calls = []

    def counting(llm_request):
        calls.append(llm_request)
        return LlmResponse(content=types.Content(
            role="model", parts=[types.Part(text=json.dumps(MODEL_PAYLOAD))]))

    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")
    monkeypatch.setenv("VERTEX_DIAGNOSTICS_MAX_ITEMS", "3")
    vd.set_model_stub(counting)

    diagnostics = [
        {"id": f"CMP_{i}", "severity": "🔵 MEDIUM", "risk_usd": float(i), "actions": ["Review"]}
        for i in range(40)
    ]
    # One clear worst case, arriving last, that must still be chosen.
    diagnostics.append(
        {"id": "CMP_WORST", "severity": "🔴 CRITICAL", "risk_usd": 9999.0, "actions": ["Pause"]}
    )

    apply_vertex_narratives(diagnostics)       # schedules the capped batch
    assert vd.drain(timeout=15)
    applied = apply_vertex_narratives(diagnostics)

    assert applied == 3, f"expected the cap to hold, enriched {applied}"
    assert len(calls) == 3, f"expected 3 model calls, made {len(calls)}"
    assert diagnostics[-1]["diagnosis_source"] == "gemini", "the critical one must be chosen"
    assert sum("diagnosis_source" in d for d in diagnostics) == 3
