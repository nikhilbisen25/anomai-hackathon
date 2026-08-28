"""Tests for the Vertex AI Gemini root-cause enrichment.

These exercise the REAL ADK agent, Runner, session and event stream. Only the
network hop to Vertex is stubbed, via `before_model_callback` returning a canned
LlmResponse -- which is ADK's own short-circuit, so everything up to the model
call is genuinely under test without credentials.

What is NOT covered here, and cannot be from this machine: that a live Vertex
endpoint accepts the request, that the configured model ID exists, and that it
is served in the configured region. See docs/04-vertex-live-path.md.
"""

import json

import pytest
from google.adk.models import LlmResponse
from google.genai import types

from backend.integrations import vertex_diagnostics as vd

GOOD_PAYLOAD = {
    "root_cause": (
        "Spend of $1,500.00 produced zero conversions across 200 clicks, which "
        "means the funnel terminated before the conversion event fired."
    ),
    "narrative": "Pause the budget now and verify the destination URL returns 200.",
}

BASE_CONTEXT = {
    "id": "CMP_0001",
    "category": "LANDING_PAGE_OR_GATEWAY_OUTAGE",
    "severity": "🔴 CRITICAL",
    "primary_action": "Pause Campaign Ad Budget",
    "spend": 1500.0,
    "clicks": 200,
    "conversions": 0,
    "cpa": 0.0,
}


def _response(text):
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def stub_returning(text):
    """A model stub that always replies with `text`."""
    calls = []

    def _stub(llm_request):
        calls.append(llm_request)
        return _response(text)

    _stub.calls = calls
    return _stub


@pytest.fixture(autouse=True)
def isolate_vertex(monkeypatch):
    """Every test starts with a cold cache, no stub, and the flag off."""
    monkeypatch.delenv("VERTEX_DIAGNOSTICS_ENABLED", raising=False)
    vd.reset_state()
    yield
    vd.reset_state()


@pytest.fixture
def vertex_on(monkeypatch):
    monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", "true")


# --- Flag behaviour --------------------------------------------------------


def test_disabled_by_default_and_never_calls_the_model():
    stub = stub_returning(json.dumps(GOOD_PAYLOAD))
    vd.set_model_stub(stub)

    assert vd.is_enabled() is False
    assert vd.enrich(dict(BASE_CONTEXT)) is None
    assert stub.calls == [], "model must not be contacted while the flag is off"


def test_flag_accepts_only_explicit_truthy_values(monkeypatch):
    for value in ["false", "0", "no", "off", "", "  ", "maybe"]:
        monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", value)
        assert vd.is_enabled() is False, value
    for value in ["true", "TRUE", " True ", "1", "yes", "on"]:
        monkeypatch.setenv("VERTEX_DIAGNOSTICS_ENABLED", value)
        assert vd.is_enabled() is True, value


# --- The happy path, through the real ADK stack ----------------------------


def test_enrich_returns_model_text_through_the_adk_runner(vertex_on):
    stub = stub_returning(json.dumps(GOOD_PAYLOAD))
    vd.set_model_stub(stub)

    result = vd.enrich(dict(BASE_CONTEXT))

    assert result is not None
    assert result["root_cause"] == GOOD_PAYLOAD["root_cause"]
    assert result["narrative"] == GOOD_PAYLOAD["narrative"]
    assert len(stub.calls) == 1, "the request should have reached the model layer once"


def test_prompt_carries_the_metrics_and_withholds_nothing_invented(vertex_on):
    stub = stub_returning(json.dumps(GOOD_PAYLOAD))
    vd.set_model_stub(stub)

    vd.enrich(dict(BASE_CONTEXT))

    prompt = vd.LAST_PROMPT
    assert prompt, "before_model_callback should have captured the outgoing prompt"
    assert "CMP_0001" in prompt
    assert "$1,500.00" in prompt
    assert "LANDING_PAGE_OR_GATEWAY_OUTAGE" in prompt
    assert "Pause Campaign Ad Budget" in prompt


# --- Guardrails ------------------------------------------------------------


@pytest.mark.parametrize(
    "raw,reason",
    [
        ("", "empty string"),
        ("   ", "whitespace only"),
        ("I think the campaign broke.", "prose instead of JSON"),
        ("[1, 2, 3]", "JSON array, not an object"),
        ('"just a string"', "JSON scalar, not an object"),
        ("{}", "object with no root_cause"),
        ('{"root_cause": ""}', "empty root_cause"),
        ('{"root_cause": "   "}', "whitespace root_cause"),
        ('{"root_cause": 42}', "non-string root_cause"),
        ('{"root_cause": null}', "null root_cause"),
        ('{"narrative": "do something"}', "narrative without root_cause"),
        ('{"root_cause": "ok"', "truncated JSON"),
    ],
)
def test_unusable_model_output_falls_back(raw, reason, vertex_on):
    vd.set_model_stub(stub_returning(raw))
    assert vd.enrich(dict(BASE_CONTEXT)) is None, f"should have rejected: {reason}"


