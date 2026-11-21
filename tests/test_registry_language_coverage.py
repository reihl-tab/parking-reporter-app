from pathlib import Path
import unittest
class RegistryLanguageCoverageTest(unittest.TestCase):
    def test_inactive_record_proof_explicitly_covers_hebrew_and_english(self):
        text=(Path(__file__).resolve().parents[1]/'app/src/androidTest/java/io/github/reihlinstinct/reporter/RegistryReviewTest.kt').read_text()
        self.assertIn('inactiveRecordLineShowsInHebrew',text)
        self.assertIn('activeRecordHasNoInactiveLineInHebrew',text)
        block=text.split('inactiveRecordLineShowsInAnotherLanguageOnlyWhenInactive',1)[1]
        self.assertIn('single { it.nativeName == "English" }.code',block)
        self.assertNotIn('languages.first',block)
