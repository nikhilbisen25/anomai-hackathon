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

  # See infra/envs/staging/main.tf for the remote-state bootstrap commands.
  #
  # backend "gcs" {
  #   prefix = "anomai/demo"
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
  environment = "demo"

  labels = {
    cost-center = "marketing"
    tier        = "demo"
  }

  # The point of the demo environment: no cold start on the two surfaces a
  # live audience actually touches. This costs one always-on instance each.
  api_min_instances      = 1
  frontend_min_instances = 1

  # The consumer is driven by Pub/Sub, not by a human waiting on a page, so it
  # still scales to zero.
  ingestion_consumer_min_instances = 0

  api_max_instances                = 8
  frontend_max_instances           = 8
  ingestion_consumer_max_instances = 10

  # CI deploys to staging only. Demo is promoted by hand, so it has no build
  # identity and no trigger.
  create_deployer_sa = false
  github_connection  = null

  # Promote a specific, already-built image here rather than tracking main.
  api_image                = var.api_image
  frontend_image           = var.frontend_image
  ingestion_consumer_image = var.ingestion_consumer_image

  # Retain demo data longer than staging so a rehearsal has history to show.
  bq_partition_expiration_days = 90

  # Vertex AI root-cause narratives. This is the environment the demo is
  # recorded against, so this is the one that should be flipped on -- after the
  # model ID has been verified in vertex_location.
  vertex_diagnostics_enabled = var.vertex_diagnostics_enabled
  vertex_location            = var.vertex_location
  vertex_model               = var.vertex_model
}
