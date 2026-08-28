# AnomAI — Baseline Gap Analysis

Repository root analyzed: `anomai-hackathon/` (backend = FastAPI/DuckDB/scikit-learn Python app; frontend = Next.js 16 app in `frontend/`). All paths below are relative to this root. All line numbers verified by direct file inspection on 2026-08-27; anything not directly verifiable is marked UNVERIFIED.

---

## 1. DEPENDENCY INVENTORY

### 1.1 Python (backend) — declared in `requirements.txt`

`requirements.txt` pins **no versions** (bare package names only, `requirements.txt:1-7`). No lockfile, `Pipfile`, or `pyproject.toml` exists anywhere in the repo, and no `venv/`/`node_modules` with resolved versions was present in the delivered archive. Exact installed versions are therefore **UNVERIFIED** for every Python package below.

| Dependency | Version | Most important usage (file:line) | Status |
|---|---|---|---|
| fastapi | UNVERIFIED (unpinned, `requirements.txt:1`) | `backend/main.py:1` (`from fastapi import FastAPI, Request`), `backend/main.py:23` (`app = FastAPI(...)`) | Used — the entire API surface is FastAPI route handlers in `backend/main.py` |
| uvicorn[standard] | UNVERIFIED (unpinned, `requirements.txt:2`) | `backend/run_backend.sh:5` and `run_backend.sh:31` — invoked as a CLI process (`uvicorn backend.main:app ...`); never imported in Python source | Used (as process runner only) |
| pydantic | UNVERIFIED (unpinned, `requirements.txt:3`) | `backend/schemas/models.py:1` (`from pydantic import BaseModel`); all 9 request schemas in that file subclass it | Used |
| pandas | UNVERIFIED (unpinned, `requirements.txt:4`) | `backend/ml_models/isolation_forest.py:5`; `DataFrame` operations run through most of `backend/` | Used |
| scikit-learn | UNVERIFIED (unpinned, `requirements.txt:5`) | `backend/ml_models/isolation_forest.py:6` (`from sklearn.ensemble import IsolationForest`), model fit at `isolation_forest.py:39-46` | Used |
| duckdb | UNVERIFIED (unpinned, `requirements.txt:6`) | `backend/main.py:8`; see full call-site inventory in §2 Table A | Used |
| requests | UNVERIFIED (unpinned, `requirements.txt:7`) | — | **UNUSED.** No `import requests` exists anywhere in the codebase (repo-wide search of all `.py` files, excluding `__pycache__`, returns zero matches). `backend/integrations/live_fetcher.py:5` performs its HTTP calls with the standard-library `urllib.request` instead. |

**Imported but not declared** (works only because `pandas` transitively pulls it in; version UNVERIFIED):

| Dependency | Most important usage (file:line) | Status |
|---|---|---|
| numpy | `backend/agents/orchestrator.py:19` (`import numpy as np`, used at `orchestrator.py:127-131`); also `backend/integrations/live_fetcher.py:8`, `backend/database/generate_data.py:3` | Used, but **undeclared** — absent from `requirements.txt:1-7` |

**Referenced but not installed** (guarded by `try/except ImportError`, so the app runs without them but the guarded code paths are non-functional):

| Dependency | Guard location | What breaks without it |
|---|---|---|
| `vertexai` / `google-cloud-aiplatform` | `backend/integrations/gemini.py:11-16` (`try: import vertexai ... except ImportError: VERTEX_AVAILABLE = False`) | `analyze_anomalies_with_gemini()` (`gemini.py:19-52`) returns `"Error: vertexai package not installed."` (`gemini.py:22`). This function is dead code regardless — see §3. |
| `google-cloud-bigquery` | `backend/ml_models/bqml.py:20-24` | `run_daily_pipeline()` (`bqml.py:84-130`) short-circuits at `bqml.py:93-95`. The entire `bqml.py` module is dead code — see §3. |

