# Agent_04 (Autonomous Remediation) — Google ADK migration

Status: **implemented behind `ADK_REMEDIATION_ENABLED`, default false.**
Scope: Agent_04 only. The earlier Agent_03 and Agent_05 migrations were left
untouched; Agents 01 and 02 and `AgenticOrchestrationPipeline` were not modified.

Same premise correction as before: there is no LangGraph in this repository — see
[docs/01-agent03-adk-migration.md](01-agent03-adk-migration.md).

## What changed

| File | Change |
|---|---|
| `backend/agents/remediation_adk.py` | New. Agent_04 on the ADK runtime. |
| `backend/agents/orchestrator.py` | `_adk_remediation_enabled()` helper; `_dispatch_via_adk` method; a dispatch guard on the existing loop. All inside `AutonomousRemediationAgent`. |
| `tests/conftest.py` | `frozen_clock` now also freezes clock-reading ADK modules (see below). |
| `tests/test_agent04_remediation_golden.py`, `tests/fixtures/agent04/`, `tests/golden/agent04/` | New. |

## Design: the clock lives here, unlike the other two

`diagnostics_adk.py` and `governance_adk.py` deliberately read **no** clock —
every wall-clock value is produced by the orchestrator and passed in, so both
paths share one clock and equivalence is assertable.

**Agent_04 cannot do that.** The original samples the clock *once per receipt,
inside the loop*:

```python
"action_id": f"ACT_{item_id}_{int(time.time()*1000)%100000}",
"timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
```

Hoisting those into the wrapper would change *when* they are sampled. So
`remediation_adk.py` reads the clock itself, at the same points and in the same
order (action_id before timestamp), and `tests/conftest.py` freezes that module
to the same constants as the orchestrator. One logical clock in tests; identical
sampling points in production.

Otherwise the shape matches the other two: a deterministic ADK `BaseAgent` with a
code-driven `_run_async_impl`, rules reimplemented independently of the legacy
loop (sharing them would make the equivalence assertion vacuous) and registered
as `FunctionTool`s in `REMEDIATION_TOOLS` so an `LlmAgent` can later *choose*
between dispatching and staging rather than following a fixed branch.

## Test strategy

`tests/test_agent04_remediation_golden.py` — 24 of the suite's 67 tests.

Golden output captures the returned receipt list and the mutated `AgentNode`.
Note `output_payload` stores `round(total, 2)` while `insights` formats the
**unrounded** accumulator; both are compared.

| Fixture | Covers |
|---|---|
| `01_auto_execute_dispatch` | Auto branch, 4 diagnostics: risk accumulation, the `.get(financial_risk_usd, 0.0)` default, fractional risks that make `round(total, 2)` differ from the raw sum, and two diagnostics sharing one id. |
| `02_staged_for_manual_approval` | Manual branch: `PENDING_USER_APPROVAL`, every receipt banks `0.0` despite real risks, total `0.0`. |
| `03_no_diagnostics_to_action` | Empty path: no receipts, `$0.00` insight formatting of an untouched accumulator. |

Goldens were generated from the legacy path **before** `remediation_adk.py`
existed and have not been regenerated. Verified by SHA-256; all nine goldens
across the three migrated agents still match their original baselines.

Tests that keep the equivalence claim from being vacuous:

- `test_adk_path_is_actually_exercised` — spies on `run_remediation`.
- `test_legacy_path_does_not_require_google_adk` — blocks the import.
- `test_remediation_flag_is_independent_of_other_agent_flags` — three flags now
  live in one module; pins that they are separate.
- `test_auto_execute_flag_flips_both_branches` — the same input flipped between
  modes must produce the two different outcomes, so a path that ignored
  `auto_execute` could not pass.
- `test_malformed_diagnostic_fails_identically_on_both_paths` — parametrized over
  the required keys; both paths must raise the same `KeyError`.
- `test_adk_path_works_inside_a_running_event_loop` — the real call site.

## Behavioural differences that could not be eliminated

