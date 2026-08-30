# Must precede anything that reads configuration: loads .env into os.environ for
# local runs. No-op when the file is absent (i.e. on Cloud Run).
from backend import config as _config  # noqa: F401

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.auth import assert_dataset_allowed, current_user, scope_for
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import time
from datetime import datetime
import duckdb
from typing import Dict, List, Any, Optional

# Local imports
from backend.agents.orchestrator import run_agentic_flow
from backend.integrations.live_fetcher import fetch_and_analyze_live_web_data
from backend.simulator.engine import SIMULATOR
from backend.ml_models.isolation_forest import load_data as load_dataset, detect_anomalies as process_df
from backend.integrations.gemini import get_ai_diagnostic, apply_vertex_narratives
from backend.schemas.models import (
    OrchestrateRequest, ExecuteActionRequest, RunCustomQueryRequest,
    MockInjectRequest, MockRemediateRequest, MockToggleAutoRequest,
    GuardrailsSettingsRequest, SwitchAccountRequest, StagedRemediateRequest
)

app = FastAPI(title="Anomaly Engine API")

from backend.agents import remediation_plans
from backend.routers.channels import router as channels_router
from backend.routers.auth_api import router as auth_router

app.include_router(auth_router)
app.include_router(channels_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


LATEST_AGENT_FLOW = {}
ACTIONS_TAKEN: Dict[str, str] = {}
AUDIT_LOG: List[Dict[str, Any]] = []
EXECUTION_LOG: List[Dict[str, Any]] = []

def log_execution(node, task, duration_ms, rows, status="SUCCESS"):
    EXECUTION_LOG.insert(0, {
        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
        "node": node,
        "task": task,
        "latency_ms": round(duration_ms, 2),
        "rows_processed": rows,
        "status": status
    })
    if len(EXECUTION_LOG) > 50:
        EXECUTION_LOG.pop()

@app.post("/api/orchestrate_agents")
async def orchestrate_agents(req: OrchestrateRequest, user: Dict[str, Any] = Depends(current_user)):
    # Without this an Apple marketer could POST {"dataset": "client_nike.csv"}
    # and receive Nike's diagnostics through the agent pipeline.
    assert_dataset_allowed(user, req.dataset)
    global LATEST_AGENT_FLOW
    t0 = time.time()
    
    flow_result = run_agentic_flow(
        dataset_name=req.dataset,
        contamination=req.contamination,
        auto_remediate=True,
        live_source=None
    )
    dur = (time.time() - t0) * 1000
    LATEST_AGENT_FLOW = flow_result
    FLOW_CACHE[req.dataset] = flow_result
    
    for r in flow_result.get("action_receipts", []):
        item_id = r["record_id"]
        action = r["action_name"]
        status = r["status"]
        ACTIONS_TAKEN[item_id] = f"Agent Action: {action}"
        AUDIT_LOG.append({
            "timestamp": r["timestamp"],
            "record_id": item_id,
            "action": action,
            "status": status
        })
        
    log_execution(
        "Multi-Agent Orchestrator",
        f"AgentPipeline.orchestrate(dataset='{req.dataset}', agents=5)",
        dur,
        len(flow_result.get("action_receipts", []))
    )
    return flow_result

@app.post("/api/execute_action")
async def execute_action(req: ExecuteActionRequest, user: Dict[str, Any] = Depends(current_user)):
    act = {
        "id": req.id,
        "action": req.action,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    ACTIONS_TAKEN[req.id] = f"Action Executed: {req.action}"
    AUDIT_LOG.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "record_id": req.id,
        "action": req.action,
        "status": "Executed"
    })
    # Synchronize with simulator state & log cryptographic receipt
    SIMULATOR.remediate(req.action, triggered_by="USER_OPERATOR")
    log_execution("Interactive Action Dispatcher", f"Action.execute(record_id={req.id}, action='{req.action}')", 1.5, 1)
    return {"status": "success", "action": act, "sim_state": SIMULATOR.get_full_state()}

def _resolve_csv_path(dataset_name: str) -> str:
    candidate_paths = [
        dataset_name,
        os.path.join("..", dataset_name),
        os.path.join(os.path.dirname(__file__), "..", dataset_name),
        os.path.join(os.path.dirname(__file__), "..", "..", dataset_name),
        os.path.abspath(os.path.join(os.getcwd(), dataset_name)),
        "client_nike.csv",
        os.path.join("..", "client_nike.csv")
    ]
    for p in candidate_paths:
        if os.path.exists(p):
            return os.path.abspath(p)
    return dataset_name

