from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
class CheckoutAnnotationTest(unittest.TestCase):
    def test_exact_pin_has_no_conflicting_release_comments(self):
        labels=set()
        for path in (ROOT/'.github/workflows').glob('*.yml'):
            for line in path.read_text().splitlines():
                if 'actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1' in line:
                    labels.add(line.split('#',1)[1].strip() if '#' in line else '')
        self.assertEqual({''},labels)
