from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from retire import targets


class InventoryTests(unittest.TestCase):
    def test_empty(self):
        cloud = MagicMock()
        cloud.request.return_value = {}
        self.assertFalse(any(targets(cloud).values()))

    def test_rejects_unrelated(self):
        cloud = MagicMock()
        cloud.request.side_effect = [{}, {"authzPolicies": [{"name": "project/policies/another"}]}]
        with self.assertRaises(RuntimeError):
            targets(cloud)

    def test_rejects_ambiguous_inventory(self):
        cloud = MagicMock()
        cloud.request.return_value = {"nextPageToken": "test"}
        with self.assertRaises(RuntimeError):
            targets(cloud)