@app.post("/api/run_custom_query")
async def run_custom_query(req: RunCustomQueryRequest, user: Dict[str, Any] = Depends(current_user)):
    t0 = time.time()

    # The console substitutes real paths for dataset names, so without this an
    # Apple marketer could SELECT straight out of client_nike.csv.
    #
    # LIMITATION, stated plainly: this blocks the known dataset names, but DuckDB
    # can still read arbitrary paths via read_csv('...'). Treat the SQL console as
    # trusted-operator functionality until it runs against a restricted BigQuery
    # role instead of the local filesystem.
    permitted = set(scope_for(user)["datasets"])
    for name in ["client_nike.csv", "client_apple.csv", "client_spotify.csv"]:
        if name in req.sql and name not in permitted:
            raise HTTPException(
                status_code=403,
                detail=f"'{name}' belongs to another brand. Your account can query: {sorted(permitted)}.",
            )

    try:
        sql = req.sql
        for name in ["client_nike.csv", "client_apple.csv", "client_spotify.csv", "dataset.csv"]:
            if name in sql:
                resolved = _resolve_csv_path(name)
                sql = sql.replace(f"'{name}'", f"'{resolved}'").replace(f'"{name}"', f"'{resolved}'")
        res_df = duckdb.query(sql).to_df()
        dur = (time.time() - t0) * 1000
        log_execution("Interactive DuckDB SQL", req.sql, dur, len(res_df))
        return {
            "status": "success",
            "duration_ms": round(dur, 2),
            "records": res_df.to_dict(orient="records")
        }
    except Exception as e:
        dur = (time.time() - t0) * 1000
        log_execution("Interactive DuckDB SQL", req.sql, dur, 0, status="ERROR")
        return {"status": "error", "message": str(e)}

@app.post("/api/mock/inject")
async def mock_inject(req: MockInjectRequest, user: Dict[str, Any] = Depends(current_user)):
    return SIMULATOR.inject_anomaly(req.scenario)

@app.post("/api/mock/reset")
async def mock_reset(user: Dict[str, Any] = Depends(current_user)):
    ACTIONS_TAKEN.clear()
    AUDIT_LOG.clear()
    DATA_CACHE.clear()
    return SIMULATOR.reset_baseline()

@app.post("/api/mock/remediate")
async def mock_remediate(req: MockRemediateRequest, user: Dict[str, Any] = Depends(current_user)):
    return SIMULATOR.remediate(req.action_code, triggered_by=req.triggered_by, alert_id=req.alert_id, campaign_id=req.campaign_id)

# (expires_at_epoch, payload). Previously an unbounded dict with no expiry,
# which froze /api/data on its first response for the life of the process.
DATA_CACHE: Dict[str, Any] = {}
DATA_CACHE_TTL_SECONDS = float(os.environ.get("ANOMAI_DATA_CACHE_TTL", "20"))
FLOW_CACHE: Dict[str, Any] = {}

# --- Staged remediation (ANOMAI_APPROVAL_FLOW_ENABLED, default off) ----------
#
# The one-click path above stays exactly as it was. These two routes add a
# review step in front of it: the operator is shown the discrete steps the
# agent would take, approves a subset, and only then does anything run.
#
# Both 404 when the flag is off, so with the default configuration the feature
# is not merely hidden in the UI -- it is not reachable.


def _require_approval_flow() -> None:
    if not remediation_plans.approval_flow_enabled():
        raise HTTPException(
            status_code=404,
            detail="Staged remediation is disabled. Set ANOMAI_APPROVAL_FLOW_ENABLED=1 to enable it.",
        )


@app.get("/api/remediation_plan")
async def get_remediation_plan(
    action_code: str = "PAUSE_BUDGET",
    alert_id: Optional[str] = None,
    campaign_id: Optional[str] = None,
    user: Dict[str, Any] = Depends(current_user),
):
    """The steps Agent_04 would take for this action code, for operator review."""
    _require_approval_flow()
    return remediation_plans.plan_for(
        action_code, {"alert_id": alert_id, "campaign_id": campaign_id}
    )


