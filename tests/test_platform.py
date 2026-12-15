import unittest
from scripts.register_platform import APIS, destinations


class PlatformTests(unittest.TestCase):
    def test_region_and_transport_variants(self):
        items = dict(destinations("us-central1"))
        self.assertEqual(len(items), 5 * len(APIS))
        self.assertEqual(len(set(items.values())), len(items))
        self.assertEqual(items["us-central1-aiplatform-mtls"], "https://us-central1-aiplatform.mtls.googleapis.com")
        self.assertEqual(items["agentregistry-us-central1-rep"], "https://agentregistry.us-central1.rep.googleapis.com")
        self.assertTrue(all(url.endswith(".googleapis.com") for url in items.values()))
