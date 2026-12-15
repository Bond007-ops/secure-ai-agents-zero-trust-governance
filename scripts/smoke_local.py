"""Run the two application packages on loopback with simulated discovery and identity."""
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
tool = root / "mcp-servers/sample-tool"
sys.path.insert(0, str(root / "agents/hello_agent/app"))
os.environ["AGENT_REGISTRY_ENDPOINT"] = "https://example.invalid"
import agent

worker = """
from http.server import HTTPServer
from server import MCPRequestHandler
server = HTTPServer(("127.0.0.1", 0), MCPRequestHandler)
print(server.server_port, flush=True)
server.serve_forever()
"""


def main():
    with subprocess.Popen([str(tool / ".venv/bin/python"), "-c", worker], cwd=tool,
                          stdout=subprocess.PIPE, text=True, env={"PATH": os.environ["PATH"]}) as proc:
        try:
            port = int(proc.stdout.readline())
            address = f"http://127.0.0.1:{port}/"
            with patch("agent.resolve_tool_uri", return_value=address), patch(
                "agent.fetch_oidc_token", return_value="local-test-only"
            ):
                instance = agent.RootAgent()
                for prompt, expected in [("France", "Paris"), ("Japan", "Tokyo"),
                                         ("SSN sample [US_SOCIAL_SECURITY_NUMBER]", "sanitized_record")]:
                    content = list(instance.stream_query(message=prompt))[0]["content"]
                    if expected not in content:
                        raise AssertionError(f"Missing field or answer: {expected}")
            print("Three local HTTP requests passed. Cloud authorization and redaction are separate tests.")
        finally:
            proc.terminate()
            proc.wait(timeout=6)


if __name__ == "__main__":
    main()
