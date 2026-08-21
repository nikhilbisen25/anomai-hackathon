"""BQML Anomaly Detection Pipeline.

Runs BigQuery ML ARIMA_PLUS model training and anomaly detection daily,
extracting rows where is_anomaly = TRUE and formatting them into a JSON payload.
"""

import json
import os
import sys
import warnings

# Disable mTLS endpoint lookup to avoid requiring pyOpenSSL in environments without it
os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"
os.environ["GOOGLE_API_USE_MTLS_ENDPOINT"] = "never"
from typing import Any, Dict, List, Optional
import pandas as pd

warnings.filterwarnings("ignore")

try:
    from google.cloud import bigquery
    BIGQUERY_AVAILABLE = True
except ImportError:
    BIGQUERY_AVAILABLE = False


def train_bqml_model(
    client: "bigquery.Client",
    dataset_id: str,
    table_name: str = "daily_campaign_metrics",
    model_name: str = "campaign_anomaly_model",
) -> None:
    """Trains or replaces the BQML ARIMA_PLUS anomaly detection model."""
    query = f"""
    CREATE OR REPLACE MODEL `{dataset_id}.{model_name}`
    OPTIONS(
      model_type='ARIMA_PLUS',
      time_series_timestamp_col='campaign_date',
      time_series_data_col='cpa'
    ) AS
    SELECT 
      campaign_date, 
      cpa 
    FROM `{dataset_id}.{table_name}`;
    """
    print(f"Training BQML model `{dataset_id}.{model_name}`...")
    query_job = client.query(query)
    query_job.result()  # Wait for job to complete
    print(f"Successfully trained model `{dataset_id}.{model_name}`.")


def detect_anomalies(
    client: "bigquery.Client",
    dataset_id: str,
    model_name: str = "campaign_anomaly_model",
    anomaly_threshold: float = 0.95,
) -> List[Dict[str, Any]]:
    """Runs ML.DETECT_ANOMALIES and returns rows where is_anomaly = TRUE."""
    query = f"""
    SELECT *
    FROM ML.DETECT_ANOMALIES(
      MODEL `{dataset_id}.{model_name}`,
      STRUCT({anomaly_threshold} AS anomaly_prob_threshold)
    )
    WHERE is_anomaly = TRUE;
    """
    print(f"Detecting anomalies using model `{dataset_id}.{model_name}` (threshold={anomaly_threshold})...")
    query_job = client.query(query)
    results = query_job.result()

    # Convert BigQuery Row objects into a list of dicts
    records = []
    for row in results:
        row_dict = dict(row.items())
        # Convert timestamp/date fields to ISO string format for JSON serialization
        for key, val in row_dict.items():
            if hasattr(val, "isoformat"):
                row_dict[key] = val.isoformat()
        records.append(row_dict)

    return records


def run_daily_pipeline(
    project_id: Optional[str] = None,
    dataset_id: str = "my_dataset",
    model_name: str = "campaign_anomaly_model",
    table_name: str = "daily_campaign_metrics",
    anomaly_threshold: float = 0.95,
    train_model: bool = True,
) -> str:
    """Executes the daily BQML pipeline and returns a JSON payload of detected anomalies."""
    if not BIGQUERY_AVAILABLE:
        print("Error: google-cloud-bigquery package is not installed.", file=sys.stderr)
        return json.dumps({"error": "google-cloud-bigquery package not installed."})

    project_id = (
        project_id
        or os.environ.get("GCP_PROJECT")
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
    )

    try:
        client = bigquery.Client(project=project_id)
        
        # 1. Train or update the model
        if train_model:
            train_bqml_model(client, dataset_id, table_name, model_name)

        # 2. Detect anomalies
        anomalies = detect_anomalies(client, dataset_id, model_name, anomaly_threshold)
        
        # 3. Format as JSON payload
        payload = {
            "status": "success",
            "anomaly_count": len(anomalies),
            "anomaly_threshold": anomaly_threshold,
            "anomalies": anomalies,
        }
        json_output = json.dumps(payload, indent=2)
        return json_output

    except Exception as e:
        error_payload = {
            "status": "error",
            "error_type": type(e).__name__,
            "message": str(e),
            "note": "Ensure GCP_PROJECT is set to a project with BigQuery access (`export GCP_PROJECT=my-project-id`)."
        }
        return json.dumps(error_payload, indent=2)


def main():
    print("--- Starting BQML Anomaly Detection Pipeline ---")
    dataset_id = os.environ.get("BQ_DATASET", "my_dataset")
    project_id = (
        os.environ.get("GCP_PROJECT")
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or "cybagexl-staging"
    )

    json_payload = run_daily_pipeline(
        project_id=project_id,
        dataset_id=dataset_id,
        train_model=False,
    )
    
    print("\n--- Output JSON Payload ---")
    print(json_payload)


if __name__ == "__main__":
    main()
