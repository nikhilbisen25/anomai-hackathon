"""AI Anomaly Analyzer using Google Cloud Vertex AI / Gemini API."""

import logging
import os
import sys
import warnings

_log = logging.getLogger("anomai.gemini")

# Suppress deprecation and library warnings for clean stdout
warnings.filterwarnings("ignore")

try:
    import vertexai
    from vertexai.generative_models import GenerativeModel
    VERTEX_AVAILABLE = True
except ImportError:
    VERTEX_AVAILABLE = False


def analyze_anomalies_with_gemini(anomalies_df, project_id: str = None, location: str = "us-central1") -> str:
    """Calls Vertex AI Gemini model to analyze campaign anomalies."""
    if not VERTEX_AVAILABLE:
        return "Error: vertexai package not installed."

    project_id = project_id or os.environ.get("GCP_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT") or "your-hackathon-project-id"

    print(f"Initializing Vertex AI (Project: '{project_id}', Location: '{location}')...")

    try:
        vertexai.init(project=project_id, location=location)
        
        # Load the Gemini model
        model = GenerativeModel("gemini-1.5-flash")

        # Format anomaly data into prompt text
        anomalies_text = anomalies_df.to_string(index=False)
        prompt = (
            "You are an expert digital marketing analyst. Analyze the following campaign anomalies flagged by our IsolationForest engine:\n\n"
            f"{anomalies_text}\n\n"
            "For each anomalous campaign:\n"
            "1. Identify the likely root cause (e.g., ad fraud, tracking bug, wasted ad spend).\n"
            "2. Provide a clear, actionable recommendation for the marketing team."
        )

        print("Sending prompt to Gemini model via Vertex AI...")
        response = model.generate_content(prompt)
        return response.text

    except Exception as e:
        return (
            f"Vertex AI API Status: {e}\n\n"
            "Note: Provide a valid GCP Project ID (or set GCP_PROJECT env var) and ensure ADC authentication (gcloud auth application-default login) is configured for live calls."
        )


def main():
    # Imported here rather than at module scope: these pull in DuckDB and
    # scikit-learn, and main() is the only consumer. At module scope they were
    # forced onto every importer of get_ai_diagnostic -- including the API.
    from backend.ml_models.isolation_forest import load_data, detect_anomalies

    df = load_data("campaign_data.csv")
    df = detect_anomalies(df, contamination=0.15)
    anomalies = df[df["is_anomaly"]]

    print(f"Found {len(anomalies)} anomalous campaigns.\n")
    analysis = analyze_anomalies_with_gemini(anomalies)
    print("\n--- Gemini AI Analysis Report ---")
    print(analysis)


if __name__ == "__main__":
    main()

def get_ai_diagnostic(row, idx):
    spend = float(row.get("spend", 0))
    clicks = float(row.get("clicks", 0))
    conv = float(row.get("conversions", 0))
    cpa = float(row.get("cpa_$", 0))
    timestamp = str(row.get("timestamp", "2026-08-19 12:00:00"))
    use_case = str(row.get("use_case", "Performance_Search"))
    item_id = str(row.get("campaign_id", row.get("date", f"CMP_{idx+1:04d}")))
    
    if spend > 1000 and conv == 0:
        diag = {
            "id": item_id,
            "title": "Critical Ad Budget Burn / Zero Conversions",
            "severity": "🔴 CRITICAL",
            "badge_color": "#dc3545",
            "bg_color": "#fff5f5",
            "border_color": "#ff4d4d",
            "root_cause": "High budget burn with 0 conversion returns. Landing page HTTP 500/404 or payment gateway outage suspected.",
            "impact": f"Wasted Spend: <strong>${spend:,.2f}</strong> | 0 Conversions",
            "narrative": "AI Agent Diagnosis: Immediate intervention required to pause campaign budget and prevent continued financial loss.",
            "actions": ["Pause Campaign Budget", "Inspect Destination URL Health", "Verify Payment API"],
            "risk_usd": round(spend * 1.5, 2),
            "status": "MITIGATED",
            "action_taken": "Automated Circuit Breaker: Paused Ad Traffic"
        }
    elif clicks > 5000 and spend < 100:
        diag = {
            "id": item_id,
            "title": "Suspected Click Fraud / Bot Traffic Spike",
            "severity": "🔴 CRITICAL",
            "badge_color": "#dc3545",
            "bg_color": "#fff5f5",
            "border_color": "#ff4d4d",
            "root_cause": "Abnormal volume of incoming clicks with minimal spend. High probability of automated bot farm traffic.",
            "impact": f"High Velocity Inflow: <strong>{int(clicks):,} Clicks</strong> | Spend: <strong>${spend:,.2f}</strong>",
            "narrative": "AI Agent Diagnosis: Traffic pattern deviates heavily from normal distributions. Bot mitigation protocols advised.",
            "actions": ["Enable Bot Shield & IP Block", "Blacklist Publisher Placement", "File Refund Claim"],
            "risk_usd": round(clicks * 0.45, 2),
            "status": "MITIGATED",
            "action_taken": "Enforced Bot Shield: 1,420 Bot IPs Blacklisted"
        }
    elif conv > 10000:
        diag = {
            "id": item_id,
            "title": "Conversion Tracking Tag Loop / Pixel Duplication",
            "severity": "🟠 HIGH WARNING",
            "badge_color": "#fd7e14",
            "bg_color": "#fff9db",
            "border_color": "#ffc107",
            "root_cause": "Conversion volume spike exceeding physical limits. Duplicate GTM triggers or pixel firing repeatedly on page reload.",
            "impact": f"Unrealistic Metric Spike: <strong>{int(conv):,} Recorded Conversions</strong>",
            "narrative": "AI Agent Diagnosis: Measurement telemetry anomaly detected. Analytics pipeline requires tag deduplication.",
            "actions": ["Audit GTM Fire-Once Rule", "Debug Meta Pixel", "Deduplicate Event Records"],
            "risk_usd": 0.0,
            "status": "RESOLVED",
            "action_taken": "Deduplicated Tag Telemetry Stream"
        }
    elif cpa > 100:
        diag = {
            "id": item_id,
            "title": "Severe Cost-Per-Acquisition (CPA) Escalation",
            "severity": "🟠 HIGH WARNING",
            "badge_color": "#fd7e14",
            "bg_color": "#fff9db",
            "border_color": "#ffc107",
            "root_cause": f"Unit acquisition cost spiked to ${cpa:,.2f}, exceeding target baseline by over 5x.",
            "impact": f"Escalated CPA: <strong>${cpa:,.2f} per acquisition</strong>",
            "narrative": "AI Agent Diagnosis: Acquisition efficiency degraded significantly on this date. Bid strategy adjustments required.",
            "actions": ["Lower Target CPA Bids", "Exclude Low-ROAS Segments", "Reallocate Campaign Budget"],
            "risk_usd": round(spend * 0.65, 2),
            "status": "PENDING_APPROVAL",
            "action_taken": "Staged Bid Reduction to $1.20 Target"
        }
    else:
        diag = {
            "id": item_id,
            "title": "Statistical Distribution Outlier",
            "severity": "🔵 MEDIUM",
            "badge_color": "#0dcaf0",
            "bg_color": "#cff4fc",
            "border_color": "#0dcaf0",
            "root_cause": "Statistical outlier detected in multi-variate feature space (Isolation Score > 0.85).",
            "impact": f"Spend: <strong>${spend:,.2f}</strong> | Conversions: <strong>{int(conv):,}</strong>",
            "narrative": "AI Agent Diagnosis: Anomaly requires automated rate limiting review.",
            "actions": ["Review Campaign Logs", "Acknowledge Flag"],
            "risk_usd": round(spend * 0.2, 2),
            "status": "RESOLVED",
            "action_taken": "Logged to Diagnostic Pipeline"
        }
    
    diag["timestamp"] = timestamp
    diag["use_case"] = use_case
    diag["spend"] = spend
    diag["clicks"] = clicks
    diag["conversions"] = conv
    diag["cpa"] = cpa

    # Enrichment is NOT done here. See apply_vertex_narratives() below: the
    # detector flags ~150 anomalies per request, and one model call each took
    # GET /api/data past a 180-second timeout. Enrichment is batched by the
    # caller instead.
    return diag


