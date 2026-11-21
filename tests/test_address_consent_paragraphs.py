"""Approved consent wording preserved with explicit locale-safe paragraph keys."""
import json
from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[1]
class ConsentParagraphTest(unittest.TestCase):
    def test_paragraphs_reconstruct_every_existing_translation_exactly(self):
        rows = json.loads((ROOT/'app/src/main/assets/i18n/strings.json').read_text())['strings']
        for language, original in rows['review.edit.geocode_note'].items():
            parts = [rows['review.edit.geocode_note.p'+str(i)][language] for i in (1,2,3)]
            self.assertTrue(all(parts))
            self.assertEqual(original, ' '.join(parts), language)
    def test_scroll_affordance_does_not_add_network_or_automatic_consent(self):
        source = (ROOT/'app/src/main/java/io/github/reihlinstinct/reporter/ui/ReviewScreen.kt').read_text()
        dialog = source.split('if (askAddressConsent) {',1)[1].split('// Issue #256',1)[0]
        self.assertIn('consentScroll.canScrollForward', dialog)
        self.assertIn('address-consent-more', dialog)
        self.assertNotIn('.split(', dialog)
        self.assertEqual(1, dialog.count('findAddress()'))
        self.assertIn('confirmButton', dialog)