@app.post("/api/mock/remediate_staged")
async def mock_remediate_staged(
    req: StagedRemediateRequest, user: Dict[str, Any] = Depends(current_user)
):
    """Execute an operator-approved subset of a remediation plan.

    The simulator is only advanced when at least one write was approved. A
    review where every write was declined still produces a ledger entry -- the
    decision not to act is itself worth recording -- but leaves the incident
    open rather than marking it mitigated.
    """
    _require_approval_flow()
    try:
        result = remediation_plans.execute_plan(
            req.action_code,
            req.approved_steps,
            {"alert_id": req.alert_id, "campaign_id": req.campaign_id},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    approver = user.get("email") or "unknown"

    if result["state_changing"]:
        state = SIMULATOR.remediate(
            req.action_code,
            triggered_by=req.triggered_by,
            alert_id=req.alert_id,
            campaign_id=req.campaign_id,
        )
        # Annotate the receipt the simulator just wrote with what was actually
        # approved, so the ledger records the review and not just the outcome.
        receipt = SIMULATOR.latest_receipt
        if receipt is not None:
            receipt["approval"] = {
                "mode": "staged_review",
                "approved_by": approver,
                "steps_executed": result["executed"],
                "steps_declined": result["declined"],
                "writes_executed": result["writes_executed"],
                "high_risk_executed": result["high_risk_executed"],
                "declined_steps": [
                    s["id"] for s in result["steps"] if s["outcome"] == "skipped"
                ],
                "simulated": True,
            }
    else:
        state = SIMULATOR.get_full_state()

    log_execution(
        "Staged Remediation",
        f"Plan.execute(action={req.action_code}, approved={result['executed']}/"
        f"{result['executed'] + result['declined']})",
        result.get("executed", 0) * 0.4,
        result.get("executed", 0),
    )

    return {
        "status": "success",
        "approved_by": approver,
        "result": result,
        "sim_state": state,
    }


@app.post("/api/switch_account")
async def switch_account_endpoint(req: SwitchAccountRequest, user: Dict[str, Any] = Depends(current_user)):
    # The simulator is shared process state, so switching it to another brand
    # would expose that brand's stream to everyone currently connected.
    allowed_brands = scope_for(user)["brands"]
    if req.account not in allowed_brands:
        raise HTTPException(
            status_code=403,
            detail=f"Your account is scoped to {', '.join(allowed_brands) or 'no brands'}.",
        )
    DATA_CACHE.clear()
    FLOW_CACHE.clear()
    return SIMULATOR.switch_account(req.account)

@app.post("/api/mock/purchase")
@app.post("/api/mock/checkout")
async def mock_purchase(user: Dict[str, Any] = Depends(current_user)):
    return SIMULATOR.simulate_purchase()

@app.post("/api/mock/burst")
async def mock_burst(count: int = 25, user: Dict[str, Any] = Depends(current_user)):
    return SIMULATOR.burst(count)

@app.post("/api/mock/toggle_auto")
async def mock_toggle_auto(req: MockToggleAutoRequest, user: Dict[str, Any] = Depends(current_user)):
    if req.enabled is not None:
        enabled = req.enabled
    else:
        enabled = not SIMULATOR.auto_remediate_enabled
    SIMULATOR.auto_remediate_enabled = enabled
    return SIMULATOR.get_full_state()

@app.post("/api/settings/guardrails")
async def update_guardrails(req: GuardrailsSettingsRequest, user: Dict[str, Any] = Depends(current_user)):
    if req.execution_mode:
        SIMULATOR.execution_mode = req.execution_mode
    if req.burn_threshold is not None:
        SIMULATOR.burn_threshold = req.burn_threshold
    if req.auto_pause_500 is not None:
        SIMULATOR.auto_pause_500 = req.auto_pause_500
    if req.quarantine_proxy is not None:
        SIMULATOR.quarantine_proxy = req.quarantine_proxy
    if req.cpa_ceiling_cap is not None:
        SIMULATOR.cpa_ceiling_cap = req.cpa_ceiling_cap
    
    return {
        "status": "success",
        "execution_mode": SIMULATOR.execution_mode,
        "burn_threshold": SIMULATOR.burn_threshold,
        "auto_pause_500": SIMULATOR.auto_pause_500,
        "quarantine_proxy": SIMULATOR.quarantine_proxy,
        "cpa_ceiling_cap": SIMULATOR.cpa_ceiling_cap
    }

@app.get("/api/data")
async def get_data(
    dataset: str = "client_nike.csv",
    contamination: float = 0.05,
    user: Dict[str, Any] = Depends(current_user),
):
    # Server-side scoping. A marketer scoped to Apple asking for Nike's dataset
    # gets a 403 here, whatever the browser believes about its own role.
    assert_dataset_allowed(user, dataset)

    cache_key = f"{dataset}_{contamination:.2f}"
    cached_entry = DATA_CACHE.get(cache_key)
    if cached_entry is not None and (time.time() - cached_entry[0]) > DATA_CACHE_TTL_SECONDS:
        # DATA_CACHE had no expiry at all, so the first response was frozen for
        # the life of the process: the dashboard polled every 3 seconds and got
        # byte-identical bytes forever. A TTL makes it actually live.
        DATA_CACHE.pop(cache_key, None)
        cached_entry = None

    if cached_entry is not None:
        cached = cached_entry[1]
        # DATA_CACHE is permanent and never invalidated, so without this the
        # very first response is frozen forever. Gemini narratives arrive
        # asynchronously a few seconds after that first poll, so re-apply them
        # on the way out. This is a cache read only -- it never calls the model.
        apply_vertex_narratives(cached.get("diagnostics") or [])
        return cached

    candidate_paths = [
        dataset,
        os.path.join("..", dataset),
        os.path.join(os.path.dirname(__file__), "..", dataset),
        os.path.join(os.path.dirname(__file__), "..", "..", dataset),
        os.path.abspath(os.path.join(os.getcwd(), dataset)),
        "client_nike.csv",
        os.path.join("..", "client_nike.csv")
    ]
    csv_path = None
    for p in candidate_paths:
        if os.path.exists(p):
            csv_path = p
            break
    if not csv_path:
        csv_path = "client_nike.csv"

    time_series = []
    channels_summary = []
    campaigns_summary = []
    total_records = 50000
    total_spend = 22452334.45
    total_clicks = 13217410
    total_convs = 669004
    total_impressions = 399477735
    avg_cpa = 41.25
    total_revenue = 57884834.01
    total_mitigated_usd = 142500.0

    if os.path.exists(csv_path):
        try:
            conn = duckdb.connect()
            # 1. Total KPIs across 50,000 rows
            kpi_df = conn.query(f'''
            SELECT 
                COUNT(*) as total_records,
                ROUND(SUM(spend), 2) as total_spend,
                CAST(SUM(clicks) AS BIGINT) as total_clicks,
                CAST(SUM(conversions) AS BIGINT) as total_convs,
                CAST(SUM(impressions) AS BIGINT) as total_impressions,
                ROUND(AVG(cpa_$), 2) as avg_cpa,
                ROUND(SUM(revenue), 2) as total_revenue
            FROM "{csv_path}"
            ''').to_df()
            if not kpi_df.empty:
                krow = kpi_df.iloc[0]
                total_records = int(krow["total_records"])
                total_spend = float(krow["total_spend"])
                total_clicks = int(krow["total_clicks"])
                total_convs = int(krow["total_convs"])
                total_impressions = int(krow["total_impressions"])
                avg_cpa = float(krow["avg_cpa"])
                total_revenue = float(krow["total_revenue"])

            # 2. Time series for charts
            ts_df = conn.query(f'''
            SELECT 
                strftime(timestamp::TIMESTAMP, '%H:%M') as timestamp,
                ROUND(AVG(spend), 2) as spend,
                ROUND(AVG(cpa_$), 2) as cpa,
                CAST(ROUND(AVG(clicks)) AS INT) as clicks,
                CAST(ROUND(AVG(conversions)) AS INT) as conversions
            FROM "{csv_path}"
            GROUP BY strftime(timestamp::TIMESTAMP, '%H:%M')
            ORDER BY MIN(timestamp::TIMESTAMP)
            LIMIT 25
            ''').to_df()
            time_series = ts_df.to_dict(orient="records")

            # 3. Channels summary with dynamic anomaly risk calculation
            ch_df = conn.query(f'''
            SELECT 
                use_case as channel,
                ROUND(SUM(spend), 2) as spend,
                ROUND(SUM(CASE 
                    WHEN (bounce_rate >= 0.98 AND conversions <= 1) 
                      OR (conversions <= 0 AND revenue <= 0) 
                      OR (cpa_$ > 150 OR spend > 2000) 
                    THEN spend 
                    ELSE 0 
                END), 2) as mitigated,
                CAST(SUM(clicks) AS BIGINT) as clicks,
                CAST(SUM(conversions) AS BIGINT) as conversions,
                ROUND(AVG(cpa_$), 2) as avg_cpa
            FROM "{csv_path}"
            GROUP BY use_case
            ORDER BY spend DESC
            ''').to_df()
            channels_summary = ch_df.to_dict(orient="records")

            # 4. Campaigns summary
            cmp_df = conn.query(f'''
            SELECT 
                campaign_id,
                use_case,
                ROUND(SUM(spend), 2) as spend,
                CAST(SUM(clicks) AS BIGINT) as clicks,
                CAST(SUM(conversions) AS BIGINT) as conversions,
                ROUND(AVG(cpa_$), 2) as avg_cpa,
                ROUND(SUM(revenue), 2) as revenue
            FROM "{csv_path}"
            GROUP BY campaign_id, use_case
            ORDER BY spend DESC
            LIMIT 10
            ''').to_df()
            campaigns_summary = cmp_df.to_dict(orient="records")

            # 5. Incident Bifurcation & Outlier distribution calculated directly from dataset
            bifurc_df = conn.query(f'''
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN bounce_rate >= 0.98 AND conversions <= 1 THEN 1 ELSE 0 END) as click_fraud,
                SUM(CASE WHEN conversions <= 0 AND revenue <= 0 AND bounce_rate < 0.98 THEN 1 ELSE 0 END) as pixel_loops,
                SUM(CASE WHEN (cpa_$ > 150 OR spend > 2000) AND NOT (bounce_rate >= 0.98 AND conversions <= 1) AND NOT (conversions <= 0 AND revenue <= 0) THEN 1 ELSE 0 END) as critical_spikes
            FROM "{csv_path}"
            ''').to_df()

            if not bifurc_df.empty:
                brow = bifurc_df.iloc[0]
                tot = int(brow['total']) if brow['total'] > 0 else 1
                cf = int(brow['click_fraud'])
                pl = int(brow['pixel_loops'])
                cs = int(brow['critical_spikes'])
                inliers = max(0, tot - (cf + pl + cs))
                
                bifurcation = [
                    {"name": "Normal Inliers", "value": round((inliers / tot) * 100, 1), "color": "#78D639", "count": f"{inliers:,} ({round((inliers/tot)*100, 1)}%)"},
                    {"name": "Critical Spikes", "value": round((cs / tot) * 100, 1), "color": "#EF4444", "count": f"{cs:,} ({round((cs/tot)*100, 1)}%)"},
                    {"name": "Click Fraud", "value": round((cf / tot) * 100, 1), "color": "#F59E0B", "count": f"{cf:,} ({round((cf/tot)*100, 1)}%)"},
                    {"name": "Pixel Loops", "value": round((pl / tot) * 100, 1), "color": "#38BDF8", "count": f"{pl:,} ({round((pl/tot)*100, 1)}%)"}
                ]
                total_mitigated_usd = round(float(sum(c.get("mitigated", 0) for c in channels_summary)), 2)

            conn.close()
        except Exception as e:
            print(f"DuckDB aggregation warning: {e}")

    raw = load_dataset(dataset)
    df = process_df(raw, contamination=contamination)

    if isinstance(df, list):
        records = df
        anomalies = [r for r in records if r.get("is_anomaly")]
        diagnostics = [get_ai_diagnostic(r, idx) for idx, r in enumerate(anomalies)]
    else:
        anomalies = df[df["is_anomaly"] == True]
        diagnostics = [get_ai_diagnostic(row, idx) for idx, row in anomalies.iterrows()]
        records = df.to_dict(orient="records")

    # Gemini narratives for the worst few, batched and concurrent. No-op unless
    # VERTEX_DIAGNOSTICS_ENABLED is set; never raises.
    apply_vertex_narratives(diagnostics)

    ctr_benchmark = round((total_clicks / max(total_impressions, 1)) * 100, 2)
    cvr_benchmark = round((total_convs / max(total_clicks, 1)) * 100, 2)

    payload = {
        "kpis": {
            "total_records": total_records,
            "total_spend": total_spend,
            "total_clicks": total_clicks,
            "total_convs": total_convs,
            "total_impressions": total_impressions,
            "avg_cpa": avg_cpa,
            "ctr_benchmark": ctr_benchmark,
            "cvr_benchmark": cvr_benchmark,
            "total_revenue": total_revenue,
            "total_mitigated_usd": total_mitigated_usd,
            "min_date": "May 21, 2026",
            "max_date": "Jul 30, 2026",
            "anomalies_count": len(anomalies)
        },
        "time_series": time_series,
        "channels_summary": channels_summary,
        "campaigns_summary": campaigns_summary,
        "incident_bifurcation": bifurcation,
        "diagnostics": diagnostics,
        "records": records,
        "actions_taken": ACTIONS_TAKEN,
        "audit_log": AUDIT_LOG
    }
    DATA_CACHE[cache_key] = (time.time(), payload)
    return payload

@app.get("/api/agent_flow_status")
async def get_agent_flow_status(dataset: str = "client_nike.csv", user: Dict[str, Any] = Depends(current_user)):
    assert_dataset_allowed(user, dataset)
    if dataset in FLOW_CACHE:
        return FLOW_CACHE[dataset]
    if LATEST_AGENT_FLOW and LATEST_AGENT_FLOW.get("dataset_name") == dataset:
        return LATEST_AGENT_FLOW
    # Generate flow result for this dataset
    flow = run_agentic_flow(dataset_name=dataset, contamination=0.05, auto_remediate=True)
    FLOW_CACHE[dataset] = flow
    return flow

@app.get("/api/ai_status")
async def get_ai_status(user: Dict[str, Any] = Depends(current_user)):
    """Is the AI actually on, and if not, why not.

    Exists so the dashboard can show provenance instead of asserting it, and so
    a failed Gemini call is visible rather than silently degrading to the
    deterministic rules engine.
    """
    from backend.integrations import vertex_diagnostics

    status = vertex_diagnostics.status()
    status["env_file_vars_loaded"] = _config.LOADED_COUNT
    # The dashboard uses this to decide whether to offer the staged-review
    # button at all, rather than probing a route that 404s when the flag is off.
    status["approval_flow_enabled"] = remediation_plans.approval_flow_enabled()
    return status


@app.get("/api/query_logs")
async def get_query_logs(user: Dict[str, Any] = Depends(current_user)):
    return EXECUTION_LOG

@app.get("/api/live_fetch")
async def get_live_fetch(source: str = "ecommerce", contamination: float = 0.15, user: Dict[str, Any] = Depends(current_user)):
    t0 = time.time()
    live_payload = fetch_and_analyze_live_web_data(source=source, contamination=contamination)
    dur = (time.time() - t0) * 1000
    
    if live_payload.get("status") == "success":
        log_execution("Live Web REST API", f"GET REST Endpoint ({source})", dur, live_payload.get("total_records", 0))
    else:
        log_execution("Live Web REST API", f"GET REST Endpoint ({source})", dur, 0, status="ERROR")
    return live_payload

@app.get("/api/mock/state")
async def get_mock_state(user: Dict[str, Any] = Depends(current_user)):
    return SIMULATOR.step()

# Serve Next.js frontend static build if available
FRONTEND_OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "out"))