### 1.2 Node/npm (frontend) — resolved versions from `frontend/pnpm-lock.yaml`

| Dependency | Version | Most important usage (file:line) | Status |
|---|---|---|---|
| next | 16.3.1 | `frontend/src/app/layout.tsx` (root App Router layout); routing/build framework for the whole app | Used |
| react / react-dom | 19.2.8 | Used throughout `frontend/src/**` | Used |
| swr | 2.5.1 | `frontend/src/components/Dashboard.tsx:9` (`import useSWR from "swr"`), polling at `Dashboard.tsx:594-595` | Used |
| framer-motion | 13.1.0 | `frontend/src/components/Dashboard.tsx:10` (`import { motion, AnimatePresence } from "framer-motion"`) | Used |
| lucide-react | 1.32.0 | `frontend/src/components/Dashboard.tsx:14-21` (icon import block) | Used |
| recharts | 3.10.1 | `frontend/src/components/Dashboard.tsx:11-13` (chart component import block) | Used |
| next-themes | 0.4.6 | `frontend/src/components/ThemeProvider.tsx:4` | Used |
| clsx | 2.1.1 | `frontend/src/lib/utils.ts:1`, feeding the `cn()` helper (`utils.ts:4-6`) | Used — `cn()` is invoked from `frontend/src/components/magicui/text-animate.tsx:180` etc., which is rendered via `HeroSection.tsx` |
| tailwind-merge | 3.6.0 | `frontend/src/lib/utils.ts:2` | Used |
| tw-animate-css | 1.4.0 | `frontend/src/app/globals.css:2` (`@import "tw-animate-css";`) | Used |
| @base-ui/react | 1.7.0 | `frontend/src/components/ui/button.tsx:1`, `ui/badge.tsx:1-2`, `ui/tabs.tsx:3`, `ui/scroll-area.tsx:4` | **Effectively unused.** Its only 4 consumers (`components/ui/button.tsx`, `badge.tsx`, `tabs.tsx`, `scroll-area.tsx`) are themselves never imported anywhere in `frontend/src` — see §3. |
| class-variance-authority | 0.7.1 | `frontend/src/components/ui/button.tsx:2`, `ui/badge.tsx:3`, `ui/tabs.tsx:4` | **Effectively unused** — same dead-code chain as `@base-ui/react` above. |
| shadcn | 4.18.0 | `frontend/components.json` (CLI config only) | **Unused at runtime.** Zero `import` statements from `"shadcn"` anywhere in `frontend/src` (verified by search). It is a code-generation CLI, not a runtime library, and is listed under `dependencies` (`frontend/package.json:22`) rather than `devDependencies` (`frontend/package.json:28-37`). |
| tailwindcss-animate | 1.0.7 | — | **UNUSED.** Zero references anywhere in `frontend/src` or config files (verified by search); superseded by `tw-animate-css` above, which is the package actually imported. |

Build-only devDependencies (`typescript`, `eslint`, `eslint-config-next`, `tailwindcss`, `@tailwindcss/postcss`, `@types/*`) are excluded from this table — they are toolchain, not runtime, dependencies (`frontend/package.json:28-37`).

### 1.3 Minor unused import

`backend/main.py:1` imports `Request` from `fastapi` (`from fastapi import FastAPI, Request`); `Request` is never referenced again in `backend/main.py` (verified — the only other matches of the string `Request` in that file are the Pydantic request-model class names imported at `main.py:17-21`).

---

## 2. MIGRATION CALL SITES

### Table A — DuckDB call sites

