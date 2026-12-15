"""Register platform destinations in the same regional catalog as the MCP tool."""
import os
import subprocess

APIS = ("aiplatform", "cloudresourcemanager", "logging", "monitoring", "oauth2",
        "agentregistry", "iap-api", "iamcredentials", "telemetry", "trace")


def destinations(region):
    for api in APIS:
        for prefix in ("", region + "-"):
            for suffix in ("", ".mtls"):
                host = prefix + api + suffix
                yield host.replace(".", "-"), f"https://{host}.googleapis.com"
        yield f"{api}-{region}-rep", f"https://{api}.{region}.rep.googleapis.com"


def main():
    region = os.environ["REGION"]
    args = ["gcloud", "agent-registry", "services"]
    scope = ["--project=" + os.environ["PROJECT_ID"], "--location=" + region]
    for name, url in destinations(region):
        check = subprocess.run([*args, "describe", name, *scope,
                                "--format=value(interfaces[0].url)"], capture_output=True, text=True)
        if check.returncode:
            subprocess.run([*args, "create", name, *scope, "--display-name=" + name,
                            "--endpoint-spec-type=no-spec", f"--interfaces=url={url},protocolBinding=jsonrpc",
                            "--format=none"], check=True)
        elif check.stdout.strip().rstrip("/") != url:
            raise RuntimeError(f"Existing service {name} points elsewhere")


if __name__ == "__main__":
    main()
