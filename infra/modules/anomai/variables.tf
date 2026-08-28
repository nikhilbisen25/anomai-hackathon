# ---------------------------------------------------------------------------
# Core placement
# ---------------------------------------------------------------------------

variable "project_id" {
  description = "GCP project ID. Never hardcoded; supplied per environment via TF_VAR_project_id or terraform.tfvars."
  type        = string

  validation {
    condition     = length(trimspace(var.project_id)) > 0
    error_message = "project_id must be set explicitly; there is no default."
  }
}

variable "region" {
  description = "Single region used for every regional resource (Cloud Run, Artifact Registry, BigQuery, Cloud Build)."
  type        = string
  default     = "asia-south1"
}

variable "environment" {
  description = "Environment short name. Suffixes every resource so multiple environments coexist in one project."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,12}$", var.environment))
    error_message = "environment must be lowercase alphanumeric/hyphen, 2-13 chars (it is used in resource names)."
  }
}

variable "labels" {
  description = "Extra labels merged into every labelable resource."
  type        = map(string)
  default     = {}
}

# ---------------------------------------------------------------------------
# Bootstrap / API enablement
# ---------------------------------------------------------------------------

variable "enable_apis" {
  description = "Enable the required Google APIs from Terraform. Leave true so destroy-then-apply works on a bare project."
  type        = bool
  default     = true
}

variable "api_enablement_settle_seconds" {
  description = "Pause after enabling APIs before creating resources that depend on them. Guards against eventual-consistency failures on a fresh apply."
  type        = string
  default     = "90s"
}

# ---------------------------------------------------------------------------
# Container images
# ---------------------------------------------------------------------------
# Empty string => the bootstrap placeholder image is used. This is what makes
# `terraform destroy && terraform apply` reproducible: on a fresh apply the
# Artifact Registry repository is empty, so referencing an :latest tag that does
# not exist yet would fail service creation. Cloud Build supplies the real image
# on deploy, and ignore_changes in cloudrun.tf keeps Terraform from reverting it.

