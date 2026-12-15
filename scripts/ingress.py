"""Correlate a signed Agent Runtime query with a successful Cloud Run POST."""
from datetime import datetime, timezone
import json
import re
import time
from control import Cloud, cli
from registry import TOOL


def query(c, engine, message):
    body = {"classMethod": "stream_query", "input": {"message": message}}
    response = c.request(c.runtime + engine["name"] + ":streamQuery", body, "POST", stream=True)
    if not response.strip():
        raise ValueError("Empty runtime stream. Inspect the runtime logs for discovery or TLS failures.")
    try:
        events = json.loads(response)
        if isinstance(events, dict):
            events = [events]
    except ValueError:
        events = [json.loads(line) for line in response.splitlines() if line.strip()]
    if not events or not all("content" in event for event in events):
        raise ValueError("Runtime returned no valid stream content")
    return "".join(e["content"] for e in events)


def capital_result(text):
    normalized = text.replace("\\\\", "").replace('\\"', '"')
    return bool(re.search(r'["\x27]capital["\x27]\s*:\s*["\x27]Paris["\x27]', normalized))


def confirm_post(c, start):
    expression = (f'resource.type="cloud_run_revision" AND resource.labels.service_name="{TOOL}" '
                  f'AND resource.labels.location="{c.region}" AND httpRequest.status=200 '
                  f'AND httpRequest.requestMethod="POST" AND timestamp>="{start}"')
    for _ in range(10):
        rows = cli("logging", "read", expression, "--project=" + c.project,
                   "--limit=5", "--format=value(httpRequest.status)")
        if "200" in rows.splitlines():
            return
        time.sleep(6)
    raise TimeoutError("No matching successful Cloud Run request was observed")


def main():
    c = Cloud()
    engine = c.engine()
    c.principal(engine)
    start = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    text = query(c, engine, "what is the capital of france?")
    if not capital_result(text):
        raise ValueError("Expected structured tool output containing Paris")
    print("The capital tool returned Paris.", flush=True)
    confirm_post(c, start)
    print("Verified HTTP 200 for a Cloud Run POST during this query window.")


if __name__ == "__main__":
    main()
