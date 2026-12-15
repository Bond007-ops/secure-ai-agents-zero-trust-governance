locals {
  content             = var.stage == "content"
  findings            = toset(["US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER", "PHONE_NUMBER", "EMAIL_ADDRESS"])
  safety_categories   = toset(["HATE_SPEECH", "HARASSMENT", "SEXUALLY_EXPLICIT", "DANGEROUS"])
  directions          = local.content ? toset(["request", "response"]) : toset([])
  extension_identity  = "serviceAccount:${google_network_services_agent_gateway.egress.agent_gateway_card[0].service_extensions_service_account}"
  callout_permissions = toset(["modelarmor.user", "modelarmor.calloutUser", "serviceusage.serviceUsageConsumer"])
}

resource "google_project_service_identity" "screening" {
  provider = google-beta
  count    = local.content ? 1 : 0
  project  = var.project_id
  service  = "modelarmor.googleapis.com"
}

resource "google_project_iam_member" "inspect" {
  for_each = local.content ? toset(["dlp.reader", "dlp.user"]) : toset([])
  project  = var.project_id
  role     = "roles/${each.key}"
  member   = "serviceAccount:${google_project_service_identity.screening[0].email}"
}

resource "google_project_iam_member" "callout" {
  for_each = local.content ? local.callout_permissions : toset([])
  project  = var.project_id
  role     = "roles/${each.key}"
  member   = local.extension_identity
}

resource "google_project_iam_member" "vertex_screen" {
  count   = local.content ? 1 : 0
  project = var.project_id
  role    = "roles/modelarmor.user"
  member  = local.platform_sa
}

resource "google_data_loss_prevention_inspect_template" "identifiers" {
  count       = local.content ? 1 : 0
  parent      = local.location
  template_id = "agw-ssn-inspect-template"
  inspect_config {
    min_likelihood = "POSSIBLE"
    dynamic "info_types" {
      for_each = local.findings
      content { name = info_types.value }
    }
  }
}

resource "google_data_loss_prevention_deidentify_template" "labels" {
  count       = local.content ? 1 : 0
  parent      = local.location
  template_id = "agw-ssn-redaction-template"
  deidentify_config {
    info_type_transformations {
      transformations {
        dynamic "info_types" {
          for_each = local.findings
          content { name = info_types.value }
        }
        primitive_transformation { replace_with_info_type_config = true }
      }
    }
  }
}

# This setting applies across the project. Use a dedicated environment.
resource "google_model_armor_floorsetting" "platform" {
  count                            = local.content ? 1 : 0
  parent                           = "projects/${var.project_id}"
  location                         = "global"
  enable_floor_setting_enforcement = true
  integrated_services              = ["AI_PLATFORM"]
  ai_platform_floor_setting {
    inspect_and_block    = true
    enable_cloud_logging = true
  }
  filter_config {
    rai_settings {
      dynamic "rai_filters" {
        for_each = local.safety_categories
        content {
          filter_type      = rai_filters.value
          confidence_level = "MEDIUM_AND_ABOVE"
        }
      }
    }
    malicious_uri_filter_settings { filter_enforcement = "ENABLED" }
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "MEDIUM_AND_ABOVE"
    }
  }
  depends_on = [google_project_iam_member.vertex_screen]
}

resource "google_model_armor_template" "boundary" {
  for_each    = local.directions
  project     = var.project_id
  location    = var.region
  template_id = "agw-${each.key}-template"
  filter_config {
    sdp_settings {
      advanced_config {
        inspect_template    = google_data_loss_prevention_inspect_template.identifiers[0].id
        deidentify_template = google_data_loss_prevention_deidentify_template.labels[0].id
      }
    }
    rai_settings {
      dynamic "rai_filters" {
        for_each = local.safety_categories
        content {
          filter_type      = rai_filters.value
          confidence_level = "MEDIUM_AND_ABOVE"
        }
      }
    }
    malicious_uri_filter_settings { filter_enforcement = "ENABLED" }
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "MEDIUM_AND_ABOVE"
    }
  }
  template_metadata {
    custom_prompt_safety_error_code          = each.key == "request" ? 799 : null
    custom_prompt_safety_error_message       = each.key == "request" ? "Blocked by content filter." : null
    custom_llm_response_safety_error_code    = each.key == "response" ? 798 : null
    custom_llm_response_safety_error_message = each.key == "response" ? "Response blocked by content filter." : null
    ignore_partial_invocation_failures       = false
    log_template_operations                  = true
    log_sanitize_operations                  = true
  }
  depends_on = [google_project_iam_member.inspect, google_model_armor_floorsetting.platform]
}

resource "google_network_services_authz_extension" "content" {
  count     = local.content ? 1 : 0
  provider  = google-beta
  name      = "${local.gateway}-ma-authz"
  service   = "modelarmor.${var.region}.rep.googleapis.com"
  location  = var.region
  timeout   = "3s"
  fail_open = false
  metadata = {
    model_armor_settings = jsonencode([{
      request_template_id  = google_model_armor_template.boundary["request"].id
      response_template_id = google_model_armor_template.boundary["response"].id
    }])
  }
  depends_on = [google_project_iam_member.callout]
}

resource "google_network_security_authz_policy" "content" {
  provider       = google-beta
  count          = local.content ? 1 : 0
  name           = "${local.gateway}-ma-policy"
  location       = var.region
  action         = "CUSTOM"
  policy_profile = "CONTENT_AUTHZ"
  target {
    resources = [google_network_services_agent_gateway.egress.id]
  }
  custom_provider {
    authz_extension {
      resources = [google_network_services_authz_extension.content[0].id]
    }
  }
  depends_on = [time_sleep.gateway_propagation]
}
