from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from safety import redacted, screened


class SafetyTests(unittest.TestCase):
    def test_plain_403_is_not_intervention(self):
        self.assertFalse(screened("Authorization failed (HTTP 403)"))
        self.assertFalse(screened("Content Safety Intervention (HTTP 403): IAP permission denied"))
        for status in (403, 798, 799):
            self.assertTrue(screened(f"Content Safety Intervention (HTTP {status}): Blocked by content filter."))

    def test_both_annotation_and_removal_are_required(self):
        sample = "000-00-0000"
        tag = "[US_SOCIAL_SECURITY_NUMBER]"
        self.assertFalse(redacted(tag, sample))
        self.assertFalse(redacted("sanitized_record omitted", sample))
        self.assertFalse(redacted("sanitized_record " + tag + " " + sample, sample))
        self.assertFalse(redacted("sanitized_record " + tag + " 000000000", sample))
        self.assertTrue(redacted("sanitized_record " + tag, sample))
