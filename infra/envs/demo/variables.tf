variable "project_id" {
  description = "GCP project ID for the demo environment. Set via terraform.tfvars or TF_VAR_project_id; never hardcoded."
  type        = string
}

variable "region" {
  description = "Single region for all resources."
  type        = string
  default     = "asia-south1"
}

variable "api_image" {
  description = "Image to promote for the api service. Leave empty to bootstrap with the public placeholder, then promote with `terraform apply -var api_image=...`."
  type        = string
  default     = ""
}

variable "frontend_image" {
  description = "Image to promote for the frontend service."
  type        = string
  default     = ""
}

variable "ingestion_consumer_image" {
  description = "Image to promote for the ingestion-consumer service."
  type        = string
  default     = ""
}

variable "vertex_diagnostics_enabled" {
  description = "Turn on Gemini root-cause narratives. Leave false until you have confirmed the model ID is served in var.vertex_location."
  type        = bool
  default     = false
}

variable "vertex_location" {
  description = "Vertex AI region. Separate from var.region on purpose; Gemini availability does not match the Cloud Run footprint."
  type        = string
  default     = "us-central1"
}

variable "vertex_model" {
  description = "Gemini model ID. Verify against current Vertex AI docs before enabling."
  type        = string
  default     = "gemini-3.6-flash"
}
