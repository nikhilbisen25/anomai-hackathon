# Phase 02 — Vertex AI Gemini in the live request path

Status: **implemented behind `VERTEX_DIAGNOSTICS_ENABLED`, default false.**
Closes claim 5 of the baseline gap analysis ("Delivers AI-guided strategy —
root-cause reasoning, not just detection"), previously graded **MISSING**.

## The problem this fixes

`backend/integrations/gemini.py` already contained a real Vertex call —
`GenerativeModel("gemini-1.5-flash")` and `generate_content` — inside
`analyze_anomalies_with_gemini()`. But `backend/main.py` imported only
`get_ai_diagnostic`, an `if/elif` threshold ladder, and `vertexai` was not in
`requirements.txt`, so the model function would have failed if anything had
called it. Every "AI diagnosis" the product displayed was a hardcoded string
selected by a threshold branch.

## What changed

| File | Change |
|---|---|
| `backend/integrations/vertex_diagnostics.py` | New. The enrichment service: ADK `LlmAgent`, guardrails, cache, sync bridge. |
| `backend/agents/orchestrator.py` | `_vertex_diagnostics_enabled()` and `_enrich_with_vertex()` on Agent_03, plus a guarded call after classification. |
| `backend/integrations/gemini.py` | `_apply_vertex_narrative()` applied at the end of `get_ai_diagnostic` — the `GET /api/data` path the dashboard polls. Also moved a dead `duckdb`-pulling import into its only consumer. |
| `requirements.txt` | Added `google-adk` (and declared `numpy`, which was previously only transitive). |
| `infra/` | `vertex_diagnostics_enabled`, `vertex_location`, `vertex_model` wired through both environments. |
| `tests/` | 36 new tests across two files. |

Both live paths are covered: the agent pipeline (`POST /api/orchestrate_agents`)
and the dashboard (`GET /api/data`).

## Design decision: the model writes prose, not decisions

The execution plan said to replace the deterministic agent with an `LlmAgent`
that *chooses the failure mode*. **I did not do that**, and the deviation is
deliberate.

`primary_action` feeds Agent_04, which dispatches on it and emits a receipt;
Agent_05 then writes that receipt into the audit trail. If a model picks the
action, the entire audit chain becomes nondeterministic and a hallucinated
action code could be dispatched against production budgets. For a product whose
pitch is governance and tamper-evident audit, that is the wrong trade.

So the split is:

| Produced by | Fields |
|---|---|
| Deterministic rules engine | `category`, `severity`, `severity_level`, `primary_action`, `secondary_actions`, `financial_risk_usd`, `confidence`, `impact` |
| Gemini | `root_cause`, `narrative` |

The model's output schema has **no field for an action**, so this is a guardrail
by construction rather than by prompt. `test_model_cannot_smuggle_in_a_decision_field`
asserts that a model returning `primary_action: "Delete All Campaigns"` has that
key dropped, not merged.

This still fully satisfies the claim — the root-cause reasoning shown on screen
is model-generated — and it is a *stronger* Q&A answer than "the LLM decides
everything," because "what stops it hallucinating a destructive action?" has a
structural answer.

## Guardrails and failure behaviour

Every failure returns `None` and the caller keeps its deterministic text. Nothing
here can raise into a request.

- Not JSON, JSON array, JSON scalar, truncated JSON → rejected
- Missing / empty / whitespace / non-string `root_cause` → rejected
- Markdown ```json fences → tolerated and stripped
- `narrative` → optional
- Over-length → truncated on a word boundary with a visible `…`, never silently
- Unknown keys → dropped
- Any exception (no credentials, 403, quota, timeout, transport) → logged at
  WARNING, deterministic text retained
- Hard timeout, default 8s, configurable

The single most important test is
`test_broken_vertex_output_equals_the_golden`: with the flag **on** and the model
raising, Agent_03's output is byte-identical to the pre-Vertex golden. That is
what makes it safe to leave enabled during a recorded demo.

## Caching

The dashboard polls every 3 seconds. Without caching, that is a model call per
poll per anomaly — quota exhaustion and real cost for identical inputs.

Results are cached on a SHA-256 signature of the anomaly's identity plus its
rounded metrics, with a 300s TTL and a 512-entry bound. Failures are **not**
cached, so a transient outage does not poison the cache for the whole TTL.

**Scope note:** the plan called for persisting narratives to the BigQuery
`anomalies` table. That is not done here, because the application has no
BigQuery write path at all yet — that arrives with the ingestion work in Phase 03.
The cache is in-process, which means it does not survive a Cloud Run instance
recycle and is not shared across instances. The `enrich()` seam is where the
BigQuery read-through belongs when Phase 03 lands.

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `VERTEX_DIAGNOSTICS_ENABLED` | `false` | Master switch |
| `VERTEX_DIAGNOSTICS_MODEL` | `gemini-2.5-flash` | **Verify before use** |
| `GOOGLE_GENAI_USE_VERTEXAI` | `TRUE` (set by Terraform) | Routes google-genai to Vertex; auth is the service account, no API key |
| `GOOGLE_CLOUD_PROJECT` | set by Terraform | |
| `GOOGLE_CLOUD_LOCATION` | `us-central1` | Vertex region, **intentionally not** the Cloud Run region |
| `VERTEX_DIAGNOSTICS_TIMEOUT` | `8.0` | Seconds |
| `VERTEX_DIAGNOSTICS_CACHE_TTL` | `300` | Seconds |

Transport is **google-genai**, which ships with `google-adk`. The legacy
`vertexai` SDK is deliberately not a dependency; the only code that used it is
the dead `analyze_anomalies_with_gemini`, left in place untouched.

The api service account already holds `roles/aiplatform.user` from the original
Terraform, so no IAM change was needed.

To turn it on:

```bash
cd infra/envs/demo
terraform apply -var vertex_diagnostics_enabled=true
terraform output vertex_diagnostics
```

## What I could NOT verify

This machine has no GCP credentials, no `gcloud`, and no Vertex access. The
following are **unverified** and must be checked on the work machine before the
flag is enabled anywhere:

1. **That a live Vertex call succeeds.** Every test stubs the model at ADK's
   `before_model_callback`, which short-circuits the network hop. Agent
   construction, the Runner, session lifecycle, the event stream, text
   extraction, parsing, guardrails and caching are all genuinely exercised —
   the HTTP call to Vertex is not.
2. **That `gemini-2.5-flash` exists.** I could not query the model catalogue.
   The ID is a configurable default, not a confirmed value.
3. **That the chosen model is served in `us-central1`.** Regional availability
   changes and I could not check it.
4. **Latency under a real call.** The 8s timeout is a reasoned default, not a
   measured one. Measure it before deciding whether the orchestrate endpoint
   needs to go async.
5. **Cost per demo run.** Depends on model, prompt size and cache hit rate.

Smoke test on the work machine, before touching the demo:

```bash
gcloud auth application-default login
export GOOGLE_GENAI_USE_VERTEXAI=TRUE GOOGLE_CLOUD_PROJECT="$PROJECT_ID"
export GOOGLE_CLOUD_LOCATION=us-central1 VERTEX_DIAGNOSTICS_ENABLED=true
python -c "
from backend.integrations import vertex_diagnostics as v
print(v.enrich({'id':'CMP_0001','category':'LANDING_PAGE_OR_GATEWAY_OUTAGE',
'severity':'CRITICAL','primary_action':'Pause Campaign Ad Budget',
'spend':1500.0,'clicks':200,'conversions':0,'cpa':0.0}))"
```

`None` means it fell back — check the WARNING log for the reason. A dict means
the live path works.

## Incidental finding, fixed

`gemini.py` imported `backend.ml_models.isolation_forest` at module scope, which
pulls in **DuckDB and scikit-learn**, but used it only inside the dead `main()`.
Every importer of `get_ai_diagnostic` — including the API — was paying for that.
Moved into `main()`. No behaviour change; it surfaced because the new tests could
not import the dashboard path without DuckDB installed.

## Test coverage

103 tests pass, up from 67. All nine pre-existing goldens remain **byte-identical**
to their original baselines — the flag being off by default means the migration
work is untouched.

| File | Tests | Covers |
|---|---|---|
| `tests/test_vertex_diagnostics.py` | 26 | Flag semantics, the ADK path, prompt contents, 12 malformed-output cases, truncation, decision-field rejection, exception fallback, cache hit/miss/no-cache-on-failure |
| `tests/test_agent03_vertex_integration.py` | 10 | Both live paths, structural-field preservation, golden-identical degradation, agent log lines, no-anomalies-no-call |

## Demo notes

- Turn it on in the **demo** environment only, after the smoke test.
- `diagnosis_source: "vertex_gemini"` is set on every enriched diagnosis — use it
  on screen to show which text is model-generated rather than asserting it.
- `vertex_diagnostics.LAST_PROMPT` holds the exact prompt sent. Being able to show
  the real request answers "where does the LLM actually get called?" directly.
- The agent log line reads `Vertex AI generated 5/5 root-cause narratives.` — good
  material for the recorded run.
- If Vertex fails mid-demo the product keeps working with deterministic text and
  logs `retained deterministic root-cause analysis`. Worth mentioning as a
  designed degradation rather than hoping nobody notices.