def test_markdown_fenced_json_is_accepted(vertex_on):
    fenced = "```json\n" + json.dumps(GOOD_PAYLOAD) + "\n```"
    vd.set_model_stub(stub_returning(fenced))

    result = vd.enrich(dict(BASE_CONTEXT))
    assert result is not None
    assert result["root_cause"] == GOOD_PAYLOAD["root_cause"]


def test_narrative_is_optional(vertex_on):
    vd.set_model_stub(stub_returning('{"root_cause": "Funnel returned HTTP 500."}'))

    result = vd.enrich(dict(BASE_CONTEXT))
    assert result == {"root_cause": "Funnel returned HTTP 500."}
    assert "narrative" not in result


def test_overlong_output_is_truncated_visibly_not_silently(vertex_on):
    long_text = "word " * 500
    vd.set_model_stub(stub_returning(json.dumps({"root_cause": long_text})))

    result = vd.enrich(dict(BASE_CONTEXT))

    assert result is not None
    assert len(result["root_cause"]) <= vd.MAX_ROOT_CAUSE_CHARS + 1
    assert result["root_cause"].endswith("…"), "truncation must be visible to a reader"


def test_model_cannot_smuggle_in_a_decision_field(vertex_on):
    """The model has no way to influence what gets dispatched or audited."""
    vd.set_model_stub(stub_returning(json.dumps({
        "root_cause": "Bot traffic saturated the placement.",
        "primary_action": "Delete All Campaigns",
        "severity": "🟢 FINE",
        "financial_risk_usd": 0,
        "category": "NOT_A_REAL_CATEGORY",
    })))

    result = vd.enrich(dict(BASE_CONTEXT))

    assert set(result) <= {"root_cause", "narrative"}, (
        f"only prose may cross the boundary, got {sorted(result)}"
    )


def test_model_exception_falls_back_without_raising(vertex_on):
    def exploding_stub(llm_request):
        raise RuntimeError("403 PERMISSION_DENIED: Vertex AI API has not been used")

    vd.set_model_stub(exploding_stub)

    # Must not raise: a credentials or quota failure cannot take the product down.
    assert vd.enrich(dict(BASE_CONTEXT)) is None


# --- Cache -----------------------------------------------------------------


def test_identical_anomaly_is_not_re_requested(vertex_on):
    """The dashboard polls every 3s; identical input must not re-bill."""
    stub = stub_returning(json.dumps(GOOD_PAYLOAD))
    vd.set_model_stub(stub)

    first = vd.enrich(dict(BASE_CONTEXT))
    second = vd.enrich(dict(BASE_CONTEXT))
    third = vd.enrich(dict(BASE_CONTEXT))

    assert first == second == third
    assert len(stub.calls) == 1, f"expected 1 model call, got {len(stub.calls)}"


def test_changed_metrics_bypass_the_cache(vertex_on):
    stub = stub_returning(json.dumps(GOOD_PAYLOAD))
    vd.set_model_stub(stub)

    vd.enrich(dict(BASE_CONTEXT))
    vd.enrich({**BASE_CONTEXT, "spend": 2500.0})

    assert len(stub.calls) == 2, "a different spend is a different anomaly"


def test_failures_are_not_cached(vertex_on):
    """A transient outage must not poison the cache for the whole TTL."""
    vd.set_model_stub(stub_returning("not json"))
    assert vd.enrich(dict(BASE_CONTEXT)) is None

    good = stub_returning(json.dumps(GOOD_PAYLOAD))
    vd.set_model_stub(good)
    assert vd.enrich(dict(BASE_CONTEXT)) is not None
    assert len(good.calls) == 1, "recovery must reach the model, not a cached failure"


# --- Config ----------------------------------------------------------------


def test_model_id_is_configurable(monkeypatch):
    assert vd.model_id() == vd.DEFAULT_MODEL
    monkeypatch.setenv("VERTEX_DIAGNOSTICS_MODEL", "gemini-3-pro-preview")
    assert vd.model_id() == "gemini-3-pro-preview"


def test_parse_model_output_is_pure_and_importable():
    """Usable standalone, so the guardrail can be reasoned about on its own."""
    assert vd.parse_model_output(json.dumps(GOOD_PAYLOAD))["root_cause"]
    assert vd.parse_model_output("garbage") is None
    assert vd.parse_model_output(None) is None