**No output difference was found.** Identical across the 3 fixtures, the 2
malformed-diagnostic cases, and 11 out-of-band probes (unknown extra keys, `None`
risk in both modes, `None` diagnostics, integer id, integer risk, quotes and
non-ASCII in action names, truthy/falsy non-bool `auto_execute`, float-precision
accumulation, and a three-way id collision) — including two cases where both
paths raise the identical exception.

1. **Dependency and failure mode.** Flag-on requires `google-adk`, deliberately
   absent from `requirements.txt` (flag defaults false, import is lazy). **Add it
   there before enabling the flag in any environment.**

2. **Latency, and therefore `duration_ms` in production.** Session per
   invocation, event loop, plus a thread hop when called from an `async def`
   handler. Frozen to 0.0 in tests; nothing branches on it.

3. **Per-receipt log timestamps are stamped later on the ADK path.** The legacy
   loop calls `self.node.log(...)` *between* receipts, so each log line carries
   the instant that receipt was dispatched. The ADK path returns log strings and
   the wrapper stamps them all after the invocation returns. Under the frozen
   clock these are identical, and the log **text** is identical either way — but
   in production the ADK path's per-receipt log timestamps will cluster at the
   end of dispatch rather than spreading across it. Cosmetic, affects only the
   `[HH:MM:SS.mmm]` prefix in `node.logs`.

4. **ADK logger side-channel.** ADK emits its own logger output, including one
   "App name mismatch" warning per process.

5. **Session-state serializability is untested beyond `InMemorySessionService`.**
   Diagnostics cross ADK session state; the in-memory service does not serialize
   them. Re-run this suite before changing the session backend.

6. **The sync/async bridge is now duplicated three times** — `diagnostics_adk`,
   `governance_adk`, `remediation_adk`. Not a behavioural difference, but real
   debt. Merging would have meant editing Agents 03 and 05, out of scope here.
   All three should move to `backend/agents/adk_runtime.py`.

## Coverage gaps — stated, not papered over

- Three fixtures, as specified. The 11 probe cases are verified but not locked by
  a golden, so a regression in those would not be caught by CI.
- Agent_04 is exercised in isolation; the full pipeline needs `sklearn` and
  `duckdb`, absent from `.venv-test`.

## Pre-existing defects preserved deliberately

Fixing these would have broken golden equivalence. Carried over verbatim.

1. **`action_id` is not unique — and the collision is reachable in production.**
   `f"ACT_{item_id}_{int(time.time()*1000)%100000}"` has two problems:

   - Every receipt built in the same millisecond gets the same suffix. Verified
     under a **real** clock (not the frozen one): five same-id diagnostics
     dispatched in one loop produced **one** distinct `action_id`, not five.
   - The suffix is milliseconds modulo 100000, so it rolls over every 100
     seconds — ids are not unique across runs either.

   This is reachable because Agent_03 derives its `id` from `campaign_id`, and
   one campaign can have several anomalous rows. Golden 01 captures it:
   `ACT_CMP_0001_0` appears twice for two genuinely different actions
   ("Pause Campaign Ad Budget" and "Inspect Destination URL Health").

   It propagates: Agent_05 builds `audit_id = f"AUDIT_{r['action_id']}"`, so the
   "tamper-evident" audit trail ends up with duplicate primary keys.

2. **Mitigated risk is booked at dispatch, never confirmed.** A receipt claims
   the diagnostic's full `financial_risk_usd` as mitigated the moment the action
   is "executed". Nothing verifies the action succeeded — and per the baseline
   gap analysis (claim 7) nothing actually calls an ad platform, so "executing"
   changes an in-memory string. `total_mitigated_risk_usd` is a claim, not a
   measurement.

3. **Staged runs still emit one receipt per diagnostic.** Necessary for the
   `PENDING_USER_APPROVAL` flow, but it is the mechanism behind the Agent_05
   defect where a fully-staged run — nothing executed — grades `100% SLA
   COMPLIANT`. See [docs/02-agent05-adk-migration.md](02-agent05-adk-migration.md),
   defect 2.

## Running

```bash
.venv-test/bin/pytest                                            # all 67
.venv-test/bin/pytest tests/test_agent04_remediation_golden.py   # Agent_04 only
UPDATE_GOLDEN=1 .venv-test/bin/pytest                            # regenerate, review the diff
```
