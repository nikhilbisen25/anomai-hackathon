# ---------------------------------------------------------------------------
# Secret Manager
# ---------------------------------------------------------------------------
# Terraform owns the secret CONTAINER and its IAM. It does not own the value.
#
# A first version is created with a placeholder because Cloud Run refuses to
# deploy a revision whose secret env var resolves to no version — without it,
# the very first `terraform apply` after a `destroy` would fail. The
# ignore_changes below means the real value, injected out of band, survives
# every subsequent apply and is never read back into state or into the repo.
#
#   echo -n "$REAL_VALUE" | gcloud secrets versions add anomai-gemini-api-key-staging \
#     --project "$PROJECT_ID" --data-file=-

resource "google_secret_manager_secret" "app" {
  for_each = var.secrets

  project   = var.project_id
  secret_id = "anomai-${each.key}-${local.suffix}"
  labels    = local.labels

  replication {
    auto {}
  }

  depends_on = [time_sleep.api_enablement]
}

resource "google_secret_manager_secret_version" "bootstrap" {
  for_each = var.secrets

  secret      = google_secret_manager_secret.app[each.key].id
  secret_data = var.secret_placeholder

  lifecycle {
    # The real value is injected outside Terraform. Never overwrite it.
    ignore_changes = [secret_data]
  }
}

# Accessor granted per secret, per identity. The frontend gets nothing.

resource "google_secret_manager_secret_iam_member" "api_accessor" {
  for_each = var.secrets

  project   = var.project_id
  secret_id = google_secret_manager_secret.app[each.key].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.api.email}"
}

resource "google_secret_manager_secret_iam_member" "ingestion_accessor" {
  for_each = var.secrets

  project   = var.project_id
  secret_id = google_secret_manager_secret.app[each.key].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.ingestion_consumer.email}"
}
