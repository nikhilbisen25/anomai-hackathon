# Agent_05 (Audit & Governance Compliance) — Google ADK migration

Status: **implemented behind `ADK_GOVERNANCE_ENABLED`, default false.**
Scope: Agent_05 only. Agent_03's earlier migration was left untouched; Agents 01,
02 and 04 and `AgenticOrchestrationPipeline` were not modified.

## Same premise correction as Agent_03

There is no LangGraph in this repository — re-verified, see
[docs/01-agent03-adk-migration.md](01-agent03-adk-migration.md). What was
migrated is imperative Python: a receipt loop plus an arity check inside
`AuditGovernanceAgent.execute`.

## What changed

| File | Change |
|---|---|
| `backend/agents/governance_adk.py` | New. Agent_05 on the ADK runtime. |
| `backend/agents/orchestrator.py` | `_adk_governance_enabled()` helper; `_audit_legacy` and `_audit_via_adk` methods; a dispatch in `execute`. All inside `AuditGovernanceAgent`. |
| `tests/golden_utils.py` | New. Canonicalizer and golden compare/read/write, extracted from the Agent_03 suite so the two suites share one copy. |
| `tests/test_agent05_governance_golden.py`, `tests/fixtures/agent05/`, `tests/golden/agent05/` | New. |

The legacy body was moved verbatim into `_audit_legacy`. Two lines in `insights`
were rewritten to read from the returned summary (`total_audit_records` instead
of `len(audit_entries)`, `system_health_score` instead of `health_score`) because
those locals no longer exist in `execute`. Both produce byte-identical strings —
confirmed by the goldens, which were generated **before** the refactor and did
not change.

## Design

Same shape as Agent_03: a deterministic ADK `BaseAgent` with a code-driven
`_run_async_impl`, no model call. Rules reimplemented independently (sharing them
with the legacy path would make equivalence vacuous), exposed as `FunctionTool`s
in `GOVERNANCE_TOOLS` so an `LlmAgent` can drive the same primitives later.

**The ADK module reads no clock.** `orchestration_run_id` is generated on the
orchestrator side and passed in, alongside the node timestamps. Two
implementations that each call `datetime.now()` independently cannot be asserted
equivalent; a single clock is what makes the comparison mean anything.

`diagnostics` is passed as a **count**. The original only ever reads
`len(diagnostics)`; nothing inspects a diagnostic body.

## Test strategy

`tests/test_agent05_governance_golden.py` — 25 of the suite's 43 tests.

Golden output captures both the returned governance summary and the mutated
`AgentNode`. The clock is frozen to constants by the existing
`frozen_clock` fixture, so `duration_ms`, `start_time`, `end_time`, the run id
and every log timestamp are **compared, not excluded**.

| Fixture | Covers |
|---|---|
| `01_compliant_full_remediation` | 3 diagnostics, 3 executed receipts → 100% compliant, health 100.0%, risk sum 4275.0. |
| `02_sla_breach_and_staged_action` | 3 diagnostics, 2 receipts → ACTION REQUIRED, health 85.0%. Second receipt is `PENDING_USER_APPROVAL` and omits `mitigated_risk_usd`, exercising the `.get` default and the status override below. |
| `03_empty_run_and_missing_stats` | Nothing detected, nothing remediated, both stats dicts empty → empty audit trail, `.get` defaults, and `0 == 0` grading the run fully compliant. |

Goldens were generated from the legacy path **before** `governance_adk.py`
existed and have not been regenerated. Verified by SHA-256 after every
subsequent change, including the `_audit_legacy` extraction.

Tests that exist specifically to stop the equivalence claim from being vacuous:

- `test_adk_path_is_actually_exercised` — spies on `run_governance`; asserts it
  is called when the flag is on and never when off.
- `test_legacy_path_does_not_require_google_adk` — blocks the ADK import,
  asserts the default path still meets its golden.
- `test_governance_flag_is_independent_of_diagnostics_flag` — both migrations
  live in one module; pins that enabling one does not enable the other.
- `test_malformed_receipt_fails_identically_on_both_paths` — parametrized over
  the four required receipt keys; asserts both paths raise the *same* `KeyError`,
  so failure modes are covered and not just the happy path.
- `test_adk_path_works_inside_a_running_event_loop` — the real call site is an
  `async def` handler.

## Behavioural differences that could not be eliminated

**No output difference was found.** Identical on all three fixtures, on the four
malformed-receipt cases, and on seven additional out-of-band probes (unknown
extra keys, `None` stats, `None` receipts, `None` risk value, more receipts than
diagnostics, quotes/non-ASCII in action names, integer risk values) — including
three cases where both paths raise the identical exception.

