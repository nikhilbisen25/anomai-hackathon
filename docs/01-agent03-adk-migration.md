# Agent_03 (Root Cause Diagnostics) — Google ADK migration

Status: **implemented behind `ADK_DIAGNOSTICS_ENABLED`, default false.**
Scope: Agent_03 only. No other agent was modified.

## Correction to the task premise

The task was framed as "migrate from LangGraph". **There is no LangGraph in this
repository.** A case-insensitive repo-wide search for `langgraph`, `langchain`,
`StateGraph`, `add_node` and `add_edge` across `.py/.md/.txt/.ts/.tsx/.json/.yaml/.sh`
returns matches only inside `docs/00-baseline-gap-analysis.md`, which is the
document stating it is absent. Neither package is in `requirements.txt`, and
there is no `pyproject.toml`, `Pipfile` or lockfile.

What was actually migrated is hand-written imperative Python: a five-branch
`if/elif` ladder inside `RootCauseDiagnosticsAgent.execute`
([orchestrator.py:262-384](../backend/agents/orchestrator.py)). There was no
graph to port — no nodes, no edges, no conditional routing, no checkpointed
state.

## What changed

| File | Change |
|---|---|
| `backend/agents/diagnostics_adk.py` | New. Agent_03 on the ADK runtime. |
| `backend/agents/orchestrator.py` | +55/-1, three hunks: the flag helper, a `_diagnose_via_adk` method, and a five-line dispatch. All inside `RootCauseDiagnosticsAgent`. |
| `tests/` | New. Golden fixtures, goldens, and the equivalence suite. |
| `pytest.ini`, `requirements-dev.txt` | New. Test config and test-only deps. |

## Design: runtime migration, not a reasoning change

The classification rules are **reimplemented independently** in
`diagnostics_adk.py` (they are not shared with the legacy ladder — sharing them
would make the equivalence assertion vacuous), but they produce identical
output. That is deliberate: step 3 of the task requires asserting equivalence
between the two paths, and equivalence is unachievable by construction if the
ADK version calls a real LLM.

Replacing the deterministic ladder with genuine model-driven reasoning is the
separate change that closes **claim 5** of the gap analysis (the docs advertise
"Gemini AI Diagnostics" but the runtime path is a threshold ladder with no model
call). The groundwork is in place: the five rules are registered as ADK
`FunctionTool`s in `DIAGNOSTIC_TOOLS`, so pointing an `LlmAgent` at them makes
the action recipes model-callable. That change will break golden equivalence,
and should.

The agent is an ADK `BaseAgent` with a code-driven `_run_async_impl`, which is
ADK's supported extension point for deterministic agents. Input arrives in
session state under `anomaly_records`; the result is returned via an event
`state_delta`.

## Test strategy

`tests/test_agent03_diagnostics_golden.py`, 19 tests, all passing.

Golden output captures **both** the returned diagnostics list and the mutated
`AgentNode` (`status`, `start_time`, `end_time`, `duration_ms`, `input_payload`,
`output_payload`, `logs`, `insights`), because the pipeline reads both.

**The clock is frozen, not excluded.** Every agent stamps `datetime.now()` into
timestamps and every log line and derives `duration_ms` from `time.time()`.
Rather than dropping those fields from comparison, `tests/conftest.py` patches
the module-level `datetime` and `time` names to constants. Constants rather than
advancing counters, so output cannot depend on how many times an implementation
happens to call the clock — a difference in call count would otherwise surface
as a spurious equivalence failure. Timestamps and durations are still compared.

Fixtures:

| Fixture | Covers |
|---|---|
| `01_mixed_severities` | One row per branch, plus a row that matches the CRITICAL branch but is not flagged and must be filtered out. |
| `02_no_anomalies_present` | Empty path: zero diagnostics, zero risk, insights still emitted. |
| `03_boundaries_and_id_fallback` | Every threshold at its exact value (must not trigger — all comparisons are strict) and one ulp above; the `date` id fallback; the CPA `max(..., 0)` clamp; a null `spend`. |

Goldens were generated from the legacy path **before** `diagnostics_adk.py`
existed and have not been regenerated since. Verified by SHA-256: all three
files are byte-identical to their step-1 baseline. Regeneration requires an
explicit `UPDATE_GOLDEN=1`; a mismatch fails loudly with a structural diff.

