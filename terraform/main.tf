terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.12.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 8.12.0"
    }
    time = {
      source  = "hashicorp/time"
      version = "~> 0.14.0"
    }
  }
}

variable "project_id" { type = string }
variable "project_number" { type = string }
variable "region" { type = string }
variable "organization_id" { type = string }
variable "stage" {
  type = string
  validation {
    condition     = contains(["base", "access", "content"], var.stage)
    error_message = "Choose base, access or content."
  }
}

provider "google" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}
provider "google-beta" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

locals {
  number      = var.project_number
  location    = "projects/${var.project_id}/locations/${var.region}"
  gateway     = "gateway-egress"
  agent_group = "principalSet://agents.global.org-${var.organization_id}.system.id.goog/attribute.platformContainer/aiplatform/projects/${local.number}"
  runtime_sa  = "serviceAccount:service-${local.number}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"
  platform_sa = "serviceAccount:service-${local.number}@gcp-sa-aiplatform.iam.gserviceaccount.com"
  grants = {
    registry = { subject = local.agent_group, role = "agentregistry.viewer" }
    discover = { subject = local.agent_group, role = "browser" }
    platform = { subject = local.platform_sa, role = "compute.networkAdmin" }
    network  = { subject = local.runtime_sa, role = "compute.networkAdmin" }
    runtime  = { subject = local.runtime_sa, role = "iam.serviceAccountTokenCreator" }
  }
}

resource "google_project_iam_member" "runtime" {
  for_each = local.grants
  project  = var.project_id
  member   = each.value.subject
  role     = "roles/${each.value.role}"
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "agent-repo"
  location      = var.region
  format        = "DOCKER"
}
