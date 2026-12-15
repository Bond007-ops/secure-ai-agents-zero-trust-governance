"""Bind an exact runtime principal to the registered MCP destination."""
import copy
import json
import os
import re
from control import Cloud, cli
from registry import TOOL


def contains(policy, role, member):
    return any(b["role"] == role and not b.get("condition") and member in b.get("members", [])
               for b in policy.get("bindings", []))


def grant(policy, role, member):
    result = copy.deepcopy(policy)
    if contains(result, role, member):
        return result
    bindings = result.setdefault("bindings", [])
    target = next((b for b in bindings if b["role"] == role and not b.get("condition")), None)
    if not target:
        target = {"role": role, "members": []}
        bindings.append(target)
    target["members"].append(member)
    return result


def service_binding(prefix, name, scope, role, member):
    def read():
        return json.loads(cli(*prefix, "get-iam-policy", name, *scope, "--format=json"))

    if not contains(read(), role, member):
        cli(*prefix, "add-iam-policy-binding", name, *scope, "--role=" + role, "--member=" + member,
            "--format=none", "--quiet")
    if not contains(read(), role, member):
        raise RuntimeError("Required role wasn't found on readback: " + role)


def iap_destination(c):
    record = c.request(c.registry + c.parent + "/services/" + TOOL)
    key = record["registryResource"]
    number = os.environ["PROJECT_NUMBER"]
    parent = f"projects/{number}/locations/{c.region}"
    identity = key.split("/")[-1]
    if (key not in [p + "/mcpServers/" + identity for p in (parent, c.parent)]
            or not re.fullmatch(r"[A-Za-z0-9_-]+", identity)):
        raise ValueError("Unexpected MCP registry destination")
    return c.iap + parent + "/iap_web/agentRegistry/mcpServers/" + identity


def main():
    c = Cloud()
    principal = c.principal(c.engine())
    account = os.environ["PROJECT_NUMBER"] + "-compute@developer.gserviceaccount.com"
    scope = ["--project=" + c.project]
    for member in ["serviceAccount:" + account, principal]:
        service_binding(["run", "services"], TOOL, scope + ["--region=" + c.region],
                        "roles/run.invoker", member)
    print("Verified service-level Invoker for both identities", flush=True)
    service_binding(["iam", "service-accounts"], account, scope,
                    "roles/iam.serviceAccountTokenCreator", principal)
    print("Verified role on the specified service account", flush=True)
    destination = iap_destination(c)
    role = "roles/iap.egressor"

    def read():
        return c.request(destination + ":getIamPolicy", {"options": {"requestedPolicyVersion": 3}}, "POST")

    before = read()
    after = grant(before, role, principal)
    if before != after:
        c.request(destination + ":setIamPolicy", {"policy": after}, "POST")
    if not contains(read(), role, principal):
        raise RuntimeError("IAP grant hasn't propagated")
    print("Verified the runtime principal on the registered MCP server", flush=True)


if __name__ == "__main__":
    main()
