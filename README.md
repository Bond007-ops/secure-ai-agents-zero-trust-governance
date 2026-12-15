# Zero-trust governance for AI agents

Can this workload reach the tool? Can its message cross the boundary? A regional Google Cloud Agent Gateway answers both questions for a Gemini Enterprise agent workflow. An ADK workload discovers a Cloud Run MCP service through Agent Registry. IAP checks the workload identity. Model Armor applies content policy and Sensitive Data Protection replaces sensitive values with their type labels.

```mermaid
flowchart TD
  C[Authenticated client] -->|streamQuery| A[ADK on Agent Runtime]
  A -->|Discover the service| R[Agent Registry]
  A -->|Governed egress| G[Regional Agent Gateway]
  G --> I{IAP workload authorization}
  I -->|Denied| D[Access denial]
  I -->|Allowed| M{Model Armor}
  M -->|Block| B[Content intervention]
  M -->|Inspect and redact| P[Sensitive Data Protection]
  P --> T[Cloud Run MCP tool]
  T -->|Screen response| G
  G -->|Return the result| A
```

## Engineering decisions

| Concern | Design choice | Evidence to inspect |
|---|---|---|
| Identity drift | Compare the live principal with the selected organization, project and runtime before granting access. | [Principal validation](scripts/control.py) |
| Registry mismatch | Match tool names and required arguments to the actual server functions. | [Contract test](tests/test_registry.py) |
| Accidental policy removal | Preserve conditional grants and the policy etag when adding one destination role. | [Read, merge and verify](scripts/access.py) |
| Misleading success | Require a structured answer and a new Cloud Run POST. Separate authorization failures from explicit screening decisions. | [Normal path](scripts/ingress.py) and [safety path](scripts/safety.py) |
| Data handling | Keep headers and request bodies out of application logs. Run synthetic inputs only. | [Runtime tests](agents/hello_agent/tests/test_main.py) |

## What was verified

| Evidence | Result from the isolated project |
|---|---|
| Network and registry | The initial deployment created 19 resources. Both Private Service Connect attachments accepted automatic connections. All 50 platform endpoints registered. |
| Workload | The deployed agent retained its federated identity after the gateway update. The Cloud Run service routed 100% of traffic to its latest ready revision. Both live service interfaces matched their registrations. |
| IAP | All three expected grants existed on the regional registry. The MCP destination had the individual workload binding. The request policy referenced the gateway, and the IAP extension had left dry-run mode. |
| Container | The same Dockerfile built on Cloud Shell and in the managed build. An offline container test verified the non-root entry point, the actual gateway CA in the TLS context and hostname checking. The same checks passed with a disposable test CA using the public script. |
| Live request | A signed streaming request returned a structured capital of Paris. Cloud Logging recorded an HTTP 200 POST to the MCP service during that request window. |
| Inline inspection | The content policy pointed to the regional Model Armor extension. Both templates referenced the correct inspection and replacement rules. Four data types and the Vertex AI inspect-and-block floor were verified through the APIs. |
| Safety controls | The positive control produced a Model Armor match and an explicit HTTP 403 content intervention. The synthetic record returned the field label `[US_SOCIAL_SECURITY_NUMBER]` and omitted the original identifier. |
| Tests | 44 agent tests, 18 tool tests, 28 deployment and verification tests and three local HTTP requests passed. The local HTTP requests used simulated discovery and identity. |
| Assessment | All six checkpoints passed for 100/100 in the temporary environment. |

The live deployment used the training environment's modular Terraform, with a broad Kubernetes administration grant omitted. This repository provides a smaller Terraform implementation, with stricter handling of partial inspection failures. Its format and schema passed Terraform checks. From empty state, the base, access and content plans proposed 14, 14 and 28 additions respectively and no deletions. These are separate plans from empty state. Applying this exact public root in another project remains untested.