next_static_dir = os.path.join(FRONTEND_OUT_DIR, "_next")
if os.path.exists(next_static_dir):
    app.mount("/_next", StaticFiles(directory=next_static_dir), name="next_static")

@app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
async def serve_frontend(full_path: str):
    if full_path.startswith("api/"):
        return {"status": "error", "message": "API endpoint not found"}
    
    if os.path.exists(FRONTEND_OUT_DIR):
        # 1. Exact file match (e.g. favicon.ico, images, txt files, _next chunks)
        exact_path = os.path.join(FRONTEND_OUT_DIR, full_path)
        if os.path.isfile(exact_path):
            return FileResponse(exact_path)
            
        # 2. Directory index (e.g. admin/alerts/ -> admin/alerts/index.html)
        dir_index = os.path.join(FRONTEND_OUT_DIR, full_path.strip("/"), "index.html")
        if os.path.isfile(dir_index):
            return FileResponse(dir_index)
            
        # 3. Direct .html extension match (e.g. admin/alerts -> admin/alerts.html)
        html_path = os.path.join(FRONTEND_OUT_DIR, f"{full_path.strip('/')}.html")
        if os.path.isfile(html_path):
            return FileResponse(html_path)
            
        # 4. Admin sub-route fallback (render admin dashboard instead of landing page)
        admin_index = os.path.join(FRONTEND_OUT_DIR, "admin", "index.html")
        if full_path.startswith("admin") and os.path.isfile(admin_index):
            return FileResponse(admin_index)

        # 5. Root index.html fallback
        root_index = os.path.join(FRONTEND_OUT_DIR, "index.html")
        if os.path.isfile(root_index):
            return FileResponse(root_index)

    return {"status": "info", "message": "AnomAI Backend API Running. Visit http://localhost:3000 for the Next.js frontend or /docs for API documentation."}

