# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
# These are the verification surface: after `terraform apply`, every value the
# CI pipeline or an operator needs should be readable from `terraform output`
# without inspecting the console.

output "project_id" {
  description = "Project this environment was applied to."
  value       = var.project_id
}

output "project_number" {
  description = "Project number, useful when granting roles to Google-managed service agents by hand."
  value       = data.google_project.this.number
}

output "region" {
  description = "Region every regional resource was created in."
  value       = var.region
}

output "environment" {
  description = "Environment short name."
  value       = var.environment
}

# --- Cloud Run -------------------------------------------------------------

output "api_url" {
  description = "Public HTTPS URL of the api service."
  value       = google_cloud_run_v2_service.api.uri
}

output "frontend_url" {
  description = "Public HTTPS URL of the dashboard. This is the entry point for a demo."
  value       = google_cloud_run_v2_service.frontend.uri
}

output "ingestion_consumer_url" {
  description = "URL of the ingestion consumer. Requires an OIDC token; not publicly invokable."
  value       = google_cloud_run_v2_service.ingestion_consumer.uri
}

output "cloud_run_services" {
  description = "Cloud Run service names, for gcloud run deploy."
  value       = local.service_names
}

output "cloud_run_min_instances" {
  description = "Effective min_instances per service. demo is expected to show api = 1 and frontend = 1."
  value = {
    api                = var.api_min_instances
    frontend           = var.frontend_min_instances
    ingestion_consumer = var.ingestion_consumer_min_instances
  }
}

output "images_in_use" {
  description = "Image each service was created with. A bootstrap placeholder here means Cloud Build has not deployed a real image to this environment yet."
  value = {
    api                = local.api_image
    frontend           = local.frontend_image
    ingestion_consumer = local.ingestion_consumer_image
  }
}

output "using_bootstrap_images" {
  description = "True when at least one service is still running the public placeholder image."
  value = anytrue([
    var.api_image == "",
    var.frontend_image == "",
    var.ingestion_consumer_image == "",
  ])
}

# --- Artifact Registry -----------------------------------------------------

output "artifact_registry_repository" {
  description = "Artifact Registry repository ID for this environment."
  value       = google_artifact_registry_repository.images.repository_id
}

output "artifact_registry_host" {
  description = "Docker registry host for this region."
  value       = "${var.region}-docker.pkg.dev"
}

output "image_prefix" {
  description = "Prefix to tag images with, e.g. <prefix>/api:<sha>."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
}

# --- BigQuery --------------------------------------------------------------

output "bigquery_dataset_id" {
  description = "BigQuery dataset ID."
  value       = google_bigquery_dataset.anomai.dataset_id
}

output "bigquery_tables" {
  description = "Fully-qualified table IDs, ready to paste into a query."
  value = {
    raw_telemetry      = "${var.project_id}.${google_bigquery_dataset.anomai.dataset_id}.${google_bigquery_table.raw_telemetry.table_id}"
    normalized_metrics = "${var.project_id}.${google_bigquery_dataset.anomai.dataset_id}.${google_bigquery_table.normalized_metrics.table_id}"
    anomalies          = "${var.project_id}.${google_bigquery_dataset.anomai.dataset_id}.${google_bigquery_table.anomalies.table_id}"
    audit_log          = "${var.project_id}.${google_bigquery_dataset.anomai.dataset_id}.${google_bigquery_table.audit_log.table_id}"
  }
}

# --- Pub/Sub ---------------------------------------------------------------

output "pubsub_topic" {
  description = "Telemetry ingestion topic name."
  value       = google_pubsub_topic.telemetry.name
}

output "pubsub_subscription" {
  description = "Push subscription delivering telemetry to the ingestion consumer."
  value       = google_pubsub_subscription.telemetry_push.name
}

output "pubsub_dead_letter_topic" {
  description = "Dead-letter topic for messages that exceed max delivery attempts."
  value       = google_pubsub_topic.telemetry_dlq.name
}

output "pubsub_push_endpoint" {
  description = "Resolved push endpoint. Confirms the subscription is wired to the live consumer URL."
  value       = google_pubsub_subscription.telemetry_push.push_config[0].push_endpoint
}

# --- Identities ------------------------------------------------------------

output "service_accounts" {
  description = "One runtime identity per service, plus the Pub/Sub push identity."
  value = {
    api                = google_service_account.api.email
    frontend           = google_service_account.frontend.email
    ingestion_consumer = google_service_account.ingestion_consumer.email
    pubsub_push        = google_service_account.pubsub_push.email
  }
}

output "deployer_service_account" {
  description = "Cloud Build deployer identity, or null when this environment does not receive CI deploys."
  value       = var.create_deployer_sa ? google_service_account.deployer[0].email : null
}

# --- Secrets ---------------------------------------------------------------

output "secret_ids" {
  description = "Secret Manager secret IDs created for this environment. Values are placeholders until injected out of band."
  value       = { for k, v in google_secret_manager_secret.app : k => v.secret_id }
}

output "secret_injection_commands" {
  description = "Copy-paste commands to replace each placeholder with a real value. Run these after the first apply."
  value = [
    for k, v in google_secret_manager_secret.app :
    "printf %s \"$${${var.secrets[k]}}\" | gcloud secrets versions add ${v.secret_id} --project=${var.project_id} --data-file=-"
  ]
}

# --- CI --------------------------------------------------------------------

output "cloudbuild_trigger_name" {
  description = "Cloud Build trigger name, or null when no GitHub connection was supplied."
  value       = var.github_connection != null ? google_cloudbuild_trigger.main_push[0].name : null
}

output "cloudbuild_substitutions" {
  description = "Substitution values cloudbuild.yaml expects for this environment. Use these if you create the trigger by hand."
  value = {
    _REGION           = var.region
    _AR_REPO          = google_artifact_registry_repository.images.repository_id
    _ENVIRONMENT      = var.environment
    _API_SERVICE      = local.service_names.api
    _FRONTEND_SERVICE = local.service_names.frontend
    _INGEST_SERVICE   = local.service_names.ingestion_consumer
    _API_SA           = google_service_account.api.email
    _FRONTEND_SA      = google_service_account.frontend.email
    _INGEST_SA        = google_service_account.ingestion_consumer.email
  }
}