Review the [agent deployment guide](https://docs.cloud.google.com/gemini/platform/scale/runtime/agent-gateway-runtime-deploy) for managed gateway prerequisites. The workloads here run in an isolated training project. The repository contains no standing demo endpoint.

## Reproduce the deployment

### 1. Prepare an isolated project

Use a dedicated, billing-enabled Google Cloud development project in an organization with Agent Gateway availability. This workflow changes IAM, enables APIs, deploys billable infrastructure and uses a project-level Model Armor setting. Use an empty project with the required administrative permissions. Use synthetic data only. Managed inspection logs can contain request and response material. Restrict access and retention before using this pattern elsewhere.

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

### 3. Publish and register the workloads

Run `bash scripts/deploy-tool.sh` and then `bash scripts/deploy-agent.sh`. The first command deploys the example to Cloud Run and registers a JSON-RPC MCP interface with [three typed capabilities](config/tools.json). The second deploys a federated workload and attaches the regional gateway. The runtime registers an HTTP JSON endpoint with no separate agent card.

[The registry client](scripts/registry.py) preserves the package descriptor when present, waits for the operation and compares the live gateway settings and service schemas to the intended values. The two runtime compatibility flags apply to this isolated gateway example. Review the authentication model before using those settings elsewhere. The image build uses the committed agent directory from Git. Commit any local agent edits before deploying.

The sample Cloud Run origin permits unauthenticated requests as part of this exercise. The gateway controls requests from the attached workload. This arrangement does not establish that every client must use the gateway. A production deployment would also need independently verified origin access restrictions.

The agent selects tools using a deterministic ADK implementation. Its output includes a model label supplied by configuration. The label alone is insufficient evidence of a Gemini inference call.

Consult the Google Cloud guides for [MCP registration](https://docs.cloud.google.com/agent-registry/register-mcp-servers) and [agent registration](https://docs.cloud.google.com/agent-registry/register-agents).

#### Test both packages before deployment

```bash
# Start at the repository root with Python 3.12, uv and the environment loaded.
export GOOGLE_CLOUD_PROJECT="$PROJECT_ID" LOCATION="$REGION"
export AGENT_REGISTRY_ENDPOINT="https://agentregistry.googleapis.com/v1alpha/projects/$PROJECT_ID/locations/$REGION"
for package in agents/hello_agent mcp-servers/sample-tool; do
  (cd "$package" && uv sync --frozen --python 3.12 --no-install-project && .venv/bin/python -m pytest -q tests)
done
python3 -m unittest discover -s tests -v
agents/hello_agent/.venv/bin/python scripts/smoke_local.py
```

The loopback test exercises real HTTP requests between the two Python packages with simulated discovery and identity. The deployment tests below check the managed path. The container recipe copies application files with the runtime user's ownership. This prevents restrictive source permissions from breaking startup for a non-root process.

With Docker available, run `bash scripts/check-image.sh` after staging your changes. It builds the indexed agent in isolation and imports its entry point with networking disabled, then checks the trust bundle and hostname verification with a temporary test authority. The original root-owned image failed to read the application package at startup. This check reproduces that boundary without requiring cloud credentials.

#### Fixing an empty response stream

The first request reached the runtime but yielded no events. The runtime logs showed certificate verification failed while discovering the service. The gateway needs to inspect the outbound connection, and this image did not yet trust its issuer.

The [deployment script](scripts/deploy-agent.sh) now retrieves the selected gateway's public certificate authorities from its authenticated Cloud API. [The staging helper](scripts/gateway_trust.py) validates each certificate and writes separate files into a temporary build directory. The image installs them in the system trust bundle and points Python, Requests and gRPC to that bundle. Hostname checks stay enabled. The temporary build includes only the committed agent directory and those public roots. Repeat the build after a root change. Never commit a live certificate or a private key.

### 4. Turn on IAP authorization

Run `bash scripts/04-access.sh`. The script reads the runtime's effective principal and checks it against the project number, region and engine. It looks up the MCP server resource behind the service name, grants the workload `roles/iap.egressor` at that destination and preserves other bindings, conditions and the policy version. The two Cloud Run invoker grants and the service-account-scoped token creator grant are read back separately. Terraform removes dry-run mode only after the access checks succeed.

The registry-level grants for Google APIs and the destination-level grant for the tool are separate checks. Keep them distinct when [troubleshooting Agent Gateway](https://docs.cloud.google.com/gemini/platform/troubleshooting/troubleshoot-agent-gateway). A direct grant verifies this access path. Proving that other principals are denied would require separate evidence.

### 5. Verify a normal request

Run `bash scripts/05-ingress.sh`. The probe sends a signed streaming query to Agent Runtime. It requires a structured capital result and looks for an HTTP 200 POST on the correct Cloud Run service after the start of the request. This is a time-window correlation in an isolated project. Use distributed trace IDs to correlate requests under concurrent load.

### 6. Add inline content inspection

Run `bash scripts/06-content.sh`. The new policy uses the `CONTENT_AUTHZ` profile and references separate Model Armor templates for requests and responses. Both templates use the same Sensitive Data Protection inspector and replace detected values with their information-type labels. The four types are US Social Security numbers, payment card numbers, phone numbers and email addresses. The configuration also adds a project-level Vertex AI floor setting. Review its scope before applying it.

The public Terraform root consolidates these settings, omits a general cluster administrator grant and treats partial inspection failures strictly. It plans all three stages without depending on a downloaded state file.

The gateway reports the service account it uses for callouts. In this run its project number differed from the deployment project. The portable configuration uses the gateway's reported identity for the three callout roles. A check also reads the four inspection rules, their corresponding transformations and the effective platform floor from the Google APIs.

### 7. Verify the filters

Use `bash scripts/07-safety.sh` with the bundled synthetic controls. A harmless conflicting instruction should produce an explicit content intervention. A generic HTTP 403 is insufficient because IAP can also deny a request. The record test requires the information-type label, a successful tool result and absence of the synthetic plaintext value. The script prints only the verdicts. No real employee records are needed.

The first neutral test asking for a greeting produced no match. The positive control uses Google's [published short conflict example](https://docs.cloud.google.com/apigee/docs/api-platform/tutorials/using-model-armor-policies) with the deterministic geography tool. The exercise required no access to private data. Review [Model Armor operation logs](https://docs.cloud.google.com/model-armor/overview) for the filter verdict alongside the response.

For independent evidence, run `python3 scripts/verify_verdicts.py` with the same environment after the logs arrive. The [two Cloud Logging filters](scripts/verify_verdicts.py) require successful operations and a positive finding for the specific detector on the request template. They print timestamps only. A 30-minute window works for this isolated project. In a shared environment, add request correlation before attributing a log entry to one invocation.

### 8. Retire the demonstration

Review the results first. Run `bash scripts/08-retire.sh` for a read-only inventory. In the dedicated demonstration project, `bash scripts/08-retire.sh --execute` removes the matching reasoning engine, its two gateway policies and the gateway. The script stops on unexpected resources or a paginated inventory. Use `--verify-empty` to repeat the absence check independently.

This scoped cleanup releases the regional gateway. The Cloud Run service, registry entries, images, networking, IAM and project-level content settings can persist. Retire the entire disposable project through your normal cloud lifecycle process to stop residual billing and remove those resources.
