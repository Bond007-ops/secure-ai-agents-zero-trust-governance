# Zero-trust governance for AI agents

This project routes an ADK workload through a Google Cloud Agent Gateway to a small MCP service. It combines identity-based egress control with content inspection and data de-identification.

## Prepare an isolated project

Use a dedicated, billing-enabled Google Cloud development project in an organization with Agent Gateway availability. This workflow changes IAM, enables APIs, deploys billable infrastructure and uses a project-level Model Armor setting. Use an empty project with the required administrative permissions. The sample handles synthetic data only.

Use Google Cloud Shell with Python 3.12, Google Cloud CLI with beta commands, Terraform and jq. Use [HashiCorp’s installation instructions](https://developer.hashicorp.com/terraform/install) if Terraform is missing. Authenticate both the CLI and Terraform with the same development identity.

```bash
cp .env.example .env
# Set PROJECT_ID and REGION in .env
source .env
gcloud config set project "$PROJECT_ID"
bash scripts/01-prepare.sh
```

The environment file is local. Project number and organization are discovered at execution time. The deployment uses Google Agents CLI 0.6.1 for compatibility with the example runtime.

### 2. Build the network

Run `bash scripts/02-network.sh`. Terraform creates a custom VPC, one regional subnet and two Private Service Connect attachments. The managed egress gateway uses the services attachment. The script checks both connection preferences and registers the platform hostnames the workload relies on. The identity extension starts in dry-run mode. The phase script rejects destructive plans, skipped stages and downgrades.
