import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from access import contains, grant


class PolicyTests(unittest.TestCase):
    def test_preserves_concurrent_write_guard_and_existing_grants(self):
        original = {"etag": "sample-etag", "version": 3, "bindings": [
            {"role": "roles/iap.egressor", "members": ["previous"], "condition": {"expression": "false"}},
            {"role": "roles/viewer", "members": ["another"]},
        ]}
        result = grant(original, "roles/iap.egressor", "workload")
        self.assertEqual(result["etag"], original["etag"])
        self.assertEqual(result["bindings"][:2], original["bindings"])
        self.assertEqual(len(original["bindings"]), 2)
        self.assertTrue(contains(result, "roles/iap.egressor", "workload"))
        self.assertFalse(contains(result, "roles/iap.egressor", "previous"))
        self.assertEqual(result, grant(result, "roles/iap.egressor", "workload"))

    def test_adds_to_existing_unconditional_binding(self):
        policy = grant({}, "roles/iap.egressor", "first")
        result = grant(policy, "roles/iap.egressor", "second")
        self.assertEqual(result["bindings"][0]["members"], ["first", "second"])


class EnforcementTests(unittest.TestCase):
    def test_missing_version_dry_run_and_fail_open_are_rejected(self):
        from check_policies import check
        from unittest.mock import patch
        for fields in ({"metadata": {}}, {"metadata": {"iapPolicyVersion": "V1", "iamEnforcementMode": "DRY_RUN"}},
                       {"failOpen": True, "metadata": {"iapPolicyVersion": "V1"}}):
            with self.subTest(fields=fields), patch("check_policies.policy", return_value={
                    "service": "iap.googleapis.com", **fields}):
                with self.assertRaisesRegex(RuntimeError, "IAP enforcement"):
                    check(None, "access")
