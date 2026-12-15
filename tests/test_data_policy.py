import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from data_policy import EXPECTED_TYPES, validate_floor, validate_templates


class DataPolicyTests(unittest.TestCase):
    def setUp(self):
        names = [{"name": t} for t in sorted(EXPECTED_TYPES)]
        self.detector = {"inspectConfig": {"infoTypes": names, "minLikelihood": "POSSIBLE"}}
        self.action = {"infoTypes": copy.deepcopy(names),
                       "primitiveTransformation": {"replaceWithInfoTypeConfig": {}}}
        self.transform = {"deidentifyConfig": {"infoTypeTransformations": {"transformations": [self.action]}}}
        self.floor = {"enableFloorSettingEnforcement": True, "integratedServices": ["AI_PLATFORM"],
                      "aiPlatformFloorSetting": {"inspectAndBlock": True, "enableCloudLogging": True},
                      "filterConfig": {"piAndJailbreakFilterSettings": {"filterEnforcement": "ENABLED"}}}

    def test_matching_directives(self):
        validate_templates(self.detector, self.transform)
        validate_floor(self.floor)

    def test_inspection_alone_is_insufficient(self):
        self.floor["aiPlatformFloorSetting"] = {"inspectOnly": True, "enableCloudLogging": True}
        with self.assertRaises(ValueError):
            validate_floor(self.floor)

    def test_missing_transformation(self):
        self.action["infoTypes"].pop()
        with self.assertRaises(ValueError):
            validate_templates(self.detector, self.transform)

    def test_label_required(self):
        self.action["primitiveTransformation"] = {"redactConfig": {}}
        with self.assertRaises(ValueError):
            validate_templates(self.detector, self.transform)


class PolicyActivationTests(unittest.TestCase):
    def test_reservation_is_not_treated_as_enforcement(self):
        from unittest.mock import MagicMock, patch
        from check_policies import policy
        c = MagicMock(security="api/", network="api/")
        c.parent = "projects/demo/locations/us-central1"
        binding = {"policyProfile": "CONTENT_AUTHZ", "action": "CUSTOM",
                   "target": {"resources": [c.parent + "/agentGateways/gateway-egress"]},
                   "customProvider": {"authzExtension": {"resources": [c.parent + "/authzExtensions/example"]}}}
        c.request.side_effect = [{"target": {}}, binding, {"service": "active"}]
        with patch("check_policies.time.sleep") as pause:
            self.assertEqual(policy(c, "ma", "example", "CONTENT_AUTHZ"), {"service": "active"})
        pause.assert_called_once_with(10)

    def test_reject_wrong_gateway_without_retry(self):
        from unittest.mock import MagicMock, patch
        from check_policies import policy
        c = MagicMock(security="api/")
        c.parent = "projects/demo/locations/us-central1"
        c.request.return_value = {"policyProfile": "CONTENT_AUTHZ", "action": "CUSTOM",
                                  "target": {"resources": ["projects/demo/agentGateways/other"]}}
        with patch("check_policies.time.sleep") as pause, self.assertRaises(RuntimeError):
            policy(c, "ma", "example", "CONTENT_AUTHZ")
        pause.assert_not_called()
