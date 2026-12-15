"""Minimal, bounded Google Cloud JSON client for this deployment."""
import json
import os
import re
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def cli(*args):
    return subprocess.check_output(["gcloud", *args], text=True).strip()


def scope():
    project, region = os.environ["PROJECT_ID"], os.environ["REGION"]
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project) or not re.fullmatch(r"[a-z]+-[a-z]+[0-9]+", region):
        raise ValueError("Invalid project or location")
    if cli("config", "get-value", "project") != project:
        raise ValueError("Unexpected CLI project")
    return project, region


class Cloud:
    def __init__(self):
        self.project, self.region = scope()
        self.parent = f"projects/{self.project}/locations/{self.region}"
        self.registry = "https://agentregistry.googleapis.com/v1alpha/"
        self.runtime = f"https://{self.region}-aiplatform.googleapis.com/v1beta1/"
        self.iap = "https://iap.googleapis.com/v1/"
        self.armor = f"https://modelarmor.{self.region}.rep.googleapis.com/v1alpha/"
        self.network = "https://networkservices.googleapis.com/v1beta1/"
        self.security = "https://networksecurity.googleapis.com/v1beta1/"
        self.floor = "https://modelarmor.googleapis.com/v1/"
        self.dlp = "https://dlp.googleapis.com/v2/"
        self.allowed = (self.runtime, self.registry, self.iap, self.armor, self.network, self.security,
                        self.floor, self.dlp)
        self.token = cli("auth", "print-access-token")

    def request(self, url, body=None, method="GET", missing_ok=False, stream=False):
        if not url.startswith(self.allowed):
            raise ValueError("Unexpected API host")
        req = Request(url, method=method, headers={
            "Authorization": "Bearer " + self.token, "Content-Type": "application/json",
            "X-Goog-User-Project": self.project,
        }, data=json.dumps(body).encode() if body is not None else None)
        try:
            with urlopen(req, timeout=140) as r:
                return r.read().decode() if stream else json.load(r)
        except HTTPError as e:
            if e.code == 404 and missing_ok:
                return None
            raise RuntimeError(f"{method} returned HTTP {e.code} for {url.split('?')[0].split('/')[-1]}. "
                               "Review the named resource and IAM grants in Cloud Console.") from e

    def wait(self, base, operation, seconds=1200):
        limit = time.monotonic() + seconds
        while not operation.get("done"):
            if time.monotonic() > limit:
                raise TimeoutError("Operation pending. Check its status before rerunning.")
            time.sleep(8)
            operation = self.request(base + operation["name"])
        if "error" in operation:
            raise RuntimeError(f"Cloud operation failed with code {operation['error'].get('code')}")
        return operation.get("response", {})

    def engine(self):
        path = self.runtime + self.parent + "/reasoningEngines"
        listing = self.request(path)
        items = [r for r in listing.get("reasoningEngines", [])
                 if r.get("displayName", "").replace("_", "-") == "hello-world-agent"]
        if listing.get("nextPageToken") or len(items) != 1:
            raise RuntimeError("Expected one unambiguous hello-world-agent in the selected region")
        return self.request(self.runtime + items[0]["name"])

    def principal(self, engine):
        name = engine["name"]
        prefix = f"projects/{os.environ['PROJECT_NUMBER']}/locations/{self.region}/reasoningEngines/"
        if not re.fullmatch(re.escape(prefix) + r"\d+", name):
            raise ValueError("Agent is outside the selected project")
        domain = f"agents.global.org-{os.environ['ORGANIZATION_ID']}.system.id.goog"
        expected = f"{domain}/resources/aiplatform/{name}"
        effective = engine["spec"].get("effectiveIdentity", "").removeprefix("principal://")
        if effective != expected:
            raise ValueError("Unexpected workload principal")
        return "principal://" + effective
