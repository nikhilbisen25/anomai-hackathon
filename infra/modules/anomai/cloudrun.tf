# ---------------------------------------------------------------------------
# Cloud Run services
# ---------------------------------------------------------------------------
# Two settings on every service are load-bearing for the destroy/apply contract:
#
#   deletion_protection = false
#       google_cloud_run_v2_service defaults this to TRUE in provider v6.
#       Left at the default, `terraform destroy` fails outright.
#
#   lifecycle.ignore_changes on the image
#       Cloud Build deploys the real image. Without this, the next
#       `terraform apply` would roll every service back to the bootstrap
#       placeholder.
# ---------------------------------------------------------------------------

locals {
  common_env = {
    ENVIRONMENT            = var.environment
    GCP_PROJECT            = var.project_id
    GOOGLE_CLOUD_PROJECT   = var.project_id
    GCP_REGION             = var.region
    BQ_DATASET             = google_bigquery_dataset.anomai.dataset_id
    BQ_RAW_TABLE           = google_bigquery_table.raw_telemetry.table_id
    BQ_METRICS_TABLE       = google_bigquery_table.normalized_metrics.table_id
    BQ_ANOMALIES_TABLE     = google_bigquery_table.anomalies.table_id
    BQ_AUDIT_TABLE         = google_bigquery_table.audit_log.table_id
    PUBSUB_TELEMETRY_TOPIC = google_pubsub_topic.telemetry.name

    # Vertex AI. GOOGLE_GENAI_USE_VERTEXAI switches google-genai from the public
    # Gemini API onto Vertex, where it authenticates as the service account and
    # needs no API key. GOOGLE_CLOUD_LOCATION is the Vertex region, which is
    # intentionally not var.region.
    GOOGLE_GENAI_USE_VERTEXAI   = "TRUE"
    GOOGLE_CLOUD_LOCATION       = var.vertex_location
    VERTEX_DIAGNOSTICS_ENABLED  = var.vertex_diagnostics_enabled ? "true" : "false"
    VERTEX_DIAGNOSTICS_MODEL    = var.vertex_model
  }
}

# --- api -------------------------------------------------------------------

resource "google_cloud_run_v2_service" "api" {
  project  = var.project_id
  name     = local.service_names.api
  location = var.region
  labels   = local.labels

  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account = google_service_account.api.email
    timeout         = "300s"

    scaling {
      min_instance_count = var.api_min_instances
      max_instance_count = var.api_max_instances
    }

    containers {
      image = local.api_image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = var.api_resources.cpu
          memory = var.api_resources.memory
        }
        cpu_idle          = var.api_min_instances == 0
        startup_cpu_boost = true
      }

      dynamic "env" {
        for_each = local.common_env
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = var.secrets
        content {
          name = env.value
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.app[env.key].secret_id
              version = "latest"
            }
          }
        }
      }

      # TCP rather than HTTP: the bootstrap placeholder image serves no known
      # health path, so an HTTP probe would break the first apply.
      startup_probe {
        tcp_socket {
          port = 8080
        }
        initial_delay_seconds = 5
        timeout_seconds       = 5
        period_seconds        = 10
        failure_threshold     = 12
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }

  depends_on = [
    google_secret_manager_secret_version.bootstrap,
    google_secret_manager_secret_iam_member.api_accessor,
    google_bigquery_dataset_iam_member.api_data_editor,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "api_public" {
  count = var.api_allow_unauthenticated ? 1 : 0

  project  = var.project_id
  location = google_cloud_run_v2_service.api.location
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# --- frontend --------------------------------------------------------------
# Serves the Next.js static export and reverse-proxies /api/* to the api
# service, so the dashboard keeps using its existing relative fetch paths.

resource "google_cloud_run_v2_service" "frontend" {
  project  = var.project_id
  name     = local.service_names.frontend
  location = var.region
  labels   = local.labels

  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account = google_service_account.frontend.email
    timeout         = "60s"

    scaling {
      min_instance_count = var.frontend_min_instances
      max_instance_count = var.frontend_max_instances
    }

    containers {
      image = local.frontend_image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = var.frontend_resources.cpu
          memory = var.frontend_resources.memory
        }
        cpu_idle          = var.frontend_min_instances == 0
        startup_cpu_boost = true
      }

      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }

      # Consumed by the nginx entrypoint template at container start.
      env {
        name  = "API_BASE_URL"
        value = google_cloud_run_v2_service.api.uri
      }

      env {
        name  = "NEXT_PUBLIC_API_BASE_URL"
        value = google_cloud_run_v2_service.api.uri
      }

      startup_probe {
        tcp_socket {
          port = 8080
        }
        initial_delay_seconds = 3
        timeout_seconds       = 5
        period_seconds        = 10
        failure_threshold     = 6
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }
}

resource "google_cloud_run_v2_service_iam_member" "frontend_public" {
  count = var.frontend_allow_unauthenticated ? 1 : 0

  project  = var.project_id
  location = google_cloud_run_v2_service.frontend.location
  name     = google_cloud_run_v2_service.frontend.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# --- ingestion-consumer ----------------------------------------------------
# Ingress stays ALL because Pub/Sub push originates outside the VPC and is not
# classified as internal traffic. It is protected by IAM instead: only the
# dedicated push service account holds run.invoker, and there is no allUsers
# binding anywhere on this service.

resource "google_cloud_run_v2_service" "ingestion_consumer" {
  project  = var.project_id
  name     = local.service_names.ingestion_consumer
  location = var.region
  labels   = local.labels

  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account = google_service_account.ingestion_consumer.email

    # Comfortably above the subscription ack deadline so a slow insert is
    # retried by Pub/Sub rather than cut off mid-request by Cloud Run.
    timeout = "${var.pubsub_ack_deadline_seconds + 60}s"

    scaling {
      min_instance_count = var.ingestion_consumer_min_instances
      max_instance_count = var.ingestion_consumer_max_instances
    }

    containers {
      image = local.ingestion_consumer_image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = var.ingestion_consumer_resources.cpu
          memory = var.ingestion_consumer_resources.memory
        }
        cpu_idle          = var.ingestion_consumer_min_instances == 0
        startup_cpu_boost = true
      }

      dynamic "env" {
        for_each = local.common_env
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = var.secrets
        content {
          name = env.value
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.app[env.key].secret_id
              version = "latest"
            }
          }
        }
      }

      startup_probe {
        tcp_socket {
          port = 8080
        }
        initial_delay_seconds = 3
        timeout_seconds       = 5
        period_seconds        = 10
        failure_threshold     = 6
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }

  depends_on = [
    google_secret_manager_secret_version.bootstrap,
    google_secret_manager_secret_iam_member.ingestion_accessor,
    google_bigquery_dataset_iam_member.ingestion_data_editor,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "ingestion_consumer_push_invoker" {
  project  = var.project_id
  location = google_cloud_run_v2_service.ingestion_consumer.location
  name     = google_cloud_run_v2_service.ingestion_consumer.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.pubsub_push.email}"
}