1. **Dependency and failure mode.** With the flag on, Agent_05 requires
   `google-adk`; with it off, it does not. The package is deliberately absent
   from `requirements.txt` (flag defaults false, import is lazy). **Add it there
   before enabling the flag in any environment**, or Agent_05 raises `ImportError`
   at request time. Sequencing constraint, not eliminable.

2. **Latency, and therefore `duration_ms` in production.** The ADK path builds a
   session per invocation, runs an event loop, and hops to a worker thread when
   called from an `async def` handler. Frozen to 0.0 in tests. Nothing branches
   on `duration_ms`, so this is telemetry, not function.

3. **Log side-channel.** ADK emits its own logger output the legacy path does
   not, including one "App name mismatch" warning per process. Outside the
   compared surface — `node.logs` is identical.

4. **Session-state serializability is untested beyond `InMemorySessionService`.**
   The request crosses ADK session state. The in-memory service does not
   serialize, so exotic value types pass through unchanged. A persistent backend
   (`DatabaseSessionService`, `VertexAiSessionService`) would have to serialize
   them. Re-run this suite before changing the session backend.

5. **Duplicated sync/async bridge.** `governance_adk.py` carries its own copy of
   the ~40-line bridge in `diagnostics_adk.py`. Not a behavioural difference, but
   real debt: merging them would have meant editing Agent_03, which was out of
   scope. Worth hoisting into `backend/agents/adk_runtime.py` once both settle.

### One difference found and eliminated

The first draft of `compile_governance_summary` used defensive
`request.get("action_receipts") or []` / `or {}`. That **swallowed inputs the
original rejects**: legacy raises `AttributeError` on `None` stats and
`TypeError` on a `None` receipts list, while the ADK path would have returned a
clean zeroed summary. Switched to indexed access; the three identical failure
modes are now verified by probe.

## Coverage gaps — stated, not papered over

- Three fixtures, as specified. The seven probe cases above are verified but not
  locked by a golden; a regression in those would not be caught by CI.
- Agent_05 is exercised in isolation. The full `AgenticOrchestrationPipeline` is
  not run (it needs `sklearn` and `duckdb`, absent from `.venv-test`), so the
  Agent_04 → Agent_05 handoff is covered only by fixtures shaped like Agent_04's
  real receipt output, not by the live wiring.

## Pre-existing defects preserved deliberately

Fixing any of these would have broken golden equivalence. They are carried over
verbatim and flagged here instead. For an **audit** agent, the first two are the
consequential ones.

1. **The audit status is hardcoded.** `"status": "COMPLIANT_AND_VERIFIED"` is
   written for every receipt regardless of that receipt's own `status`. A
   `PENDING_USER_APPROVAL` action — staged and never executed — is recorded in
   the "tamper-evident audit trail" as verified. Captured in golden 02, where the
   staged receipt's audit entry reads `COMPLIANT_AND_VERIFIED`.

2. **The SLA check is pure arity and cannot detect a failed remediation.**
   `sla_pass = len(diagnostics) == len(action_receipts)` never inspects whether
   the actions succeeded. In manual-approval mode Agent_04 emits exactly one
   receipt per diagnostic ([orchestrator.py:485-495](../backend/agents/orchestrator.py)),
   so a run in which **nothing was executed** still grades `100% SLA COMPLIANT`
   at `100.0%` health. Combined with defect 1, a fully-staged run is
   indistinguishable in the audit record from a fully-executed one.

3. **An empty run grades as fully compliant.** `0 == 0` is true, so a run that
   detected nothing reports `100% SLA COMPLIANT`. Defensible, but it means the
   metric cannot distinguish "healthy" from "did not run". Golden 03.

4. **Nothing is tamper-evident.** The node description promises "tamper-evident
   audit records" and the insight line claims them, but no hash, signature or
   chaining is computed anywhere in Agent_05 — audit entries carry only
   `audit_id`, `timestamp`, `record_id`, `action`, `status`, `risk_mitigated_usd`.
   (Agent_04 and the simulator do compute SHA-256 receipts; Agent_05 does not
   carry them through.)

5. **`total_saved_risk_usd` changes JSON type with the data.** `sum()` over an
   empty sequence returns int `0`, not `0.0`, so an empty run emits an integer
   where every other run emits a float. Visible in golden 03.

## Running

```bash
.venv-test/bin/pytest                                   # all 43
.venv-test/bin/pytest tests/test_agent05_governance_golden.py   # Agent_05 only
UPDATE_GOLDEN=1 .venv-test/bin/pytest                   # regenerate, review the diff
```
