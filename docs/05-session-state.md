# Session state — read this first

Written 2026-08-28 as a handoff between context windows. It exists so a new
session can pick up without the previous conversation.

## Where things stand

**178 tests pass, 1 skipped.** Nine golden files pin agent behaviour and are
byte-identical to their original capture — if a change moves them, that is a real
regression, not a stale fixture.

```bash
.venv-test/Scripts/python -m pytest              # expect 178 passed, 1 skipped
sha256sum tests/golden/agent0*/*.json            # must not change unintentionally
```

## What exists now that did not before

| Area | State |
|---|---|
| Terraform (`infra/`) | staging + demo from one module. **Never applied to GCP.** |
| Cross-channel dataset | 4 silos with genuinely different schemas + conformer. Seeded, reproducible. |
| Correlation engine | `/api/cross_channel_incidents` — 10 correlated windows vs 19 single-silo alerts |
| Gemini | Live in both request paths via ADK. `gemini-3.6-flash`. Guardrails + fallback. |
| Agents 03/04/05 | Migrated to Google ADK behind default-off flags, proven byte-equivalent |
| Forecast detection | Two backends behind one contract: local (working) + BQML ARIMA_PLUS (**never run**) |
| Auth + RBAC | PBKDF2, HMAC tokens, all 20 API routes authenticated, per-brand row scoping |
| Demo storefront | `/storefront` — real cart/checkout that fails under injected anomalies |

## Running it

```bash
# backend
ANOMAI_AUTH_SECRET=dev-demo-secret \
  .venv-test/Scripts/python -m uvicorn backend.main:app --port 8000

# frontend
corepack pnpm@10.34.5 --dir frontend dev

# regenerate the dataset if channel_*.csv are missing
.venv-test/Scripts/python -m backend.database.generate_multichannel
```

Sign in at `/login` — `admin@anomai.io / admin` sees everything;
`nike@`, `apple@`, `spotify@` (password = brand name) each see one brand.

`.env` is gitignored and holds `GOOGLE_API_KEY` + `VERTEX_DIAGNOSTICS_ENABLED=true`.
It does not travel with the repo; recreate it.

## Two things that will trip you up

1. **Turn auto-remediate off before demoing.** It clears `active_anomaly` on the
   next tick, so injected anomalies vanish instantly.
2. **Sign in before opening `/storefront`.** It reads `/api/mock/state`, which now
   requires a token. Signed out, it says so in the banner.

## Highest-value work remaining

Ordered by rubric value. Full briefs with acceptance criteria are in the Cloud
Handoff document.

1. **Point the KPI dashboard at `normalized_metrics.csv`** — it still reads a
   single-brand CSV, so the headline screen does not show the main claim.
2. **Get one message through Pub/Sub into BigQuery** — the whole path is
   provisioned and has never carried a message. Converts the GCP story from
   designed to running.
3. **Verify ARIMA_PLUS against real BigQuery** — `bqml.py` trains on
   `daily_campaign_metrics`/`campaign_date`/`cpa`, which does not match the
   Terraform-provisioned `normalized_metrics`. One SQL edit, then a first run.
4. **Ad-platform write-back** — claim 7 of the gap analysis is still unmet.
   "Pausing a campaign" records a signed receipt but calls nothing.
5. **Fix the six preserved defects** in `docs/01`–`03` — they were kept so the
   ADK migrations could prove equivalence. That job is done.

## Working rules that produced the current state

- **Capture behaviour in a golden test first, put the change behind a
  default-off flag, then assert equivalence.** Three agents migrated with zero
  regressions this way.
- **Never edit a golden to make a test pass.** Regenerate with `UPDATE_GOLDEN=1`
  and read the diff.
- **Do not add an API route without auth.**
  `test_every_api_route_requires_authentication` is structural and will catch it.
- **Do not re-add unbacked claims.** "SOC2 Type II Certified" appeared in four
  places and was false; it and the fictional Google Ads / Meta / Cloudflare
  integrations were removed. No SOC2 audit has been performed.

## Known limits, stated plainly

- Terraform has never been applied; BQML has never executed against BigQuery.
- No outbound ad-platform calls exist.
- Auth is demo-grade: users seeded in code, no reset, no lockout, no revocation.
- The audit ledger is tamper-evident per record but not chained.
- The SQL console blocks known cross-brand datasets but DuckDB can still read
  arbitrary paths via `read_csv()`. Treat it as trusted-operator functionality.
