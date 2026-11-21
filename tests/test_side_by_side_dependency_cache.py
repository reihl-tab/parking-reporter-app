"""Preview must use the same exact read-only dependency cache as green Android CI."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PreviewDependencyCacheTest(unittest.TestCase):
    def test_exact_read_only_cache_matches_android(self):
        def block(name):
            text = (ROOT / '.github/workflows' / name).read_text()
            start = text.index('      - name: Restore exact dependency-only cache')
            end = text.index('      - run: sh scripts/prepare_wrapper.sh', start)
            return text[start:end]
        cache = block('side-by-side-preview.yml')
        self.assertEqual(cache, block('android.yml'))
        self.assertIn('actions/cache/restore@', cache)
        self.assertNotIn('restore-keys:', cache)
        self.assertNotIn('actions/cache/save@', cache)
        self.assertIn('settings.gradle.kts', cache)
        self.assertIn('app/build.gradle.kts', cache)
