from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ingress import capital_result, query, confirm_post


class IngressTests(unittest.TestCase):
    def test_success_requires_structured_capital(self):
        self.assertTrue(capital_result('Tool result: {"capital": "Paris"}'))
        self.assertTrue(capital_result(r'TextContent(text=\'{\"capital\": \"Paris\"}\')'))
        self.assertFalse(capital_result("I think Paris is likely."))
        self.assertFalse(capital_result('{"capital":"Tokyo"}'))

    def test_stream_joins_content_without_printing(self):
        cloud = MagicMock()
        cloud.runtime = "https://example.org/"
        cloud.request.return_value = '{"content":"ok"}\\n{"content":"!"}'.replace("\\n", "\n")
        self.assertEqual(query(cloud, {"name": "example"}, "France"), "ok!")
        cloud.request.return_value = '[{"error":"test"}]'
        with self.assertRaises(ValueError):
            query(cloud, {"name": "example"}, "France")

    def test_empty_stream_is_not_a_success(self):
        cloud = MagicMock(runtime="https://example.org/")
        cloud.request.return_value = ""
        with self.assertRaisesRegex(ValueError, "Empty runtime stream"):
            query(cloud, {"name": "example"}, "France")

    def test_cloud_run_log_window(self):
        cloud = MagicMock(project="example", region="us-central1")
        with patch("ingress.cli", return_value="200") as log:
            confirm_post(cloud, "2026-01-01T00:00:00Z")
        self.assertIn('httpRequest.status=200', log.call_args.args[2])
        self.assertIn('timestamp>="2026-01-01T00:00:00Z"', log.call_args.args[2])
