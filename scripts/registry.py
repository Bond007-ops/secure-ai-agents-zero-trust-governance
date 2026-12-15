"""Register an MCP tool contract, bind a gateway and register the runtime."""
import argparse
import json
import os
from pathlib import Path

from control import Cloud, cli

TOOL = "agents-everywhere-sample-tool"
AGENT = "hello-world-agent"
TOOLS = Path(__file__).resolve().parents[1] / "config/tools.json"


def registration(name, url):
    if name == TOOL:
        binding = "JSONRPC"
        description = "Sample MCP Tool Service managed by REST framework."
        spec = {"mcpServerSpec": {"type": "TOOL_SPEC", "content": json.loads(TOOLS.read_text())}}
    elif name == AGENT:
        binding = "HTTP_JSON"
        description = "hello-world-agent ADK Agent managed by REST framework."
        spec = {"agentSpec": {"type": "NO_SPEC"}}
    else:
        raise ValueError("Unsupported service")
    return {"displayName": name, "description": description,
            "interfaces": [{"url": url, "protocolBinding": binding}], **spec}


def register(c, name, url):
    collection = c.registry + c.parent + "/services"
    endpoint = collection + "/" + name
    wanted = registration(name, url)
    record = c.request(endpoint, missing_ok=True)
    if record is None:
        c.wait(c.registry, c.request(collection + "?serviceId=" + name, wanted, "POST"))
        record = c.request(endpoint)
    for field, value in wanted.items():
        if field == "interfaces":
            actual = record["interfaces"][0]
            if actual["url"].rstrip("/") != url.rstrip("/") or actual["protocolBinding"] != value[0]["protocolBinding"]:
                raise ValueError("Interface differs from the requested service")
        elif record.get(field) != value:
            raise ValueError(f"Review the existing service's {field}")
    kind = "mcpServers" if name == TOOL else "agents"
    if f"/locations/{c.region}/{kind}/" not in record["registryResource"]:
        raise ValueError("Regional discovery resource missing")
    print(f"Verified {name}: {kind} interface, metadata and specification", flush=True)


def gateway_patch(spec, gateway):
    # Compatibility settings used only for the isolated managed gateway example.
    required = {"GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN": "false",
                "GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES": "false"}
    env = [e for e in spec.get("deploymentSpec", {}).get("env", []) if e["name"] not in required]
    env.extend({"name": k, "value": v} for k, v in required.items())
    deploy = {"env": env, "agentGatewayConfig": {"agentToAnywhereConfig": {"agentGateway": gateway}}}
    result = {"deploymentSpec": deploy}
    mask = ["spec.deploymentSpec.agentGatewayConfig", "spec.deploymentSpec.env"]
    if spec.get("packageSpec"):
        result["packageSpec"] = spec["packageSpec"]
        mask.append("spec.packageSpec")
    return {"spec": result}, ",".join(mask)


def attach(c):
    engine = c.engine()
    c.principal(engine)
    url = c.runtime + engine["name"]
    target = c.parent + "/agentGateways/gateway-egress"
    body, mask = gateway_patch(engine["spec"], target)
    def ready(data):
        deployment = data["spec"]["deploymentSpec"]
        path = deployment.get("agentGatewayConfig", {}).get("agentToAnywhereConfig", {}).get("agentGateway")
        if path not in [target, target.replace(c.project, os.environ["PROJECT_NUMBER"])]:
            return False
        return all(e in deployment.get("env", []) for e in body["spec"]["deploymentSpec"]["env"])
    if not ready(engine):
        op = c.request(url + "?updateMask=" + mask, body, "PATCH")
        print("Updating runtime gateway. Waiting for deployment.", flush=True)
        c.wait(c.runtime, op)
    current = c.request(url)
    if not ready(current):
        raise ValueError("Runtime has not adopted the requested gateway configuration")
    c.principal(current)
    print("Verified runtime identity and gateway attachment", flush=True)
    return url


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=("tool", "agent"))
    args = parser.parse_args()
    c = Cloud()
    if args.target == "tool":
        url = cli("run", "services", "describe", TOOL, "--region=" + c.region,
                  "--project=" + c.project, "--format=value(status.url)")
        if not url.startswith("https://") or not url.endswith(".run.app"):
            raise ValueError("Expected a Cloud Run URL")
        register(c, TOOL, url)
    else:
        url = attach(c)
        group = f"principalSet://agents.global.org-{os.environ['ORGANIZATION_ID']}.system.id.goog"
        group += "/attribute.platformContainer/aiplatform/projects/" + os.environ["PROJECT_NUMBER"]
        cli("projects", "add-iam-policy-binding", c.project, "--role=roles/browser",
            "--member=" + group, "--condition=None", "--format=none", "--quiet")
        register(c, AGENT, url)


if __name__ == "__main__":
    main()
