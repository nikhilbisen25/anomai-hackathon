# ---------------------------------------------------------------------------
# Shared naming, labels and derived values
# ---------------------------------------------------------------------------

locals {
  suffix = var.environment

  labels = merge(
    {
      app         = "anomai"
      environment = var.environment
      managed-by  = "terraform"
    },
    var.labels,
  )

  # BigQuery dataset IDs allow only letters, numbers and underscores.
  dataset_id = "anomai_${replace(var.environment, "-", "_")}"

  ar_repo_id = "anomai-${local.suffix}"

  # Effective images. See variables.tf for why the placeholder exists.
  api_image                = var.api_image != "" ? var.api_image : var.bootstrap_image
  frontend_image           = var.frontend_image != "" ? var.frontend_image : var.bootstrap_image
  ingestion_consumer_image = var.ingestion_consumer_image != "" ? var.ingestion_consumer_image : var.bootstrap_image

  service_names = {
    api                = "anomai-api-${local.suffix}"
    frontend           = "anomai-frontend-${local.suffix}"
    ingestion_consumer = "anomai-ingestion-consumer-${local.suffix}"
  }

  # Service account IDs are capped at 30 characters.
  sa_ids = {
    api                = substr("anomai-api-${local.suffix}", 0, 30)
    frontend           = substr("anomai-fe-${local.suffix}", 0, 30)
    ingestion_consumer = substr("anomai-ingest-${local.suffix}", 0, 30)
    pubsub_push        = substr("anomai-psh-${local.suffix}", 0, 30)
    deployer           = substr("anomai-deployer-${local.suffix}", 0, 30)
  }

  required_apis = [
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "serviceusage.googleapis.com",
    "artifactregistry.googleapis.com",
    "run.googleapis.com",
    "pubsub.googleapis.com",
    "bigquery.googleapis.com",
    "secretmanager.googleapis.com",
    "cloudbuild.googleapis.com",
    "logging.googleapis.com",
    "aiplatform.googleapis.com",
  ]
}

# ---------------------------------------------------------------------------
# API enablement
# ---------------------------------------------------------------------------
# disable_on_destroy = false on purpose: turning APIs off during `terraform
# destroy` can orphan resources owned by other stacks in the same project and
# makes the subsequent apply much slower. The APIs are cheap to leave enabled.

resource "google_project_service" "required" {
  for_each = var.enable_apis ? toset(local.required_apis) : toset([])

  project = var.project_id
  service = each.value

  disable_on_destroy         = false
  disable_dependent_services = false
}

# Newly enabled APIs are not immediately usable. Everything downstream depends
# on this wait so a fresh apply on a bare project does not race the control plane.
resource "time_sleep" "api_enablement" {
  create_duration = var.api_enablement_settle_seconds

  triggers = {
    apis = join(",", [for s in google_project_service.required : s.service])
  }
}

data "google_project" "this" {
  project_id = var.project_id

  depends_on = [time_sleep.api_enablement]
}

# ---------------------------------------------------------------------------
# Artifact Registry
# ---------------------------------------------------------------------------
# One repository per environment. The repository is namespaced by environment
# rather than shared so that `terraform destroy` on one environment can never
# delete images another environment is still serving.

resource "google_artifact_registry_repository" "images" {
  project       = var.project_id
  location      = var.region
  repository_id = local.ar_repo_id
  description   = "AnomAI container images (${var.environment})"
  format        = "DOCKER"
  labels        = local.labels

  cleanup_policies {
    id     = "keep-recent-versions"
    action = "KEEP"
    most_recent_versions {
      keep_count = var.artifact_registry_keep_versions
    }
  }

  cleanup_policies {
    id     = "delete-untagged-after-30d"
    action = "DELETE"
    condition {
      tag_state  = "UNTAGGED"
      older_than = "2592000s"
    }
  }

  depends_on = [time_sleep.api_enablement]
}
