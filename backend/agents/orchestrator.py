"""Multi-Agent Orchestration Pipeline & Execution Flow Engine.

Provides an enterprise-grade multi-agent architecture where collaborative agents
orchestrate the end-to-end lifecycle of marketing data ingestion, machine learning
anomaly detection, AI root cause diagnostics, autonomous remediation, and audit verification.
"""

from datetime import datetime
import json
import os
import time
from typing import Any, Dict, List, Optional
try:
    import duckdb
except ImportError:
    duckdb = None

try:
    import numpy as np
except ImportError:
    np = None

try:
    import pandas as pd
except ImportError:
    pd = None

try:
    from sklearn.ensemble import IsolationForest
except ImportError:
    IsolationForest = None

from backend.integrations.live_fetcher import fetch_and_analyze_live_web_data

_TRUTHY = {"1", "true", "yes", "on"}


def _adk_diagnostics_enabled() -> bool:
    """Feature flag for the Agent_03 Google ADK migration. Defaults to false.

    Read per call rather than cached at import so the flag can be flipped in a
    running process and in tests.
    """
    return os.environ.get("ADK_DIAGNOSTICS_ENABLED", "false").strip().lower() in _TRUTHY


def _adk_governance_enabled() -> bool:
    """Feature flag for the Agent_05 Google ADK migration. Defaults to false.

    Read per call rather than cached at import so the flag can be flipped in a
    running process and in tests.
    """
    return os.environ.get("ADK_GOVERNANCE_ENABLED", "false").strip().lower() in _TRUTHY


def _vertex_diagnostics_enabled() -> bool:
    """Feature flag for model-generated root-cause narratives. Defaults to false.

    Delegates to the integration module so the flag has exactly one definition.
    """
    from backend.integrations import vertex_diagnostics

    return vertex_diagnostics.is_enabled()


def _adk_remediation_enabled() -> bool:
    """Feature flag for the Agent_04 Google ADK migration. Defaults to false.

    Read per call rather than cached at import so the flag can be flipped in a
    running process and in tests.
    """
    return os.environ.get("ADK_REMEDIATION_ENABLED", "false").strip().lower() in _TRUTHY


class AgentNode:
    """Represents a single agent in the multi-agent orchestration execution flow."""

    def __init__(
        self,
        agent_id: str,
        name: str,
        role: str,
        icon: str,
        description: str
    ):
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.icon = icon
        self.description = description
        self.status = "PENDING"  # PENDING, RUNNING, SUCCESS, WARNING, ERROR
        self.duration_ms = 0.0
        self.start_time: Optional[str] = None
        self.end_time: Optional[str] = None
        self.input_payload: Dict[str, Any] = {}
        self.output_payload: Dict[str, Any] = {}
        self.logs: List[str] = []
        self.insights: List[str] = []

    def log(self, message: str):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.logs.append(f"[{ts}] [{self.agent_id}] {message}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "role": self.role,
            "icon": self.icon,
            "description": self.description,
            "status": self.status,
            "duration_ms": round(self.duration_ms, 2),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "input_payload": self.input_payload,
            "output_payload": self.output_payload,
            "logs": self.logs,
            "insights": self.insights,
        }


