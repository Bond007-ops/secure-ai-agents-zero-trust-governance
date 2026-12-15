"""Retire only the named runtime, the two gateway policies and the demo gateway."""
import argparse
import time

from control import Cloud, cli


def targets(c):
    found = {}
    for base, collection, allowed in [
        (c.runtime, "reasoningEngines", {"hello-world-agent"}),
        (c.security, "authzPolicies", {"gateway-egress-iap-policy", "gateway-egress-ma-policy"}),
        (c.network, "agentGateways", {"gateway-egress"}),
    ]:
        data = c.request(base + c.parent + "/" + collection)
        if data.get("nextPageToken"):
            raise RuntimeError("Ambiguous inventory. Review the dedicated project.")
        names = []
        for resource in data.get(collection, []):
            name = resource["name"]
            label = (resource["displayName"].replace("_", "-") if collection == "reasoningEngines"
                     else name.rsplit("/", 1)[-1])
            if label not in allowed:
                raise RuntimeError("Unexpected resource in the selected project. Stop for review.")
            if collection == "reasoningEngines":
                c.principal(c.request(c.runtime + name))
            names.append(name)
        if len(names) != len(set(names)) or len(names) > len(allowed):
            raise RuntimeError("Unexpected duplicate resources")
        found[collection] = names
    return found


def summary(inventory):
    return {k: len(v) for k, v in inventory.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="Retire the deployment after review")
    parser.add_argument("--verify-empty", action="store_true")
    args = parser.parse_args()
    c = Cloud()
    inventory = targets(c)
    print("Inventory", summary(inventory), flush=True)
    if args.execute:
        scope = ["--location=" + c.region, "--project=" + c.project, "--quiet"]
        for name in inventory["reasoningEngines"]:
            op = c.request(c.runtime + name + "?force=true", method="DELETE")
            c.wait(c.runtime, op)
        for name in inventory["authzPolicies"]:
            cli("network-security", "authz-policies", "delete", name.split("/")[-1], *scope)
        for name in inventory["agentGateways"]:
            cli("network-services", "agent-gateways", "delete", name.split("/")[-1], *scope)
    if args.execute or args.verify_empty:
        for _ in range(40):
            if not any(targets(c).values()):
                print("Verified zero demo runtimes, authorization policies and gateways.")
                return
            time.sleep(15)
        raise RuntimeError("Retirement pending. Check current operation status.")


if __name__ == "__main__":
    main()