| file:line | What it does | Hot-path or historical |
|---|---|---|
| `backend/main.py:129` | `duckdb.query(sql).to_df()` — executes a user-submitted, arbitrary SQL string (with CSV filenames substituted for resolved paths at `main.py:125-128`) inside `POST /api/run_custom_query` (`main.py:120-140`) | **Hot-path.** Triggered on demand from the frontend SQL console, `frontend/src/components/Dashboard.tsx:1289` |
| `backend/main.py:243-345` | Opens `conn = duckdb.connect()` (`main.py:243`) and runs 5 aggregation queries against the resolved CSV path: total KPIs (`main.py:245-255`), hourly time series (`267-278`), per-channel summary (`282-300`), per-campaign summary (`303-317`), and anomaly-type bifurcation (`320-327`) — all inside `GET /api/data` | **Hot-path.** This endpoint is polled every 3 seconds via `useSWR(..., { refreshInterval: 3000 })` at `frontend/src/components/Dashboard.tsx:594` |
| `backend/agents/orchestrator.py:177` | `TelemetryIngestionAgent._load_local_csv()` loads up to 5,000 rows via `duckdb.query(f"SELECT * FROM '{target_path}' LIMIT 5000").to_df()` | **Hot-path.** Runs on every call to `run_agentic_flow()`, i.e. every `POST /api/orchestrate_agents` (`main.py:51-84`) and every uncached `GET /api/agent_flow_status` (`main.py:392-401`) |
| `backend/simulator/engine.py:77` | `_load_csv_records()` opens `conn = duckdb.connect()` and loads the entire brand CSV into `self.csv_records`, used to seed and replay the live simulator stream | **Hot-path relative to the simulator's lifecycle.** Runs once at process start via the module-level singleton `SIMULATOR = CampaignSimulator()` (`engine.py:1003`), and again on every brand switch via `switch_account()` (`engine.py:607-613`), which is called from `POST /api/switch_account` (`main.py:160-164`) |
| `backend/ml_models/isolation_forest.py:20` | `load_data()` loads up to 1,000 rows via `duckdb.query(f"SELECT * FROM '{csv_path}' LIMIT 1000").to_df()`, feeding `detect_anomalies()` (`isolation_forest.py:23-53`) | **Hot-path.** Called as `load_dataset(dataset)` inside `GET /api/data` (`main.py:349`) |
| `backend/database/generate_data.py:114-118` | `save_to_duckdb_and_csv()` opens `duckdb.connect(full_db)` (`generate_data.py:114`) and writes the synthetic dataset into a persisted `client_<brand>.duckdb` file (`generate_data.py:115-117`) | **Historical/offline only.** Invoked solely by the standalone script `backend/generate_data.sh:5` (`python backend/database/generate_data.py`). No request-serving code path ever opens the resulting `.duckdb` files — every other DuckDB call site above queries the `.csv` files directly with an ephemeral in-memory connection (verified: the only occurrences of the string `.duckdb` anywhere in `backend/**/*.py` are the `db_path` config values and the write path in `generate_data.py:12,21,30,106-118`). |

### Table B — LangGraph constructs

**Verified absent.** A case-insensitive, repo-wide search for `langgraph`, `langchain`, `StateGraph`, `add_node`, and `add_edge` across every `.py`, `.md`, `.txt`, `.ts`, and `.tsx` file returns **zero matches**. Neither `langgraph` nor `langchain` appears in `requirements.txt:1-7`, and no `pyproject.toml`, `Pipfile`, or `poetry.lock` exists anywhere in the repository. The "5-agent pipeline" described in the docs (`DATASET_ARCHITECTURE_AND_FORMULAS.md:85-101`, labeled "Multi-Agent Execution Lifecycle (DAG)") is hand-written sequential Python — not a LangGraph `StateGraph` and not backed by the LangGraph library at all.

The table below lists the actual constructs that stand in for LangGraph's nodes/edges/state:

