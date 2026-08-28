terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.12"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 6.12"
    }
    time = {
      source  = "hashicorp/time"
      version = "~> 0.12"
    }
  }

  # Remote state. Commented out so a fresh clone can `terraform init` with no
  # prerequisites; the bucket must exist before this is enabled, which is why it
  # is not managed by this configuration.
  #
  #   gsutil mb -l asia-south1 -p "$PROJECT_ID" gs://anomai-tfstate-$PROJECT_ID
  #   gsutil versioning set on gs://anomai-tfstate-$PROJECT_ID
  #   terraform init -backend-config="bucket=anomai-tfstate-$PROJECT_ID"
  #
  # backend "gcs" {
  #   prefix = "anomai/staging"
  # }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
}

module "anomai" {
  source = "../../modules/anomai"

  project_id  = var.project_id
  region      = var.region
  environment = "staging"

  labels = {
    cost-center = "engineering"
    tier        = "non-prod"
  }

  # Cost-optimized: everything scales to zero between uses.
  api_min_instances                = 0
  frontend_min_instances           = 0
  ingestion_consumer_min_instances = 0

  api_max_instances                = 4
  frontend_max_instances           = 4
  ingestion_consumer_max_instances = 10

  # Staging is the only environment CI deploys to, so it owns the build identity.
  create_deployer_sa = true

  # Optional: set in terraform.tfvars once the GitHub host connection exists.
  github_connection = var.github_connection

  # Left empty on purpose. Cloud Build supplies the real images; see
  # infra/README.md for why the placeholder exists.
  api_image                = var.api_image
  frontend_image           = var.frontend_image
  ingestion_consumer_image = var.ingestion_consumer_image

  # Keep staging storage bounded.
  bq_partition_expiration_days = 30

  # Vertex AI root-cause narratives. Off until the model ID is verified.
  vertex_diagnostics_enabled = var.vertex_diagnostics_enabled
  vertex_location            = var.vertex_location
  vertex_model               = var.vertex_model
}