Three tests exist specifically to stop the equivalence result from being
vacuous:

- `test_adk_path_is_actually_exercised` — spies on `diagnostics_adk.run_diagnostics`
  and asserts it is called when the flag is on and never when it is off. Without
  this, a silently non-dispatching flag would make both "paths" the legacy ladder.
- `test_legacy_path_does_not_require_google_adk` — blocks the ADK import and
  asserts the default path still reproduces its golden.
- `test_output_is_deterministic` — two runs must agree, per path.

## Behavioural differences that could not be eliminated

**No output difference was found.** On all three fixtures, and on four
additional out-of-band probes, the two paths produce identical diagnostics and
identical node state. The differences below are real but are not differences in
returned values.

1. **Dependency and failure mode.** With the flag on, the agent requires
   `google-adk`; with it off, it does not. `google-adk` is deliberately *not* in
   `requirements.txt` — the flag defaults to false and the import is lazy, so
   the current deployment should not pay for it. **Add it to `requirements.txt`
   before enabling the flag in any environment**, or Agent_03 will raise
   `ImportError` at request time. This cannot be eliminated, only sequenced.

2. **Latency, and therefore `duration_ms` in production.** The ADK path
   constructs a session per invocation, runs an event loop, and — when called
   from an `async def` handler, which is the real call site — hops to a worker
   thread. The legacy path is a tight `for` loop. `duration_ms` is frozen to 0.0
   in tests, so the suite cannot see this; in production the ADK path will
   report larger durations. Nothing branches on `duration_ms`, so this is a
   telemetry difference, not a functional one.

3. **Log side-channel.** ADK emits its own logger output that the legacy path
   does not, including one "App name mismatch" warning per process. This is
   outside the compared surface (`node.logs` is identical).

4. **Session-state serializability is untested beyond `InMemorySessionService`.**
   Records are passed through ADK session state. The in-memory service does not
   serialize, so `NaN` floats and exotic column types pass through unchanged. A
   persistent service (`DatabaseSessionService`, `VertexAiSessionService`) would
   have to serialize them, and JSON has no portable `NaN`. If the session
   backend ever changes, re-run this suite first.

## Coverage gaps — stated, not papered over

- **The `Record_{idx+1}` id fallback is not locked by a golden.** It fires only
  when a frame has neither a `campaign_id` nor a `date` column, and the three
  fixtures (as specified) cannot cover it alongside the `date` fallback, since
  columns are frame-wide. It was verified out-of-band instead: both paths return
  `['Record_2', 'Record_3']` on a frame with a filtered, non-zero-based index.

  This one nearly *was* a divergence. The legacy code uses the pandas **index
  label** (`idx+1`), not the row's position in the filtered anomaly list. An
  `enumerate` counter — the obvious implementation — silently diverges as soon
  as a non-anomalous row precedes an anomalous one. `resolve_item_id` takes the
  index label explicitly for this reason.

- The suite exercises Agent_03 in isolation. It does not run the full
  `AgenticOrchestrationPipeline`, which needs `sklearn` and `duckdb`.

## Pre-existing defects preserved deliberately

Fixing any of these would have broken golden equivalence, so they are carried
over verbatim and flagged here instead.

1. **`total_financial_risk_usd` is poisoned to `NaN` by a single null `spend`.**
   `float(None)` → `NaN`, `NaN * 0.1` → `NaN`, and the running total never
   recovers. One malformed row silently invalidates the reported budget at risk
   for the whole batch. Captured in `03_boundaries_and_id_fallback`, where the
   golden records `"__NaN__"`. This is the most consequential of the three.

2. **Typo in a user-visible string.** `"exceeding target target baseline by over
   4x"` in the CPA branch. Preserved with a comment in `diagnostics_adk.py`.

3. **A non-integer DataFrame index raises `TypeError`.** With a string index
   label and no `campaign_id`/`date` column, `f"Record_{idx+1}"` raises
   `can only concatenate str (not "int") to str`. Both paths raise the identical
   error, so this is preserved behaviour rather than a regression.

## Running

```bash
python -m venv .venv-test
.venv-test/bin/pip install -r requirements-dev.txt
.venv-test/bin/pytest
```

To regenerate goldens after an intended behaviour change — review the diff, do
not commit blind:

```bash
UPDATE_GOLDEN=1 .venv-test/bin/pytest
```
