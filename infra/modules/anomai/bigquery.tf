# ---------------------------------------------------------------------------
# BigQuery: dataset + four tables
# ---------------------------------------------------------------------------
# Every table sets deletion_protection = false and the dataset sets
# delete_contents_on_destroy, because the provider defaults (true / false) make
# `terraform destroy` fail as soon as any row has been written.

resource "google_bigquery_dataset" "anomai" {
  project    = var.project_id
  dataset_id = local.dataset_id
  location   = var.region

  friendly_name = "AnomAI (${var.environment})"
  description   = "Cross-channel marketing telemetry, normalized metrics, detected anomalies and the governance audit trail."

  labels                     = local.labels
  delete_contents_on_destroy = var.bq_delete_contents_on_destroy

  depends_on = [time_sleep.api_enablement]
}

# --- raw_telemetry ---------------------------------------------------------
# Landing zone. Mirrors the client_<brand>.csv row shape plus the envelope
# fields the Pub/Sub ingestion path adds. raw_payload keeps the unmodified
# message so a bad normalization can be replayed.

resource "google_bigquery_table" "raw_telemetry" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.anomai.dataset_id
  table_id   = "raw_telemetry"

  deletion_protection = false
  labels              = local.labels
  description         = "Append-only landing table for telemetry arriving on the Pub/Sub topic."

  time_partitioning {
    type                     = "DAY"
    field                    = "event_timestamp"
    expiration_ms            = var.bq_partition_expiration_days == null ? null : var.bq_partition_expiration_days * 86400000
    require_partition_filter = false
  }

  clustering = ["brand", "campaign_id"]

  schema = jsonencode([
    { name = "record_id", type = "STRING", mode = "REQUIRED", description = "Source row identifier, e.g. REC_000000." },
    { name = "event_timestamp", type = "TIMESTAMP", mode = "REQUIRED", description = "When the telemetry event occurred at source." },
    { name = "ingested_at", type = "TIMESTAMP", mode = "REQUIRED", description = "When the ingestion consumer wrote the row." },
    { name = "brand", type = "STRING", mode = "NULLABLE", description = "Tenant/account, e.g. nike, apple, spotify." },
    { name = "source_channel", type = "STRING", mode = "NULLABLE", description = "paid | social | crm | web." },
    { name = "campaign_id", type = "STRING", mode = "NULLABLE" },
    { name = "use_case", type = "STRING", mode = "NULLABLE", description = "Campaign objective, e.g. Retargeting." },
    { name = "impressions", type = "INT64", mode = "NULLABLE" },
    { name = "clicks", type = "INT64", mode = "NULLABLE" },
    { name = "spend", type = "NUMERIC", mode = "NULLABLE" },
    { name = "conversions", type = "INT64", mode = "NULLABLE" },
    { name = "cpa", type = "NUMERIC", mode = "NULLABLE", description = "Cost per acquisition; cpa_$ in the CSV source." },
    { name = "revenue", type = "NUMERIC", mode = "NULLABLE" },
    { name = "bounce_rate", type = "FLOAT64", mode = "NULLABLE" },
    { name = "pubsub_message_id", type = "STRING", mode = "NULLABLE", description = "Pub/Sub message ID, for idempotent replay." },
    { name = "raw_payload", type = "JSON", mode = "NULLABLE", description = "Unmodified message body as received." },
  ])
}

# --- normalized_metrics ----------------------------------------------------
# Conformed, windowed metrics across channels. This is the table the dashboard
# aggregations and the detector read from.

resource "google_bigquery_table" "normalized_metrics" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.anomai.dataset_id
  table_id   = "normalized_metrics"

  deletion_protection = false
  labels              = local.labels
  description         = "Conformed cross-channel metrics, one row per campaign per time window."

  time_partitioning {
    type          = "DAY"
    field         = "window_start"
    expiration_ms = var.bq_partition_expiration_days == null ? null : var.bq_partition_expiration_days * 86400000
  }

  clustering = ["brand", "source_channel", "campaign_id"]

  schema = jsonencode([
    { name = "window_start", type = "TIMESTAMP", mode = "REQUIRED", description = "Inclusive start of the aggregation window." },
    { name = "window_end", type = "TIMESTAMP", mode = "REQUIRED", description = "Exclusive end of the aggregation window." },
    { name = "brand", type = "STRING", mode = "NULLABLE" },
    { name = "source_channel", type = "STRING", mode = "NULLABLE" },
    { name = "campaign_id", type = "STRING", mode = "NULLABLE" },
    { name = "use_case", type = "STRING", mode = "NULLABLE" },
    { name = "impressions", type = "INT64", mode = "NULLABLE" },
    { name = "clicks", type = "INT64", mode = "NULLABLE" },
    { name = "spend", type = "NUMERIC", mode = "NULLABLE" },
    { name = "conversions", type = "INT64", mode = "NULLABLE" },
    { name = "revenue", type = "NUMERIC", mode = "NULLABLE" },
    { name = "cpa", type = "NUMERIC", mode = "NULLABLE" },
    { name = "ctr", type = "FLOAT64", mode = "NULLABLE", description = "clicks / impressions." },
    { name = "roas", type = "FLOAT64", mode = "NULLABLE", description = "revenue / spend." },
    { name = "bounce_rate", type = "FLOAT64", mode = "NULLABLE" },
    { name = "record_count", type = "INT64", mode = "NULLABLE", description = "Raw rows folded into this window." },
    { name = "computed_at", type = "TIMESTAMP", mode = "REQUIRED" },
  ])
}