| Construct | file:line | Description |
|---|---|---|
| `AgentNode` class (generic per-agent state object) | `backend/agents/orchestrator.py:36-80` | Holds `status`, `duration_ms`, `input_payload`, `output_payload`, `logs`, `insights` — the closest analog to a LangGraph node's state, but it is a plain Python class with no graph runtime attached |
| Node 1: `TelemetryIngestionAgent` | `backend/agents/orchestrator.py:83-186` (node instantiated `83-93`, `.execute()` at `95-156`) | "Agent_01_Ingestion" |
| Node 2: `AnomalyDetectionAgent` | `backend/agents/orchestrator.py:189-247` (node `189-199`, `.execute()` `201-247`) | "Agent_02_ML_Detector" |
| Node 3: `RootCauseDiagnosticsAgent` | `backend/agents/orchestrator.py:250-384` (node `250-260`, `.execute()` `262-384`) | "Agent_03_AI_Diagnostics" |
| Node 4: `AutonomousRemediationAgent` | `backend/agents/orchestrator.py:387-461` (node `387-397`, `.execute()` `399-461`) | "Agent_04_Remediation" |
| Node 5: `AuditGovernanceAgent` | `backend/agents/orchestrator.py:464-534` (node `464-474`, `.execute()` `476-534`) | "Agent_05_Governance" |
| "Edges" (inter-agent messages) | `emit_message()` defined `orchestrator.py:548-556`; called at `568-573`, `577-582`, `587-592`, `597-602`, `607-612`, `621-626` | Appends a log-style dict (`sender`, `recipient`, `message`, `payload_summary`) to a list. This is a logging call, not a control-flow edge — it does not route data or decide which node runs next. |
| The actual executor (function of the "graph") | `AgenticOrchestrationPipeline.run_pipeline()`, `orchestrator.py:558-650` | Five `self.agentN.execute(...)` calls made unconditionally, one after another (`576`, `585`, `595`, `605`, `615-620`). No conditional edges, no branching, no cycles, no persisted/checkpointed state between calls. |
| Top-level entry point | `run_agentic_flow()`, `orchestrator.py:653-666` | Instantiates `AgenticOrchestrationPipeline` and calls `run_pipeline()` |
| Second, independent "5 agents" representation | `backend/simulator/engine.py:884-930` | A hardcoded Python list of 5 dicts (`"1. Telemetry Ingestion"` … `"5. SLA & Governance"`) built inside `get_full_state()`, with `status`/`detail` fields derived from the simulator's own tick state (`engine.py:891-929`). This is **not** produced by `AgenticOrchestrationPipeline` and does not call any of the `orchestrator.py` classes — it is a second, unrelated hardcoding of the same "5 agents" concept, driving the `/admin/simulator` view (`frontend/src/components/SimulatorView.tsx`) independently of `/admin/orchestration`. |

---

## 3. DEAD CODE

Each item below is conservative: it lists the search performed and what it returned, not an inference.

