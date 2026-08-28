# ---------------------------------------------------------------------------
# Optional: Cloud Build trigger on push to main
# ---------------------------------------------------------------------------
# Disabled unless var.github_connection is supplied.
#
# This is the one piece of the stack that CANNOT be created from nothing by
# `terraform apply`. A Cloud Build v2 host connection to GitHub requires a
# one-time interactive OAuth authorization plus installation of the Cloud Build
# GitHub App on the repository. Neither can be performed by an API call, so the
# connection and repository are treated as pre-existing inputs here rather than
# as resources this module creates. See infra/README.md.

resource "google_cloudbuild_trigger" "main_push" {
  count = var.github_connection != null ? 1 : 0

  project     = var.project_id
  location    = var.region
  name        = "anomai-main-push-${local.suffix}"
  description = "Build the three AnomAI images and deploy them to ${var.environment} on push to main."

  # Guarded rather than indexed directly so a misconfiguration surfaces as the
  # precondition message below instead of an index-out-of-range error.
  service_account = var.create_deployer_sa ? google_service_account.deployer[0].id : null

  repository_event_config {
    repository = "projects/${var.project_id}/locations/${var.region}/connections/${var.github_connection.connection_id}/repositories/${var.github_connection.repository_id}"

    push {
      branch = var.github_connection.branch_regex
    }
  }

  filename = "cloudbuild.yaml"

  substitutions = {
    _REGION      = var.region
    _AR_REPO     = google_artifact_registry_repository.images.repository_id
    _ENVIRONMENT = var.environment
    _API_SERVICE      = local.service_names.api
    _FRONTEND_SERVICE = local.service_names.frontend
    _INGEST_SERVICE   = local.service_names.ingestion_consumer
    _API_SA      = google_service_account.api.email
    _FRONTEND_SA = google_service_account.frontend.email
    _INGEST_SA   = google_service_account.ingestion_consumer.email
  }

  lifecycle {
    precondition {
      condition     = var.create_deployer_sa
      error_message = "github_connection requires create_deployer_sa = true: the trigger runs as the deployer service account."
    }
  }
}
