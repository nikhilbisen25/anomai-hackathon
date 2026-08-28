output "api_url" {
  description = "Public URL of the api service."
  value       = module.anomai.api_url
}

output "frontend_url" {
  description = "Public URL of the dashboard."
  value       = module.anomai.frontend_url
}

output "ingestion_consumer_url" {
  description = "URL of the ingestion consumer (authenticated invocations only)."
  value       = module.anomai.ingestion_consumer_url
}

output "cloud_run_services" {
  value = module.anomai.cloud_run_services
}

output "cloud_run_min_instances" {
  value = module.anomai.cloud_run_min_instances
}

output "images_in_use" {
  value = module.anomai.images_in_use
}

output "using_bootstrap_images" {
  description = "True while any service is still on the placeholder image."
  value       = module.anomai.using_bootstrap_images
}

output "artifact_registry_repository" {
  value = module.anomai.artifact_registry_repository
}

output "image_prefix" {
  value = module.anomai.image_prefix
}

output "bigquery_dataset_id" {
  value = module.anomai.bigquery_dataset_id
}

output "bigquery_tables" {
  value = module.anomai.bigquery_tables
}

output "pubsub_topic" {
  value = module.anomai.pubsub_topic
}

output "pubsub_subscription" {
  value = module.anomai.pubsub_subscription
}

output "pubsub_dead_letter_topic" {
  value = module.anomai.pubsub_dead_letter_topic
}

output "pubsub_push_endpoint" {
  value = module.anomai.pubsub_push_endpoint
}

output "service_accounts" {
  value = module.anomai.service_accounts
}

output "deployer_service_account" {
  value = module.anomai.deployer_service_account
}

output "secret_ids" {
  value = module.anomai.secret_ids
}

output "secret_injection_commands" {
  value = module.anomai.secret_injection_commands
}

output "cloudbuild_trigger_name" {
  value = module.anomai.cloudbuild_trigger_name
}

output "cloudbuild_substitutions" {
  description = "Substitutions cloudbuild.yaml expects. Use these when creating the trigger by hand."
  value       = module.anomai.cloudbuild_substitutions
}

output "project_number" {
  description = "Project number, for granting roles to Google-managed service agents by hand."
  value       = module.anomai.project_number
}

output "vertex_diagnostics" {
  description = "Vertex AI enrichment settings actually applied to this environment."
  value = {
    enabled  = var.vertex_diagnostics_enabled
    location = var.vertex_location
    model    = var.vertex_model
  }
}