| Item | Evidence |
|---|---|
| `backend/ml_models/bqml.py` (entire module, 153 lines) | Repo-wide search for `bqml` (excluding the file itself and `__pycache__`) returns only `backend/schemas/models.py:7` (an unused request field, see below) — no file imports `backend.ml_models.bqml` or calls any of `train_bqml_model`, `detect_anomalies`, or `run_daily_pipeline`. |
| `OrchestrateRequest.use_bqml` field | `backend/schemas/models.py:7` (`use_bqml: bool = False`). Not read anywhere in `backend/main.py:51-84` (`orchestrate_agents`, the only handler for this schema), and never sent by the frontend — `frontend/src/components/Dashboard.tsx:1308-1312` posts only `{ dataset, contamination }` to `/api/orchestrate_agents`. |
| `analyze_anomalies_with_gemini()` and `main()` in `backend/integrations/gemini.py` | `gemini.py:19-52` and `gemini.py:55-64`. `backend/main.py:16` imports only `get_ai_diagnostic` from this module (`from backend.integrations.gemini import get_ai_diagnostic`); a repo-wide search for `analyze_anomalies_with_gemini` finds only its own definition and its call inside `gemini.py`'s own `main()`, which itself is guarded by `if __name__ == "__main__":` (`gemini.py:66-67`) and is not invoked by any FastAPI route or by `backend/agents/orchestrator.py`. |
| `GET /api/query_logs` route, and the `EXECUTION_LOG`/`log_execution()` mechanism that feeds it | Route: `backend/main.py:403-405`. Producer: `log_execution()` (`main.py:39-49`), called at `main.py:78-83`, `102`, `131`, `139`, `414`, `416`. A search of `frontend/src/**` for `query_logs` returns zero matches — no frontend code ever fetches this endpoint, so the log data it returns is never displayed. |
| `frontend/src/components/ui/badge.tsx`, `button.tsx`, `card.tsx`, `scroll-area.tsx`, `table.tsx`, `tabs.tsx`, `textarea.tsx` (7 files) | A search of every `.tsx`/`.ts` file under `frontend/src` for imports of `components/ui/badge`, `.../button`, `.../card`, `.../scroll-area`, `.../table`, `.../tabs`, `.../textarea` returns zero results outside the files' own declarations. These are shadcn-generated primitives with no inbound references anywhere in the app; `Dashboard.tsx` and `SimulatorView.tsx` render raw HTML elements with Tailwind classes instead. |
| `frontend/src/components/magicui/shimmer-button.tsx` | Defines and exports `ShimmerButton` (`shimmer-button.tsx:16-68`). A search of `frontend/src` for `shimmer-button` or `ShimmerButton` returns only this file's own definition — no importer. |
| `client_nike.duckdb`, `client_apple.duckdb`, `client_spotify.duckdb` | Written only by `backend/database/generate_data.py:114-118` (see Table A). No other file in the repo references a `.duckdb` path for reading; every runtime DuckDB call (Table A, rows 1-5) queries the `.csv` files directly. |

---

## 4. GAP TABLE vs PROBLEM STATEMENT

Problem statement, broken into individual claims:

