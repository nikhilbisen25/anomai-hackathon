# ---------------------------------------------------------------------------
# Pub/Sub: telemetry ingestion
# ---------------------------------------------------------------------------

resource "google_pubsub_topic" "telemetry" {
  project = var.project_id
  name    = "anomai-telemetry-${local.suffix}"
  labels  = local.labels

  message_retention_duration = var.pubsub_message_retention_duration

  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }

  depends_on = [time_sleep.api_enablement]
}

# Messages that exhaust their delivery attempts land here instead of being
# dropped, so a bad payload never silently disappears from the audit trail.
resource "google_pubsub_topic" "telemetry_dlq" {
  project = var.project_id
  name    = "anomai-telemetry-dlq-${local.suffix}"
  labels  = local.labels

  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }

  depends_on = [time_sleep.api_enablement]
}

# Push, not pull: the consumer is a scale-to-zero Cloud Run service, so nothing
# would be running to pull. Delivery is authenticated with an OIDC token minted
# for the dedicated push service account.
resource "google_pubsub_subscription" "telemetry_push" {
  project = var.project_id
  name    = "anomai-telemetry-sub-${local.suffix}"
  topic   = google_pubsub_topic.telemetry.id
  labels  = local.labels

  ack_deadline_seconds       = var.pubsub_ack_deadline_seconds
  message_retention_duration = var.pubsub_message_retention_duration
  retain_acked_messages      = false
  enable_message_ordering    = false

  push_config {
    push_endpoint = "${google_cloud_run_v2_service.ingestion_consumer.uri}/pubsub/push"

    oidc_token {
      service_account_email = google_service_account.pubsub_push.email
      audience              = google_cloud_run_v2_service.ingestion_consumer.uri
    }

    attributes = {
      "x-goog-version" = "v1"
    }
  }

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.telemetry_dlq.id
    max_delivery_attempts = var.pubsub_max_delivery_attempts
  }

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }

  expiration_policy {
    ttl = "" # never expire; an idle demo environment must not lose its subscription
  }

  # The token-creator grant must exist before Pub/Sub tries to mint an OIDC
  # token for the push identity.
  depends_on = [
    google_service_account_iam_member.pubsub_agent_token_creator,
    google_cloud_run_v2_service_iam_member.ingestion_consumer_push_invoker,
  ]
}

# A pull subscription on the dead-letter topic; without a subscription, messages
# published to the DLQ are discarded immediately and the DLQ is useless.
resource "google_pubsub_subscription" "telemetry_dlq_pull" {
  project = var.project_id
  name    = "anomai-telemetry-dlq-sub-${local.suffix}"
  topic   = google_pubsub_topic.telemetry_dlq.id
  labels  = local.labels

  ack_deadline_seconds       = 60
  message_retention_duration = var.pubsub_message_retention_duration

  expiration_policy {
    ttl = ""
  }
}