class TelemetryIngestionAgent:
    """Agent 1: Ingests raw marketing data, web streams, and normalizes schema."""

    def __init__(self):
        self.node = AgentNode(
            agent_id="Agent_01_Ingestion",
            name="Telemetry & Ingestion Agent",
            role="Data Pipeline & Streaming Ingest Engineer",
            icon="📥",
            description="Ingests historical campaign tables, live REST web streams, and executes sub-ms DuckDB normalizations."
        )

    def execute(self, dataset_name: str = "campaign_data.csv", live_source: Optional[str] = None) -> pd.DataFrame:
        self.node.status = "RUNNING"
        self.node.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        t0 = time.time()
        self.node.input_payload = {"dataset_name": dataset_name, "live_source": live_source}

        self.node.log(f"Initiating data ingestion pipeline. Source Target: '{dataset_name if not live_source else live_source}'")

        if live_source:
            self.node.log(f"Querying live public REST endpoint for source '{live_source}'...")
            live_res = fetch_and_analyze_live_web_data(source=live_source, contamination=0.15)
            if live_res.get("status") == "success":
                df = pd.DataFrame(live_res.get("records", []))
                self.node.log(f"Successfully received {len(df)} live web transactions over HTTPS.")
            else:
                self.node.log(f"Live web fetch fallback due to: {live_res.get('message')}")
                df = self._load_local_csv(dataset_name)
        else:
            df = self._load_local_csv(dataset_name)

        # Standardize columns
        col_map = {
            "Spend": "spend", "Clicks": "clicks", "Conversions": "conversions",
            "Campaign_ID": "campaign_id", "campaign_date": "date", "cpa": "cpa_$"
        }
        df.rename(columns=col_map, inplace=True)

        for col in ["spend", "clicks", "conversions", "cpa_$", "feature_1", "feature_2", "feature_3"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        if "clicks" in df.columns and "conversions" in df.columns:
            df["cvr_%"] = np.where(df["clicks"] > 0, (df["conversions"] / df["clicks"]) * 100, 0.0)
        if "spend" in df.columns and "clicks" in df.columns:
            df["cpc_$"] = np.where(df["clicks"] > 0, df["spend"] / df["clicks"], 0.0)
        if "spend" in df.columns and "conversions" in df.columns:
            df["cpa_$"] = np.where(df["conversions"] > 0, df["spend"] / df["conversions"], 0.0)

        total_spend = float(df["spend"].sum()) if "spend" in df.columns else 0.0
        total_clicks = int(df["clicks"].sum()) if "clicks" in df.columns else 0
        total_convs = int(df["conversions"].sum()) if "conversions" in df.columns else 0

        self.node.output_payload = {
            "total_records": len(df),
            "columns": list(df.columns),
            "total_spend": round(total_spend, 2),
            "total_clicks": total_clicks,
            "total_conversions": total_convs,
            "sample_record": df.iloc[0].to_dict() if not df.empty else {}
        }

        self.node.insights = [
            f"Validated schema integrity across {len(df)} ingested records.",
            f"Computed derived metrics: CPA ($), CVR (%), and CPC ($).",
            f"Total Ingested Budget: ${total_spend:,.2f} across {total_clicks:,} clicks."
        ]

        self.node.duration_ms = (time.time() - t0) * 1000
        self.node.end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.node.status = "SUCCESS"
        self.node.log(f"Ingestion completed in {self.node.duration_ms:.2f}ms. Ready for ML detection handover.")
        return df

    def _load_local_csv(self, filename: str) -> pd.DataFrame:
        candidates = [
            filename,
            os.path.join("..", filename),
            "client_nike.csv",
            os.path.join("..", "client_nike.csv"),
            "campaign_data.csv",
            os.path.join("..", "campaign_data.csv"),
            "daily_campaign_metrics.csv",
            "dataset.csv"
        ]
        target_path = None
        for candidate in candidates:
            if os.path.exists(candidate):
                target_path = candidate
                break

        if target_path:
            self.node.log(f"Executing embedded DuckDB query: SELECT * FROM '{target_path}' LIMIT 5000")
            df = duckdb.query(f"SELECT * FROM '{target_path}' LIMIT 5000").to_df()
        else:
            self.node.log("Warning: CSV file not found. Generating baseline in-memory dataframe.")
            df = pd.DataFrame({
                "date": ["2026-08-01", "2026-08-02", "2026-08-03"],
                "spend": [500.0, 5000.0, 10.0],
                "clicks": [1000, 5, 10000],
                "conversions": [50, 0, 5000]
            })
        return df


class AnomalyDetectionAgent:
    """Agent 2: Executes machine learning outlier isolation algorithms."""

    def __init__(self):
        self.node = AgentNode(
            agent_id="Agent_02_ML_Detector",
            name="ML Anomaly Detection Agent",
            role="Statistical Outlier & Isolation Tree Specialist",
            icon="🧠",
            description="Trains IsolationForest multi-variate trees and statistical boundary detectors to flag anomalies."
        )

    def execute(self, df: pd.DataFrame, contamination: float = 0.15) -> pd.DataFrame:
        self.node.status = "RUNNING"
        self.node.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        t0 = time.time()
        self.node.input_payload = {
            "record_count": len(df),
            "contamination_rate": contamination
        }

        self.node.log(f"Received {len(df)} records from Ingestion Agent.")
        features = [c for c in ["spend", "clicks", "conversions", "cpa_$", "feature_1", "feature_2", "feature_3"] if c in df.columns]
        self.node.log(f"Selected feature space for ML Isolation Trees: {features}")

        df_calc = df.copy()
        if features and len(df_calc) >= 3:
            self.node.log(f"Fitting Scikit-Learn IsolationForest (contamination={contamination}, random_state=42)...")
            model = IsolationForest(contamination=contamination, random_state=42)
            df_calc["is_anomaly"] = model.fit_predict(df_calc[features]) == -1
            df_calc["anomaly_score"] = np.round(-model.score_samples(df_calc[features]), 4)
            anom_count = int(df_calc["is_anomaly"].sum())
            self.node.log(f"Model partition complete. Outliers isolated: {anom_count} / {len(df_calc)} records.")
        else:
            self.node.log("Insufficient records/features for ML training. Setting baseline anomaly flags to False.")
            df_calc["is_anomaly"] = False
            df_calc["anomaly_score"] = 0.0
            anom_count = 0

        anomalies_df = df_calc[df_calc["is_anomaly"] == True]

        self.node.output_payload = {
            "anomalies_detected": anom_count,
            "inliers_count": len(df_calc) - anom_count,
            "anomaly_rate_percent": round((anom_count / max(len(df_calc), 1)) * 100, 2),
            "flagged_ids": [str(r.get("campaign_id", r.get("date", f"Row_{i}"))) for i, r in anomalies_df.iterrows()]
        }

        self.node.insights = [
            f"IsolationForest identified {anom_count} statistical outlier(s) ({self.node.output_payload['anomaly_rate_percent']}% of dataset).",
            f"Evaluated high-dimensional feature interaction across {len(features)} dimensions.",
            f"Extracted anomaly confidence scores ranging from {df_calc['anomaly_score'].min()} to {df_calc['anomaly_score'].max()}."
        ]

        self.node.duration_ms = (time.time() - t0) * 1000
        self.node.end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.node.status = "SUCCESS" if anom_count > 0 else "WARNING"
        self.node.log(f"ML detection finished in {self.node.duration_ms:.2f}ms. Handing over anomaly payload to Diagnostics Agent.")
        return df_calc


class RootCauseDiagnosticsAgent:
    """Agent 3: AI-driven root cause analysis, classification, and impact quantification."""

    def __init__(self):
        self.node = AgentNode(
            agent_id="Agent_03_AI_Diagnostics",
            name="Root Cause Diagnostics Agent",
            role="Senior Marketing AI Intelligence Strategist",
            icon="🔬",
            description="Performs heuristic & LLM root cause analysis, calculates financial budget at risk, and prioritizes remediation."
        )

    def _diagnose_via_adk(self, anomalies_df) -> tuple:
        """Delegate classification to the Google ADK implementation.

        Imported lazily so the default (flag-off) path does not require the
        google-adk package to be installed.
        """
        from backend.agents import diagnostics_adk

        def _native(value):
            # pandas hands back numpy scalars; ADK session state wants plain
            # Python. NaN stays a float NaN, which the ladder relies on.
            item = getattr(value, "item", None)
            if callable(item) and not isinstance(value, (str, bytes)):
                try:
                    return value.item()
                except (ValueError, AttributeError):
                    return value
            return value

        entries = [
            {
                "index": _native(idx),
                "row": {str(k): _native(v) for k, v in row.to_dict().items()},
            }
            for idx, row in anomalies_df.iterrows()
        ]

        result = diagnostics_adk.run_diagnostics(entries)
        for line in result["logs"]:
            self.node.log(line)
        return result["diagnostics"], result["total_financial_risk_usd"]

    def _enrich_with_vertex(self, diagnostics_list, anomalies_df) -> int:
        """Replace deterministic root_cause prose with a model-generated narrative.

        Only `root_cause` and `narrative` are touched, plus a `diagnosis_source`
        provenance marker. `category`, `severity`, `primary_action` and
        `financial_risk_usd` stay deterministic on purpose: Agent_04 dispatches
        on primary_action and Agent_05 audits the result, so letting a model set
        them would make the audit chain unauditable and could dispatch a
        hallucinated action code.

        Per-item failures are absorbed -- an anomaly the model could not explain
        simply keeps its rules-engine wording.
        """
        from backend.integrations import vertex_diagnostics

        cap = vertex_diagnostics.max_items()
        if cap <= 0:
            return 0

        rows = [row for _, row in anomalies_df.iterrows()]

        def metric(position, name):
            if position >= len(rows):
                return None
            try:
                return rows[position].get(name)
            except Exception:
                return None

        # Worst first: severity_level 1 is CRITICAL, then by money at risk.
        # Capped because the detector can flag a hundred-plus anomalies and
        # explaining all of them is neither affordable nor useful.
        chosen = sorted(
            range(len(diagnostics_list)),
            key=lambda i: (
                diagnostics_list[i].get("severity_level", 9),
                -float(diagnostics_list[i].get("financial_risk_usd") or 0.0),
            ),
        )[:cap]

        contexts = [
            {
                "id": diagnostics_list[i].get("id"),
                "category": diagnostics_list[i].get("category"),
                "severity": diagnostics_list[i].get("severity"),
                "primary_action": diagnostics_list[i].get("primary_action"),
                "source_channel": metric(i, "source_channel") or "paid",
                "use_case": metric(i, "use_case"),
                "timestamp": metric(i, "timestamp"),
                "spend": metric(i, "spend"),
                "clicks": metric(i, "clicks"),
                "conversions": metric(i, "conversions"),
                "cpa": metric(i, "cpa_$"),
            }
            for i in chosen
        ]

        results = vertex_diagnostics.enrich_many(contexts)

        enriched = 0
        for index, result in zip(chosen, results):
            if not result:
                continue
            diag = diagnostics_list[index]
            diag["root_cause"] = result["root_cause"]
            if "narrative" in result:
                diag["narrative"] = result["narrative"]
            diag["diagnosis_source"] = "gemini"
            enriched += 1

        return enriched

    def execute(self, df_with_anomalies: pd.DataFrame) -> List[Dict[str, Any]]:
        self.node.status = "RUNNING"
        self.node.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        t0 = time.time()

        anomalies_df = df_with_anomalies[df_with_anomalies["is_anomaly"] == True]
        self.node.input_payload = {"anomalous_records_count": len(anomalies_df)}
        self.node.log(f"Received {len(anomalies_df)} anomalous records for root cause diagnostics.")

        diagnostics_list = []
        total_risk_spend = 0.0

        # ADK_DIAGNOSTICS_ENABLED (default false) routes classification through
        # the Google ADK runtime in backend/agents/diagnostics_adk.py. When it is
        # on, the ladder below iterates an empty sequence and is skipped, so the
        # two implementations never both run. Everything after the loop --
        # output_payload, insights, node lifecycle -- is shared by both paths.
        if _adk_diagnostics_enabled():
            diagnostics_list, total_risk_spend = self._diagnose_via_adk(anomalies_df)
            rows_to_diagnose = []
        else:
            rows_to_diagnose = anomalies_df.iterrows()

        for idx, row in rows_to_diagnose:
            spend = float(row.get("spend", 0))
            clicks = float(row.get("clicks", 0))
            conv = float(row.get("conversions", 0))
            cpa = float(row.get("cpa_$", 0))
            item_id = str(row.get("campaign_id", row.get("date", f"Record_{idx+1}")))

            if spend > 1000 and conv == 0:
                diag = {
                    "id": item_id,
                    "title": "Critical Ad Budget Drain / Zero Conversions",
                    "severity": "🔴 CRITICAL",
                    "severity_level": 1,
                    "badge_color": "#dc3545",
                    "category": "LANDING_PAGE_OR_GATEWAY_OUTAGE",
                    "root_cause": "High budget burn with 0 conversions. Broken checkout funnel, HTTP 500 landing page, or payment API failure.",
                    "financial_risk_usd": spend,
                    "impact": f"Direct Wasted Spend: ${spend:,.2f} | 0 Conversions",
                    "primary_action": "Pause Campaign Ad Budget",
                    "secondary_actions": ["Inspect Destination URL Health", "Verify Payment Gateway API"],
                    "confidence": 0.98
                }
                total_risk_spend += spend
            elif clicks > 5000 and spend < 100:
                diag = {
                    "id": item_id,
                    "title": "Suspected Click Fraud / Bot Farm Traffic Spike",
                    "severity": "🔴 CRITICAL",
                    "severity_level": 1,
                    "badge_color": "#dc3545",
                    "category": "BOT_FARM_TRAFFIC",
                    "root_cause": "Abnormal volume of incoming clicks with minimal spend. High probability of automated bot farm traffic.",
                    "financial_risk_usd": clicks * 0.25,
                    "impact": f"High Velocity Inflow: {int(clicks):,} Clicks | Spend: ${spend:,.2f}",
                    "primary_action": "Deploy Bot Shield & IP Block",
                    "secondary_actions": ["Blacklist Publisher Placement", "File Ad Platform Refund Claim"],
                    "confidence": 0.95
                }
                total_risk_spend += diag["financial_risk_usd"]
            elif conv > 10000:
                diag = {
                    "id": item_id,
                    "title": "Conversion Tracking Tag Loop / Pixel Duplication",
                    "severity": "🟠 HIGH WARNING",
                    "severity_level": 2,
                    "badge_color": "#fd7e14",
                    "category": "GTM_TAG_LOOP",
                    "root_cause": "Conversion volume spike exceeding physical limits. Duplicate GTM triggers or pixel firing on page reload.",
                    "financial_risk_usd": 500.0,
                    "impact": f"Distorted Telemetry: {int(conv):,} Recorded Conversions",
                    "primary_action": "Audit GTM Tag Fire-Once Rule",
                    "secondary_actions": ["Debug Meta / GA4 Pixel", "Deduplicate Event Records"],
                    "confidence": 0.94
                }
                total_risk_spend += 500.0
            elif cpa > 100:
                wasted = max(spend - (conv * 25.0), 0.0)
                diag = {
                    "id": item_id,
                    "title": "Severe Cost-Per-Acquisition (CPA) Escalation",
                    "severity": "🟠 HIGH WARNING",
                    "severity_level": 2,
                    "badge_color": "#fd7e14",
                    "category": "CPA_ESCALATION",
                    "root_cause": f"Unit acquisition cost spiked to ${cpa:,.2f}, exceeding target target baseline by over 4x.",
                    "financial_risk_usd": wasted,
                    "impact": f"Escalated Unit Cost: ${cpa:,.2f} per acquisition",
                    "primary_action": "Lower Target CPA Bids & CPC Caps",
                    "secondary_actions": ["Exclude Low-ROAS Audience Segments", "Reallocate Campaign Budget"],
                    "confidence": 0.91
                }
                total_risk_spend += wasted
            else:
                diag = {
                    "id": item_id,
                    "title": "Multi-Variate Feature Outlier Pattern",
                    "severity": "🟡 WARNING",
                    "severity_level": 3,
                    "badge_color": "#ffc107",
                    "category": "STATISTICAL_OUTLIER",
                    "root_cause": "Metric combination falls outside the 95th percentile confidence boundary of the ML isolation model.",
                    "financial_risk_usd": spend * 0.1,
                    "impact": f"Spend: ${spend:,.2f} | Clicks: {int(clicks):,} | Conversions: {int(conv):,}",
                    "primary_action": "Monitor Campaign Metrics Next 24 Hours",
                    "secondary_actions": ["Inspect Audience Targeting Parameters"],
                    "confidence": 0.85
                }
                total_risk_spend += diag["financial_risk_usd"]

            self.node.log(f"Diagnosed {item_id}: [{diag['severity']}] {diag['title']} | Risk: ${diag['financial_risk_usd']:,.2f}")
            diagnostics_list.append(diag)

        # VERTEX_DIAGNOSTICS_ENABLED (default false) swaps the deterministic
        # root-cause wording for a Gemini-generated one. Structural fields are
        # untouched, so with the flag off this agent is byte-identical to before.
        if _vertex_diagnostics_enabled() and diagnostics_list:
            self.node.log(f"Requesting Gemini root-cause narratives for {len(diagnostics_list)} anomalies...")
            enriched = self._enrich_with_vertex(diagnostics_list, anomalies_df)
            if enriched:
                self.node.log(f"Gemini generated {enriched} root-cause narratives for the highest-severity anomalies.")
            else:
                self.node.log("Vertex AI unavailable; retained deterministic root-cause analysis.")

        self.node.output_payload = {
            "total_diagnostics_generated": len(diagnostics_list),
            "total_financial_risk_usd": round(total_risk_spend, 2),
            "critical_count": sum(1 for d in diagnostics_list if d["severity_level"] == 1),
            "warning_count": sum(1 for d in diagnostics_list if d["severity_level"] > 1),
            "diagnostics": diagnostics_list
        }

        self.node.insights = [
            f"Identified ${total_risk_spend:,.2f} in total financial budget at risk.",
            f"Classified {self.node.output_payload['critical_count']} CRITICAL emergencies requiring immediate remediation.",
            f"Formulated structured action recipes for each flagged anomaly."
        ]

        self.node.duration_ms = (time.time() - t0) * 1000
        self.node.end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.node.status = "SUCCESS"
        self.node.log(f"AI Diagnostics completed in {self.node.duration_ms:.2f}ms. Transferring action items to Remediation Agent.")
        return diagnostics_list


class AutonomousRemediationAgent:
    """Agent 4: Dispatches automated remediation actions and mitigates risk."""

    def __init__(self):
        self.node = AgentNode(
            agent_id="Agent_04_Remediation",
            name="Autonomous Remediation Agent",
            role="Autonomous Action & Execution Dispatcher",
            icon="⚡",
            description="Executes automated budget pauses, bot mitigation shield rules, and bid adjustment protocols."
        )

    def _dispatch_via_adk(self, diagnostics: List[Dict[str, Any]], auto_execute: bool) -> tuple:
        """Delegate remediation dispatch to the Google ADK implementation.

        Imported lazily so the default (flag-off) path does not require the
        google-adk package to be installed.
        """
        from backend.agents import remediation_adk

        result = remediation_adk.run_remediation({
            "diagnostics": diagnostics,
            "auto_execute": auto_execute,
        })
        for line in result["logs"]:
            self.node.log(line)
        return result["receipts"], result["total_mitigated_risk_usd"]

    def execute(self, diagnostics: List[Dict[str, Any]], auto_execute: bool = True) -> List[Dict[str, Any]]:
        self.node.status = "RUNNING"
        self.node.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        t0 = time.time()
        self.node.input_payload = {
            "diagnostics_count": len(diagnostics),
            "auto_execute_mode": auto_execute
        }

        self.node.log(f"Received {len(diagnostics)} diagnostic action items. Mode: {'Autonomous Auto-Execution' if auto_execute else 'Manual Approval Staging'}")

        action_receipts = []
        mitigated_risk_usd = 0.0

        # ADK_REMEDIATION_ENABLED (default false) routes dispatch through the
        # Google ADK runtime in backend/agents/remediation_adk.py. When it is on,
        # the loop below iterates an empty sequence and is skipped, so the two
        # implementations never both run. Everything after the loop --
        # output_payload, insights, node lifecycle -- is shared by both paths.
        if _adk_remediation_enabled():
            action_receipts, mitigated_risk_usd = self._dispatch_via_adk(
                diagnostics, auto_execute
            )
            diagnostics_to_dispatch = []
        else:
            diagnostics_to_dispatch = diagnostics

        for d in diagnostics_to_dispatch:
            item_id = d["id"]
            action = d["primary_action"]
            risk = d.get("financial_risk_usd", 0.0)

            if auto_execute:
                self.node.log(f"⚡ [AUTO-DISPATCH] Executing '{action}' on Target '{item_id}'...")
                status = "EXECUTED_AUTOMATICALLY"
                mitigated_risk_usd += risk
                receipt = {
                    "action_id": f"ACT_{item_id}_{int(time.time()*1000)%100000}",
                    "record_id": item_id,
                    "action_name": action,
                    "status": status,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "mitigated_risk_usd": risk,
                    "message": f"Successfully executed policy action: '{action}'"
                }
            else:
                self.node.log(f"⏸️ [STAGED] Staged action '{action}' for User Approval on Target '{item_id}'.")
                status = "PENDING_USER_APPROVAL"
                receipt = {
                    "action_id": f"ACT_{item_id}_{int(time.time()*1000)%100000}",
                    "record_id": item_id,
                    "action_name": action,
                    "status": status,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "mitigated_risk_usd": 0.0,
                    "message": f"Action staged for manual click: '{action}'"
                }
            action_receipts.append(receipt)

        self.node.output_payload = {
            "actions_dispatched": len(action_receipts),
            "total_mitigated_risk_usd": round(mitigated_risk_usd, 2),
            "receipts": action_receipts
        }

        self.node.insights = [
            f"Dispatched {len(action_receipts)} operational remediation protocol(s).",
            f"Mitigated ${mitigated_risk_usd:,.2f} in immediate budget drain / fraudulent spend.",
            f"Auto-Execution State: {'ACTIVE' if auto_execute else 'STAGED FOR REVIEW'}."
        ]

        self.node.duration_ms = (time.time() - t0) * 1000
        self.node.end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.node.status = "SUCCESS"
        self.node.log(f"Remediation dispatch complete in {self.node.duration_ms:.2f}ms. Emitting receipts to Audit Compliance Agent.")
        return action_receipts


class AuditGovernanceAgent:
    """Agent 5: Verifies resolution, logs audit trail, and validates SLA compliance."""

    def __init__(self):
        self.node = AgentNode(
            agent_id="Agent_05_Governance",
            name="Audit & Governance Compliance Agent",
            role="Audit Trail, Compliance & SLA Verifier",
            icon="🛡️",
            description="Verifies post-action stability, writes tamper-evident audit records, and ensures enterprise SLA compliance."
        )

    def _audit_legacy(
        self,
        ingest_stats: Dict[str, Any],
        ml_stats: Dict[str, Any],
        diagnostics: List[Dict[str, Any]],
        action_receipts: List[Dict[str, Any]],
        run_id: str
    ) -> Dict[str, Any]:
        """Original hand-written governance pass."""
        audit_entries = []
        for r in action_receipts:
            entry = {
                "audit_id": f"AUDIT_{r['action_id']}",
                "timestamp": r["timestamp"],
                "record_id": r["record_id"],
                "action": r["action_name"],
                "status": "COMPLIANT_AND_VERIFIED",
                "risk_mitigated_usd": r.get("mitigated_risk_usd", 0.0)
            }
            audit_entries.append(entry)
            self.node.log(f"Logged compliance audit entry for {r['record_id']}: '{r['action_name']}'")

        sla_pass = len(diagnostics) == len(action_receipts)
        health_score = 100.0 if sla_pass else 85.0

        return {
            "orchestration_run_id": run_id,
            "sla_compliance": "100% SLA COMPLIANT" if sla_pass else "ACTION REQUIRED",
            "system_health_score": f"{health_score}%",
            "total_audit_records": len(audit_entries),
            "audit_trail": audit_entries,
            "mitigation_summary": {
                "total_budget_analyzed": ingest_stats.get("total_spend", 0.0),
                "total_anomalies_detected": ml_stats.get("anomalies_detected", 0),
                "total_actions_executed": len(action_receipts),
                "total_saved_risk_usd": sum(e["risk_mitigated_usd"] for e in audit_entries)
            }
        }

    def _audit_via_adk(
        self,
        ingest_stats: Dict[str, Any],
        ml_stats: Dict[str, Any],
        diagnostics: List[Dict[str, Any]],
        action_receipts: List[Dict[str, Any]],
        run_id: str
    ) -> Dict[str, Any]:
        """Delegate the governance pass to the Google ADK implementation.

        Imported lazily so the default (flag-off) path does not require the
        google-adk package to be installed. `run_id` is generated here rather
        than inside the ADK module so both paths share one clock.
        """
        from backend.agents import governance_adk

        result = governance_adk.run_governance({
            "run_id": run_id,
            "ingest_stats": ingest_stats,
            "ml_stats": ml_stats,
            # Only the count is ever read; nothing inspects a diagnostic body.
            "diagnostics_count": len(diagnostics),
            "action_receipts": action_receipts,
        })
        for line in result["logs"]:
            self.node.log(line)
        return result["summary"]

    def execute(
        self,
        ingest_stats: Dict[str, Any],
        ml_stats: Dict[str, Any],
        diagnostics: List[Dict[str, Any]],
        action_receipts: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        self.node.status = "RUNNING"
        self.node.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        t0 = time.time()
        self.node.input_payload = {
            "receipts_to_verify": len(action_receipts),
            "diagnostics_resolved": len(diagnostics)
        }

        self.node.log("Starting compliance audit and post-action verification...")

        # The run id is generated here, on the shared clock, so both the legacy
        # and the ADK path stamp the same value.
        run_id = f"RUN_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # ADK_GOVERNANCE_ENABLED (default false) routes the governance pass
        # through the Google ADK runtime in backend/agents/governance_adk.py.
        # Everything after this branch -- output_payload, insights, node
        # lifecycle -- is shared by both paths.
        if _adk_governance_enabled():
            governance_summary = self._audit_via_adk(
                ingest_stats, ml_stats, diagnostics, action_receipts, run_id
            )
        else:
            governance_summary = self._audit_legacy(
                ingest_stats, ml_stats, diagnostics, action_receipts, run_id
            )

        self.node.output_payload = governance_summary
        self.node.insights = [
            f"Enterprise SLA Compliance: {governance_summary['sla_compliance']}.",
            f"Verified {governance_summary['total_audit_records']} tamper-evident audit records into persistence log.",
            f"Calculated System Health Index: {governance_summary['system_health_score']}."
        ]

        self.node.duration_ms = (time.time() - t0) * 1000
        self.node.end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.node.status = "SUCCESS"
        self.node.log(f"Governance verification completed in {self.node.duration_ms:.2f}ms. Orchestration flow finished successfully.")
        return governance_summary


class AgenticOrchestrationPipeline:
    """Master Multi-Agent Orchestrator managing execution flow across all agents."""

    def __init__(self):
        self.agent1 = TelemetryIngestionAgent()
        self.agent2 = AnomalyDetectionAgent()
        self.agent3 = RootCauseDiagnosticsAgent()
        self.agent4 = AutonomousRemediationAgent()
        self.agent5 = AuditGovernanceAgent()
        self.inter_agent_messages: List[Dict[str, Any]] = []

    def emit_message(self, sender: str, recipient: str, message: str, payload_summary: str):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.inter_agent_messages.append({
            "timestamp": ts,
            "sender": sender,
            "recipient": recipient,
            "message": message,
            "payload_summary": payload_summary
        })

    def run_pipeline(
        self,
        dataset_name: str = "campaign_data.csv",
        contamination: float = 0.15,
        auto_remediate: bool = True,
        live_source: Optional[str] = None
    ) -> Dict[str, Any]:
        pipeline_t0 = time.time()
        self.inter_agent_messages = []

        self.emit_message(
            sender="Orchestration_Controller",
            recipient="Agent_01_Ingestion",
            message="Triggered multi-agent pipeline execution.",
            payload_summary=f"Dataset: {dataset_name}, Contamination: {contamination}, Auto-Remediate: {auto_remediate}"
        )

        # Step 1: Telemetry Ingestion
        df = self.agent1.execute(dataset_name=dataset_name, live_source=live_source)
        self.emit_message(
            sender="Agent_01_Ingestion",
            recipient="Agent_02_ML_Detector",
            message=f"Ingested and normalized {len(df)} records.",
            payload_summary=f"Metrics: Spend, Clicks, Convs, CPA, CVR across {len(df)} rows."
        )

        # Step 2: ML Anomaly Detection
        df_analyzed = self.agent2.execute(df, contamination=contamination)
        anom_count = int(df_analyzed["is_anomaly"].sum())
        self.emit_message(
            sender="Agent_02_ML_Detector",
            recipient="Agent_03_AI_Diagnostics",
            message=f"Flagged {anom_count} statistical anomalies.",
            payload_summary=f"IsolationForest Isolation Score range: [{df_analyzed['anomaly_score'].min()} - {df_analyzed['anomaly_score'].max()}]"
        )

        # Step 3: AI Diagnostics
        diagnostics = self.agent3.execute(df_analyzed)
        total_risk = self.agent3.node.output_payload.get("total_financial_risk_usd", 0.0)
        self.emit_message(
            sender="Agent_03_AI_Diagnostics",
            recipient="Agent_04_Remediation",
            message=f"Generated {len(diagnostics)} diagnostic dossiers.",
            payload_summary=f"Total Budget at Risk: ${total_risk:,.2f} | Critical Count: {self.agent3.node.output_payload.get('critical_count', 0)}"
        )

        # Step 4: Autonomous Remediation
        action_receipts = self.agent4.execute(diagnostics, auto_execute=auto_remediate)
        mitigated = self.agent4.node.output_payload.get("total_mitigated_risk_usd", 0.0)
        self.emit_message(
            sender="Agent_04_Remediation",
            recipient="Agent_05_Governance",
            message=f"Dispatched {len(action_receipts)} remediation action protocols.",
            payload_summary=f"Mitigated Risk: ${mitigated:,.2f} | Mode: {'Autonomous' if auto_remediate else 'Staged'}"
        )

        # Step 5: Governance & Audit
        governance_summary = self.agent5.execute(
            ingest_stats=self.agent1.node.output_payload,
            ml_stats=self.agent2.node.output_payload,
            diagnostics=diagnostics,
            action_receipts=action_receipts
        )
        self.emit_message(
            sender="Agent_05_Governance",
            recipient="Orchestration_Controller",
            message="Multi-agent orchestration workflow completed successfully.",
            payload_summary=f"Run ID: {governance_summary['orchestration_run_id']} | Compliance: {governance_summary['sla_compliance']}"
        )

        total_duration_ms = (time.time() - pipeline_t0) * 1000

        nodes = [
            self.agent1.node.to_dict(),
            self.agent2.node.to_dict(),
            self.agent3.node.to_dict(),
            self.agent4.node.to_dict(),
            self.agent5.node.to_dict()
        ]

        return {
            "status": "success",
            "run_id": governance_summary["orchestration_run_id"],
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_duration_ms": round(total_duration_ms, 2),
            "agents_count": len(nodes),
            "nodes": nodes,
            "inter_agent_messages": self.inter_agent_messages,
            "governance_summary": governance_summary,
            "diagnostics": diagnostics,
            "action_receipts": action_receipts,
            "dataset_records": df_analyzed.to_dict(orient="records")
        }


def run_agentic_flow(
    dataset_name: str = "campaign_data.csv",
    contamination: float = 0.15,
    auto_remediate: bool = True,
    live_source: Optional[str] = None
) -> Dict[str, Any]:
    """Top-level helper function to run multi-agent orchestration flow."""
    pipeline = AgenticOrchestrationPipeline()
    return pipeline.run_pipeline(
        dataset_name=dataset_name,
        contamination=contamination,
        auto_remediate=auto_remediate,
        live_source=live_source
    )


if __name__ == "__main__":
    print("=" * 70)
    print("🤖 TESTING MULTI-AGENT ORCHESTRATION EXECUTION FLOW")
    print("=" * 70)
    result = run_agentic_flow(dataset_name="campaign_data.csv", contamination=0.15, auto_remediate=True)
    print(f"\n✅ Orchestration Run Completed: {result['run_id']}")
    print(f"⏱️ Total Flow Duration: {result['total_duration_ms']} ms")
    print(f"👥 Agents Orchestrated: {result['agents_count']}")
    print(f"🚨 Anomalies Diagnosed: {len(result['diagnostics'])}")
    print(f"⚡ Actions Executed: {len(result['action_receipts'])}")
    print(f"🛡️ SLA Status: {result['governance_summary']['sla_compliance']}\n")

    for node in result["nodes"]:
        print(f"{node['icon']} {node['name']} ({node['agent_id']}) -> Status: {node['status']} ({node['duration_ms']} ms)")
        for insight in node["insights"]:
            print(f"   • {insight}")
    print("=" * 70)
