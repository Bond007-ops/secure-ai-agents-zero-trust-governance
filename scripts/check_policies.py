"""Check live policy targets and templates before generating evidence."""
import argparse
import json
import time
from control import Cloud
from data_policy import check_data


def policy(c, suffix, extension, expected):
    path = c.parent + "/authzPolicies/gateway-egress-" + suffix + "-policy"
    # The list API can show a newly reserved name before a target exists.
    for attempt in range(13):
        item = c.request(c.security + path)
        if item.get("action") or item.get("policyProfile") or item.get("target", {}).get("resources"):
            break
        if attempt == 12:
            raise TimeoutError("Gateway policy has no target yet. Check the cloud operation.")
        time.sleep(10)
    targets = item.get("target", {}).get("resources", [])
    refs = item.get("customProvider", {}).get("authzExtension", {}).get("resources", [])
    if (item.get("policyProfile") != expected or item.get("action") != "CUSTOM"
            or not any(t.endswith("/agentGateways/gateway-egress") for t in targets)
            or not any(t.endswith("/authzExtensions/" + extension) for t in refs)):
        raise RuntimeError("Policy, gateway and extension do not match")
    return c.request(c.network + c.parent + "/authzExtensions/" + extension)


def check(c, stage):
    identity = policy(c, "iap", "gateway-egress-iap-ext", "REQUEST_AUTHZ")
    if (identity.get("service") != "iap.googleapis.com" or identity.get("failOpen")
            or identity.get("metadata", {}).get("iapPolicyVersion") != "V1"
            or identity.get("metadata", {}).get("iamEnforcementMode") not in (None, "", "ENFORCE")):
        raise RuntimeError("IAP enforcement could not be verified")
    print("Verified the IAP extension and enforced request policy.")
    if stage == "content":
        safety = policy(c, "ma", "gateway-egress-ma-authz", "CONTENT_AUTHZ")
        if safety.get("failOpen") or safety["service"] != f"modelarmor.{c.region}.rep.googleapis.com":
            raise RuntimeError("Unexpected Model Armor host")
        settings = json.loads(safety["metadata"]["model_armor_settings"])[0]
        for direction in ("request", "response"):
            suffix = "/templates/agw-" + direction + "-template"
            if not settings[direction + "_template_id"].endswith(suffix):
                raise RuntimeError("Gateway references the wrong template")
            template = c.request(c.armor + c.parent + suffix)
            filters = template["filterConfig"]
            if filters["piAndJailbreakFilterSettings"]["filterEnforcement"] != "ENABLED":
                raise RuntimeError("Instruction screening isn't enabled")
            config = filters["sdpSettings"]["advancedConfig"]
            if not (config["inspectTemplate"].endswith("/inspectTemplates/agw-ssn-inspect-template")
                    and config["deidentifyTemplate"].endswith("/deidentifyTemplates/agw-ssn-redaction-template")):
                raise RuntimeError("Wrong Sensitive Data Protection templates")
            print("Verified", direction, "filter and inspection/redaction references.")
        check_data(c)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["access", "content"])
    check(Cloud(), parser.parse_args().stage)