variable "bootstrap_image" {
  description = "Public placeholder image used when a service image is not supplied. Must be pullable without any Artifact Registry contents."
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "api_image" {
  description = "Fully-qualified image for the api service. Empty means use bootstrap_image."
  type        = string
  default     = ""
}

variable "frontend_image" {
  description = "Fully-qualified image for the frontend service. Empty means use bootstrap_image."
  type        = string
  default     = ""
}

variable "ingestion_consumer_image" {
  description = "Fully-qualified image for the ingestion-consumer service. Empty means use bootstrap_image."
  type        = string
  default     = ""
}

# ---------------------------------------------------------------------------
# Cloud Run scaling / sizing
# ---------------------------------------------------------------------------

variable "api_min_instances" {
  description = "Minimum warm instances for the api service. The demo environment sets this to 1."
  type        = number
  default     = 0
}

variable "frontend_min_instances" {
  description = "Minimum warm instances for the frontend service. The demo environment sets this to 1."
  type        = number
  default     = 0
}

variable "ingestion_consumer_min_instances" {
  description = "Minimum warm instances for the ingestion-consumer service."
  type        = number
  default     = 0
}

variable "api_max_instances" {
  description = "Maximum instances for the api service."
  type        = number
  default     = 10
}

variable "frontend_max_instances" {
  description = "Maximum instances for the frontend service."
  type        = number
  default     = 10
}

variable "ingestion_consumer_max_instances" {
  description = "Maximum instances for the ingestion-consumer service."
  type        = number
  default     = 20
}

variable "api_resources" {
  description = "CPU/memory limits for the api container."
  type        = object({ cpu = string, memory = string })
  default     = { cpu = "1", memory = "2Gi" }
}

variable "frontend_resources" {
  description = "CPU/memory limits for the frontend container."
  type        = object({ cpu = string, memory = string })
  default     = { cpu = "1", memory = "512Mi" }
}

variable "ingestion_consumer_resources" {
  description = "CPU/memory limits for the ingestion-consumer container."
  type        = object({ cpu = string, memory = string })
  default     = { cpu = "1", memory = "512Mi" }
}

# ---------------------------------------------------------------------------
# Access
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Vertex AI root-cause diagnostics
# ---------------------------------------------------------------------------

variable "vertex_diagnostics_enabled" {
  description = "Turn on model-generated root-cause narratives (VERTEX_DIAGNOSTICS_ENABLED). Defaults to false; every failure degrades to the deterministic rules engine."
  type        = bool
  default     = false
}

variable "vertex_location" {
  description = "Region used for Vertex AI. Deliberately separate from var.region: Gemini model availability is regional and does not match the Cloud Run footprint, so pinning them together would couple a model outage to the whole app. Verify your chosen model is served here before enabling."
  type        = string
  default     = "us-central1"
}

variable "vertex_model" {
  description = "Gemini model ID for root-cause narratives. VERIFY against current Vertex AI documentation before deploying: model names and their regional availability both change."
  type        = string
  default     = "gemini-3.6-flash"
}

variable "api_allow_unauthenticated" {
  description = "Grant roles/run.invoker to allUsers on the api service. The dashboard is a browser client calling /api/* directly, so this defaults to true."
  type        = bool
  default     = true
}

variable "frontend_allow_unauthenticated" {
  description = "Grant roles/run.invoker to allUsers on the frontend service."
  type        = bool
  default     = true
}

# ---------------------------------------------------------------------------
# BigQuery
# ---------------------------------------------------------------------------

variable "bq_partition_expiration_days" {
  description = "Partition expiration in days for time-partitioned tables. Set to null to keep partitions forever."
  type        = number
  default     = null
}

variable "bq_delete_contents_on_destroy" {
  description = "Allow terraform destroy to drop a dataset that still holds tables. Must stay true for the destroy/apply round trip to work once data has landed."
  type        = bool
  default     = true
}

# ---------------------------------------------------------------------------
# Secrets
# ---------------------------------------------------------------------------

variable "secrets" {
  description = "Secret Manager entries to create. Map key is the logical secret name; map value is the env var name injected into the api and ingestion-consumer containers. Terraform creates the secret container and one placeholder version only; real values are injected out of band and are never committed."
  type        = map(string)
  default = {
    "gemini-api-key"     = "GEMINI_API_KEY"
    "ads-platform-token" = "ADS_PLATFORM_TOKEN"
  }
}

variable "secret_placeholder" {
  description = "Bootstrap value written to each secret's first version so Cloud Run has a resolvable latest version on a fresh apply. Overwritten out of band with the real value."
  type        = string
  default     = "REPLACE_ME_VIA_GCLOUD_OR_CI"
  sensitive   = true
}

# ---------------------------------------------------------------------------
# Pub/Sub
# ---------------------------------------------------------------------------

variable "pubsub_ack_deadline_seconds" {
  description = "Ack deadline for the telemetry push subscription."
  type        = number
  default     = 60
}

variable "pubsub_message_retention_duration" {
  description = "How long unacked messages are retained on the subscription."
  type        = string
  default     = "604800s"
}

variable "pubsub_max_delivery_attempts" {
  description = "Deliveries attempted before a message is routed to the dead-letter topic."
  type        = number
  default     = 5
}

# ---------------------------------------------------------------------------
# Artifact Registry
# ---------------------------------------------------------------------------

variable "artifact_registry_keep_versions" {
  description = "Number of recent image versions to keep per package. Older untagged versions are deleted by a cleanup policy."
  type        = number
  default     = 10
}

# ---------------------------------------------------------------------------
# CI / Cloud Build
# ---------------------------------------------------------------------------

variable "create_deployer_sa" {
  description = "Create the Cloud Build deployer service account and its bindings. Enable only in the environment CI deploys to (staging)."
  type        = bool
  default     = false
}

variable "github_connection" {
  description = "Optional Cloud Build v2 GitHub trigger. Leave null to skip trigger creation. The underlying host connection requires a one-time manual OAuth authorization in the console and therefore cannot be created by terraform apply from scratch. See infra/README.md."
  type = object({
    connection_id = string
    repository_id = string
    branch_regex  = optional(string, "^main$")
  })
  default = null
}