| # | Claim | Feature in this repo that answers it | file:line evidence | Status | What would make it SOLID |
|---|---|---|---|---|---|
| 1 | Unifies cross-channel data — **paid, social, CRM, web** — that today sits in silos | None. Each "brand" (Nike/Apple/Spotify) has exactly one synthetic dataset, and every row is a single ad-campaign-telemetry schema (`record_id, timestamp, campaign_id, use_case, impressions, clicks, spend, conversions, cpa_$, revenue, bounce_rate`) — i.e. one channel type (paid ad execution), not four | Schema: `client_nike.csv:1` header row; generator: `backend/database/generate_data.py:8-36` (`BRAND_CONFIGS`, one dataset per brand, all ad-metric fields); the only external "live" fetchers pull e-commerce cart totals and crypto prices, not social/CRM/web data — `backend/integrations/live_fetcher.py:23-66` (DummyJSON carts), `live_fetcher.py:69-113` (CoinGecko prices) | **MISSING** | Real connectors (Meta/Google Ads for paid, a social-analytics API, a CRM API such as Salesforce/HubSpot, and web analytics/GA4) each landing in DuckDB with a shared dimensional model, joined and reconciled — not four re-labelings of the same ad-campaign row shape |
| 2 | Replaces "fragile spreadsheets" with automated aggregation/querying | `GET /api/data`'s DuckDB aggregation queries (KPIs, time series, channel/campaign summaries) and the interactive SQL console (`POST /api/run_custom_query`) let a user query the dataset without a spreadsheet | `backend/main.py:241-345` (aggregation queries); `backend/main.py:120-140` (`run_custom_query`); frontend SQL console: `frontend/src/components/Dashboard.tsx:1289` | **PARTIAL** | Same mechanism, pointed at the real multi-channel warehouse from claim 1 instead of a single synthetic CSV per brand |
| 3 | Cuts "massive latency in time-to-insight" | A 3-second dashboard poll and a manually steppable/"burst" simulator that replays historical rows as if they were live | Poll: `frontend/src/components/Dashboard.tsx:594-595` (`useSWR(..., { refreshInterval: 3000 })`); replay: `backend/simulator/engine.py:204-521` (`step()`), `burst()` at `engine.py:995-999` | **PARTIAL** | The 3-second refresh and DuckDB aggregation genuinely are fast; the gap is upstream — nothing here ingests a real, currently-changing external feed, so "time-to-insight" is only measured against a replayed CSV cursor, not live production data |
| 4 | Surfaces a trend/problem **before the optimization window closes** (proactive vs. reactive) | Real ML: `IsolationForest` is fit and scored against the current dataset on every load, flagging anomalous rows for review | `backend/ml_models/isolation_forest.py:38-51` (model fit/score); mirrored in the orchestrator pipeline at `backend/agents/orchestrator.py:216-221` | **PARTIAL** | The detection algorithm itself is solid and real; it is bound to demo/synthetic CSVs replayed on a fixed cursor (`backend/simulator/engine.py:384-389`, anomalies scripted to appear only at specific tick numbers) rather than to a live, continuously-arriving production feed, so it cannot yet demonstrate catching a real-world window before it closes |
| 5 | Delivers **AI-guided strategy** (root-cause reasoning, not just detection) | Docs describe a "Gemini AI Diagnostics Agent" doing LLM reasoning; the code path actually used at runtime (`RootCauseDiagnosticsAgent` / `get_ai_diagnostic`) is a fixed if/elif threshold ladder with no model call | Docs claim: `DATASET_ARCHITECTURE_AND_FORMULAS.md:90,98` ("Gemini AI Diagnostics Agent... reason over telemetry"). Actual code: `backend/agents/orchestrator.py:274-361` (deterministic `if spend > 1000 and conv == 0: ... elif clicks > 5000 ...`), and `backend/integrations/gemini.py:69-165` (`get_ai_diagnostic`, the function actually wired into `GET /api/data` at `main.py:355,358`) uses the identical if/elif pattern with no model call. The one function that does call an LLM, `analyze_anomalies_with_gemini()` (`gemini.py:19-52`), is dead code (§3) and would fail at runtime anyway since `vertexai` is not installed (`gemini.py:11-16`, `22`) | **MISSING** | Wire `analyze_anomalies_with_gemini` (or an equivalent LLM call) into the live request path that actually serves `/api/data` and `/api/orchestrate_agents`, with `vertexai`/an LLM SDK declared in `requirements.txt` and credentials configured, so root-cause text is model-generated rather than a hardcoded string template keyed off a threshold branch |
| 6 | Runs autonomous, multi-agent orchestration end-to-end (ingestion → detection → diagnosis → remediation → governance) | `AgenticOrchestrationPipeline.run_pipeline()` genuinely executes all five stages in order and returns a structured result | `backend/agents/orchestrator.py:558-650` | **PARTIAL** | The 5-stage pipeline runs end-to-end and is real, working code — but it is a fixed linear sequence with no conditional routing (Table B), and it is duplicated by a second, independent hardcoded "5 agents" view in `backend/simulator/engine.py:884-930` that the orchestrator never calls, so the two "multi-agent" surfaces in the product (`/admin/orchestration` vs `/admin/simulator`) can disagree with each other. Reconciling them into one implementation, with actual conditional/branching execution, would close this gap |
| 7 | Actions are **executed autonomously** against the real marketing stack, not just logged | `AutonomousRemediationAgent` and `CampaignSimulator.remediate()` produce structured "action receipts" (pause budget, enable bot shield, etc.) with SHA-256 hashes | `backend/agents/orchestrator.py:399-461`; `backend/simulator/engine.py:615-779` (receipt dict built at `654-672`, hash computed at `650`) | **MISSING** (for the "acts on real systems" part) | No Google Ads / Meta Ads / any ad-platform SDK or API client exists anywhere in the dependency inventory (§1) or codebase — "pausing a campaign" only flips an in-memory string (`self.active_remediation = "BUDGET_PAUSED"`, `engine.py:628`) and zeroes out simulated ticks (`engine.py:245-270`). Real remediation would require an actual ad-platform API integration behind these action codes |

