from pathlib import Path
import ssl
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gateway_trust import validated_roots, stage


class TrustTests(unittest.TestCase):
    def test_missing_or_unrelated_material_is_rejected(self):
        for value in [[], None, ["not a certificate"], [{}], "not a list"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validated_roots(value)

    def test_one_certificate_per_file(self):
        root = ssl.DER_cert_to_PEM_cert(ssl.create_default_context().get_ca_certs(binary_form=True)[0])
        with self.assertRaises(ValueError):
            validated_roots([root + root])
        c = MagicMock()
        c.network = "https://example.org/"
        c.parent = "projects/demo/locations/example"
        c.request.return_value = {"googleManaged": {"governedAccessPath": "AGENT_TO_ANYWHERE"},
                                  "agentGatewayCard": {"rootCertificates": [root]}}
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "test-trust"
            stage(c, target)
            self.assertEqual((target / "gateway-0.crt").read_text(), root)
            with self.assertRaises(FileExistsError):
                stage(c, target)

    def test_wrong_direction(self):
        c = MagicMock()
        c.request.return_value = {"googleManaged": {"governedAccessPath": "CLIENT_TO_AGENT"}}
        with self.assertRaisesRegex(ValueError, "gateway mode"):
            stage(c, None)
