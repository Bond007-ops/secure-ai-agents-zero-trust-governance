resource "google_compute_network" "governed" {
  name                    = "governed-agent-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "agent" {
  name          = "agent-private-subnet"
  network       = google_compute_network.governed.id
  region        = var.region
  ip_cidr_range = "10.128.0.0/20"
}

# Separate the workload-facing attachment from the gateway's service attachment.
resource "google_compute_network_attachment" "psc" {
  for_each              = toset(["na", "services-na"])
  name                  = "${local.gateway}-${each.key}"
  region                = var.region
  connection_preference = "ACCEPT_AUTOMATIC"
  subnetworks           = [google_compute_subnetwork.agent.id]
}

resource "google_network_services_agent_gateway" "egress" {
  provider   = google-beta
  name       = local.gateway
  location   = var.region
  registries = ["//agentregistry.googleapis.com/${local.location}"]
  google_managed {
    governed_access_path = "AGENT_TO_ANYWHERE"
  }
  network_config {
    egress {
      network_attachment = google_compute_network_attachment.psc["services-na"].id
    }
  }
  depends_on = [google_project_iam_member.runtime]
}

resource "time_sleep" "gateway_propagation" {
  create_duration = "30s"
  triggers = {
    gateway = google_network_services_agent_gateway.egress.id
  }
}

resource "google_network_services_authz_extension" "identity" {
  location        = var.region
  name            = "${local.gateway}-iap-ext"
  service         = "iap.googleapis.com"
  timeout         = "3s"
  fail_open       = false
  forward_headers = ["Authorization", "X-Goog-User-Project"]
  metadata        = merge({ iapPolicyVersion = "V1" }, var.stage == "base" ? { iamEnforcementMode = "DRY_RUN" } : {})
}

resource "google_network_security_authz_policy" "identity" {
  provider       = google-beta
  location       = var.region
  name           = "${local.gateway}-iap-policy"
  action         = "CUSTOM"
  policy_profile = "REQUEST_AUTHZ"
  target {
    resources = [google_network_services_agent_gateway.egress.id]
  }
  custom_provider {
    authz_extension {
      resources = [google_network_services_authz_extension.identity.id]
    }
  }
  depends_on = [time_sleep.gateway_propagation]
}

output "psc_mode" { value = google_compute_network_attachment.psc["na"].connection_preference }
output "gateway_name" { value = google_network_services_agent_gateway.egress.name }
output "phase" { value = var.stage }
