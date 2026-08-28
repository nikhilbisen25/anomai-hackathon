# ---------------------------------------------------------------------------
# Service accounts: one identity per service, plus a push identity and an
# optional CI deployer. No service reuses another's identity and no service
# runs as the Compute Engine default SA.
# ---------------------------------------------------------------------------

resource "google_service_account" "api" {
  project      = var.project_id
  account_id   = local.sa_ids.api
  display_name = "AnomAI api (${var.environment})"
  description  = "Runtime identity for the FastAPI service. Reads/writes the AnomAI dataset and publishes telemetry."

  depends_on = [time_sleep.api_enablement]
}

resource "google_service_account" "frontend" {
  project      = var.project_id
  account_id   = local.sa_ids.frontend
  display_name = "AnomAI frontend (${var.environment})"
  description  = "Runtime identity for the dashboard. Intentionally holds no project roles."

  depends_on = [time_sleep.api_enablement]
}

resource "google_service_account" "ingestion_consumer" {
  project      = var.project_id
  account_id   = local.sa_ids.ingestion_consumer
  display_name = "AnomAI ingestion-consumer (${var.environment})"
  description  = "Runtime identity for the Pub/Sub push consumer. Streams rows into raw_telemetry."

  depends_on = [time_sleep.api_enablement]
}

resource "google_service_account" "pubsub_push" {
  project      = var.project_id
  account_id   = local.sa_ids.pubsub_push
  display_name = "AnomAI Pub/Sub push (${var.environment})"
  description  = "OIDC identity Pub/Sub impersonates to invoke the ingestion-consumer. Its only permission is invoking that one service."

  depends_on = [time_sleep.api_enablement]
}

# ---------------------------------------------------------------------------
# api service account
# ---------------------------------------------------------------------------
# Dataset-scoped, not project-scoped: the api can edit data in its own dataset
# and nothing else in the project.

resource "google_bigquery_dataset_iam_member" "api_data_editor" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.anomai.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.api.email}"
}

# jobUser is project-scoped by design in BigQuery: running a query is a project
# operation. It grants no data access on its own.
resource "google_project_iam_member" "api_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.api.email}"
}

resource "google_pubsub_topic_iam_member" "api_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.telemetry.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_service_account.api.email}"
}

# Vertex AI, for the Gemini root-cause diagnostics path.
resource "google_project_iam_member" "api_aiplatform_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.api.email}"
}

# ---------------------------------------------------------------------------
# ingestion-consumer service account
# ---------------------------------------------------------------------------
# Streaming inserts only, so dataEditor on the dataset is sufficient; it
# deliberately gets no bigquery.jobUser and no Pub/Sub roles (push delivery is
# authenticated as the push SA, not as the consumer).

resource "google_bigquery_dataset_iam_member" "ingestion_data_editor" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.anomai.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.ingestion_consumer.email}"
}

# ---------------------------------------------------------------------------
# frontend service account
# ---------------------------------------------------------------------------
# No bindings. The frontend serves a static export and reverse-proxies /api to
# the api service over public HTTPS; it needs no Google API access at all.

# ---------------------------------------------------------------------------
# Pub/Sub service agent
# ---------------------------------------------------------------------------
# Creating the agent explicitly (rather than relying on it appearing lazily on
# first API use) is what makes the push subscription apply cleanly on a fresh
# project immediately after `terraform destroy`.

resource "google_project_service_identity" "pubsub" {
  provider = google-beta
  project  = var.project_id
  service  = "pubsub.googleapis.com"

  depends_on = [time_sleep.api_enablement]
}

# Scoped to the single push SA rather than granted project-wide.
resource "google_service_account_iam_member" "pubsub_agent_token_creator" {
  service_account_id = google_service_account.pubsub_push.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_project_service_identity.pubsub.email}"
}

# Dead-lettering: the agent publishes expired messages to the DLQ topic and
# acknowledges them on the source subscription.
resource "google_pubsub_topic_iam_member" "pubsub_agent_dlq_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.telemetry_dlq.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_project_service_identity.pubsub.email}"
}

resource "google_pubsub_subscription_iam_member" "pubsub_agent_subscriber" {
  project      = var.project_id
  subscription = google_pubsub_subscription.telemetry_push.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_project_service_identity.pubsub.email}"
}

# ---------------------------------------------------------------------------
# Optional Cloud Build deployer
# ---------------------------------------------------------------------------

resource "google_service_account" "deployer" {
  count = var.create_deployer_sa ? 1 : 0

  project      = var.project_id
  account_id   = local.sa_ids.deployer
  display_name = "AnomAI Cloud Build deployer (${var.environment})"
  description  = "Build identity: pushes images to this environment's Artifact Registry repo and deploys the three Cloud Run services."

  depends_on = [time_sleep.api_enablement]
}

# Repository-scoped write, not project-wide artifactregistry.writer.
resource "google_artifact_registry_repository_iam_member" "deployer_writer" {
  count = var.create_deployer_sa ? 1 : 0

  project    = var.project_id
  location   = google_artifact_registry_repository.images.location
  repository = google_artifact_registry_repository.images.name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer[0].email}"
}

# run.developer (not run.admin): can deploy revisions, cannot change IAM policy
# on the services.
resource "google_project_iam_member" "deployer_run_developer" {
  count = var.create_deployer_sa ? 1 : 0

  project = var.project_id
  role    = "roles/run.developer"
  member  = "serviceAccount:${google_service_account.deployer[0].email}"
}

resource "google_project_iam_member" "deployer_log_writer" {
  count = var.create_deployer_sa ? 1 : 0

  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.deployer[0].email}"
}

# actAs, granted per runtime SA rather than project-wide, so the deployer can
# only launch revisions running as these three identities.
resource "google_service_account_iam_member" "deployer_act_as" {
  for_each = var.create_deployer_sa ? {
    api                = google_service_account.api.name
    frontend           = google_service_account.frontend.name
    ingestion_consumer = google_service_account.ingestion_consumer.name
  } : {}

  service_account_id = each.value
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer[0].email}"
}