# --- anomalies -------------------------------------------------------------

resource "google_bigquery_table" "anomalies" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.anomai.dataset_id
  table_id   = "anomalies"

  deletion_protection = false
  labels              = local.labels
  description         = "Anomalies emitted by the detection agents, with the diagnosis and recommended action."

  time_partitioning {
    type          = "DAY"
    field         = "detected_at"
    expiration_ms = var.bq_partition_expiration_days == null ? null : var.bq_partition_expiration_days * 86400000
  }

  clustering = ["brand", "severity", "campaign_id"]

  schema = jsonencode([
    { name = "anomaly_id", type = "STRING", mode = "REQUIRED" },
    { name = "detected_at", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "event_timestamp", type = "TIMESTAMP", mode = "NULLABLE", description = "Timestamp of the offending source row." },
    { name = "record_id", type = "STRING", mode = "NULLABLE" },
    { name = "brand", type = "STRING", mode = "NULLABLE" },
    { name = "source_channel", type = "STRING", mode = "NULLABLE" },
    { name = "campaign_id", type = "STRING", mode = "NULLABLE" },
    { name = "detector", type = "STRING", mode = "NULLABLE", description = "isolation_forest | bqml_arima_plus | rule." },
    { name = "anomaly_type", type = "STRING", mode = "NULLABLE", description = "e.g. BOT_FLOOD, PIXEL_LOOP, 500_OUTAGE, CPA_SPIKE." },
    { name = "anomaly_score", type = "FLOAT64", mode = "NULLABLE" },
    { name = "severity", type = "STRING", mode = "NULLABLE", description = "LOW | MEDIUM | HIGH | CRITICAL." },
    { name = "diagnosis", type = "STRING", mode = "NULLABLE", description = "Root-cause narrative from the diagnostics agent." },
    { name = "recommended_action", type = "STRING", mode = "NULLABLE", description = "Action code proposed to the remediation agent." },
    { name = "mitigated_risk_usd", type = "NUMERIC", mode = "NULLABLE" },
    { name = "metrics", type = "JSON", mode = "NULLABLE", description = "Metric snapshot that triggered the detection." },
  ])
}

# --- audit_log -------------------------------------------------------------
# Governance trail. Field names follow the receipt dict produced by the
# remediation agent and the simulator so writes need no remapping.

resource "google_bigquery_table" "audit_log" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.anomai.dataset_id
  table_id   = "audit_log"

  deletion_protection = false
  labels              = local.labels
  description         = "Immutable governance trail of every action proposed or executed, with its cryptographic receipt."

  time_partitioning {
    type          = "DAY"
    field         = "event_timestamp"
    expiration_ms = var.bq_partition_expiration_days == null ? null : var.bq_partition_expiration_days * 86400000
  }

  clustering = ["brand", "actor_type", "action_code"]

  schema = jsonencode([
    { name = "audit_id", type = "STRING", mode = "REQUIRED", description = "Action ID, e.g. ACT-123456." },
    { name = "event_timestamp", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "receipt_id", type = "STRING", mode = "NULLABLE" },
    { name = "receipt_hash", type = "STRING", mode = "NULLABLE", description = "Full SHA-256 of the action receipt." },
    { name = "anomaly_id", type = "STRING", mode = "NULLABLE", description = "Anomaly this action responded to." },
    { name = "record_id", type = "STRING", mode = "NULLABLE" },
    { name = "brand", type = "STRING", mode = "NULLABLE" },
    { name = "campaign_id", type = "STRING", mode = "NULLABLE" },
    { name = "fleet", type = "STRING", mode = "NULLABLE" },
    { name = "actor", type = "STRING", mode = "NULLABLE", description = "e.g. Agent_04_Remediation, Human Operator." },
    { name = "actor_type", type = "STRING", mode = "NULLABLE", description = "agent | human | system." },
    { name = "triggered_by", type = "STRING", mode = "NULLABLE" },
    { name = "action_code", type = "STRING", mode = "NULLABLE", description = "e.g. BUDGET_PAUSED, BOT_SHIELD_ENABLED." },
    { name = "action_name", type = "STRING", mode = "NULLABLE" },
    { name = "status", type = "STRING", mode = "NULLABLE", description = "PROPOSED | EXECUTED | FAILED | VERIFIED." },
    { name = "sla_compliance", type = "STRING", mode = "NULLABLE" },
    { name = "mitigated_risk_usd", type = "NUMERIC", mode = "NULLABLE" },
    { name = "details", type = "JSON", mode = "NULLABLE", description = "Full receipt payload." },
  ])
}