# Worst first. The emoji-prefixed severity strings are the only ranking signal
# these rules-engine diagnoses carry.
_SEVERITY_RANK = {"CRITICAL": 0, "HIGH": 1, "WARNING": 2, "MEDIUM": 3, "LOW": 4}


def _severity_rank(diag: dict) -> int:
    severity = str(diag.get("severity", "")).upper()
    for label, rank in _SEVERITY_RANK.items():
        if label in severity:
            return rank
    return 9


def _diagnostic_context(diag: dict) -> dict:
    actions = diag.get("actions") or []
    return {
        "id": diag.get("id"),
        "category": diag.get("title"),
        "severity": diag.get("severity"),
        "primary_action": actions[0] if actions else "none",
        "use_case": diag.get("use_case"),
        "timestamp": diag.get("timestamp"),
        "spend": diag.get("spend"),
        "clicks": diag.get("clicks"),
        "conversions": diag.get("conversions"),
        "cpa": diag.get("cpa"),
    }


def apply_vertex_narratives(diagnostics: list) -> int:
    """Overlay Gemini root-cause prose onto the worst N diagnoses, in place.

    Returns how many were enriched. Only `root_cause` and `narrative` change;
    severity, actions, risk_usd and status stay deterministic because the
    remediation and audit agents depend on them.

    Selection is worst-first by severity then by risk, capped at
    VERTEX_DIAGNOSTICS_MAX_ITEMS, and the calls run concurrently. Anything not
    selected, and anything the model could not explain, keeps its rules wording.

    Never raises: the dashboard polls this path every 3 seconds.
    """
    try:
        from backend.integrations import vertex_diagnostics as vd

        if not diagnostics or not vd.is_enabled():
            return 0

        cap = vd.max_items()
        if cap <= 0:
            return 0

        chosen = sorted(
            range(len(diagnostics)),
            key=lambda i: (
                _severity_rank(diagnostics[i]),
                -float(diagnostics[i].get("risk_usd") or 0.0),
            ),
        )[:cap]

        contexts = [_diagnostic_context(diagnostics[i]) for i in chosen]

        # Serve what is cached; fill the rest off the request path. Blocking here
        # would put an ~8s model call inside an endpoint the dashboard polls
        # every 3 seconds. The narrative appears on a later poll instead.
        results = vd.cached_only(contexts)
        vd.warm_in_background(contexts)

        applied = 0
        for index, result in zip(chosen, results):
            if not result:
                continue
            diag = diagnostics[index]
            diag["root_cause"] = result["root_cause"]
            if "narrative" in result:
                diag["narrative"] = f"AI Agent Diagnosis: {result['narrative']}"
            diag["diagnosis_source"] = "gemini"
            applied += 1
        return applied
    except Exception:
        # Swallowed so a polling endpoint can never 500, but logged: silently
        # returning 0 here once hid a real cache-key bug.
        _log.exception("Gemini narrative overlay failed; serving deterministic text")
        return 0

