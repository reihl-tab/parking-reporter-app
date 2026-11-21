from pathlib import Path
import unittest
class RotationIssueProcessTest(unittest.TestCase):
    def test_template_requires_tracking_and_separate_effect_approval(self):
        text=(Path(__file__).resolve().parents[1]/'.github/PULL_REQUEST_TEMPLATE.md').read_text()
        for token in ('link a dedicated tracking issue', 'recovery/rollback plan', 'separate owner approval', 'priority labels', 'Never paste key material'):
            self.assertIn(token,text)
