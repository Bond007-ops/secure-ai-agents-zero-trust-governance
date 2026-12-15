import ast
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from registry import AGENT, TOOL, gateway_patch, registration
from control import Cloud


class RegistryTests(unittest.TestCase):
    def test_tool_contract_matches_server_decorators(self):
        payload = registration(TOOL, "https://tool.example.org")
        self.assertEqual(payload["interfaces"][0]["protocolBinding"], "JSONRPC")
        doc = payload["mcpServerSpec"]
        self.assertEqual(doc["type"], "TOOL_SPEC")
        tools = {t["name"]: t["inputSchema"]["required"] for t in doc["content"]["tools"]}
        source = ast.parse((ROOT / "mcp-servers/sample-tool/server.py").read_text())
        functions = {}
        for f in source.body:
            if isinstance(f, ast.FunctionDef):
                for decor in f.decorator_list:
                    if isinstance(decor, ast.Call) and getattr(decor.func, "attr", "") == "tool":
                        name = next(k.value.value for k in decor.keywords if k.arg == "name")
                        functions[name] = [a.arg for a in f.args.args]
        self.assertEqual(tools, functions)
        self.assertEqual(tools, {"get_sanitized_record": ["record"], "get_capital": ["location"], "get_hostname": []})

    def test_agent_interface(self):
        doc = registration(AGENT, "https://agent.example.org")
        self.assertEqual(doc["agentSpec"], {"type": "NO_SPEC"})
        self.assertEqual(doc["interfaces"][0]["protocolBinding"], "HTTP_JSON")

    def test_patch_preserves_package_and_existing_settings(self):
        env = [{"name": "LOCATION", "value": "example-region"}]
        body, mask = gateway_patch({"deploymentSpec": {"env": env}, "packageSpec": {"pythonVersion": "3.12"}}, "gateway")
        self.assertIn("spec.packageSpec", mask)
        self.assertEqual(body["spec"]["packageSpec"]["pythonVersion"], "3.12")
        self.assertIn(env[0], body["spec"]["deploymentSpec"]["env"])
        self.assertEqual(gateway_patch(body["spec"], "gateway"), (body, mask))

    def test_source_engine_has_no_package(self):
        body, mask = gateway_patch({"sourceCodeSpec": {}}, "gateway")
        self.assertNotIn("spec.packageSpec", mask)
        self.assertEqual(set(body["spec"]), {"deploymentSpec"})

    @patch.dict(os.environ, PROJECT_NUMBER="123", ORGANIZATION_ID="456")
    def test_identity_must_name_the_same_deployment(self):
        c = Cloud.__new__(Cloud)
        c.region = "us-central1"
        name = "projects/123/locations/us-central1/reasoningEngines/1"
        subject = "agents.global.org-456.system.id.goog/resources/aiplatform/" + name
        spec = {"effectiveIdentity": subject}
        self.assertEqual(c.principal({"name": name, "spec": spec}), "principal://" + subject)
        with self.assertRaises(ValueError):
            c.principal({"name": name + "0", "spec": spec})
