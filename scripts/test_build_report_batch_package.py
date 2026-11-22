"""Synthetic only: package builder round-trip and end-to-end history check over a real Git snapshot."""
import hashlib, json, subprocess, tempfile, unittest
from pathlib import Path

import approved_report_batch as b
import build_report_batch_package as build
from approved_batch_history import reconcile
from audit_legacy_history import Snapshot

PASSWORD = b'synthetic-test-password'


def files(root):
    def w(name, data): (root / name).write_bytes(data); return name
    spec = dict(cases=[
        dict(report=dict(reportId='one', text='Synthetic wording one.', subjectCode='1280', streetCode='', streetName='',
                         houseNumber='', locationDescription='Synthetic place one', coordinateX=220001, coordinateY=630000),
             originals=[w('o1a.jpg', b'\xff\xd8orig-1a'), w('o1b.jpg', b'\xff\xd8orig-1b')],
             outgoing=[w('p1a.jpg', b'\xff\xd8out-1a'), w('p1b.jpg', b'\xff\xd8out-1b')]),
        dict(report=dict(reportId='two', text='Synthetic wording two.', subjectCode='5164', streetCode='', streetName='',
                         houseNumber='', locationDescription='Synthetic place two', coordinateX=220002, coordinateY=630000),
             originals=[w('o2.png', b'\x89PNG\r\n\x1a\nraw-2')], outgoing=[w('p2.jpg', b'\xff\xd8out-2')])])
    return spec


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        self.spec = files(self.root)

    def tearDown(self): self.temp.cleanup()

    def make(self, spec=None):
        out = self.root / f'package-{len(list(self.root.glob("package-*")))}.zip'
        return build.build(spec or self.spec, out, self.root)

    def test_round_trip_through_the_worker_validator(self):
        result = self.make()
        manifests, outgoing, trials, oids = b.validate_batch_package(result['path'])
        self.assertEqual([m['report']['reportId'] for m in manifests], ['one', 'two'])
        self.assertEqual(manifests[1]['originals'][0]['path'], 'originals/photo-1.png')
        self.assertEqual(len(trials), 3)

    def test_refusals_leave_no_package(self):
        bad = json.loads(json.dumps(self.spec)); bad['cases'][0]['report']['subjectCode'] = '12x'
        with self.assertRaises(ValueError): self.make(bad)
        self.assertEqual(list(self.root.glob('package-*')), [])
        bad = json.loads(json.dumps(self.spec)); bad['cases'][1]['originals'] = ['p2.jpg']  # same hash as outgoing
        (self.root / 'gif.bin').write_bytes(b'GIF89a')
        bad['cases'][0]['originals'][0] = 'gif.bin'
        with self.assertRaises(ValueError): self.make(bad)
        bad = json.loads(json.dumps(self.spec)); bad['cases'][0]['outgoing'] = ['o2.png', 'p1b.jpg']
        with self.assertRaises(ValueError): self.make(bad)
        bad = json.loads(json.dumps(self.spec)); bad['cases'][0]['report']['photos'] = []
        with self.assertRaises(ValueError): self.make(bad)
        out = self.root / 'exists.zip'; out.write_bytes(b'x')
        with self.assertRaises(ValueError): build.build(self.spec, out, self.root)

    def snapshot_scan(self, history_files):
        _, _, trials, oids = b.validate_batch_package(self.make()['path'])
        repo = Path(tempfile.mkdtemp(dir=self.root, prefix='history-'))
        git = lambda *a: subprocess.check_output(['git', '-C', str(repo), *a], stderr=subprocess.DEVNULL).decode().strip()
        git('init', '-q'); git('config', 'user.name', 'S'); git('config', 'user.email', 's@example.invalid')
        for name, data in {'reports/old/report.json': b'{"text":"old synthetic"}', 'ledger.json': b'{"version":1}',
                           **history_files}.items():
            path = repo / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        git('add', '.'); git('-c', 'commit.gpgsign=false', 'commit', '-qm', 's')
        snapshot = Snapshot(repo, git('rev-parse', 'HEAD'))
        return reconcile([snapshot, snapshot], trials, PASSWORD, oids)

    def test_unrelated_history_passes_for_a_general_package(self):
        self.assertGreater(self.snapshot_scan({})['checkedObjects'], 0)

    def test_history_holds_every_original_and_outgoing_of_every_case(self):
        for name, data in [('reports/old/a.jpg', b'\xff\xd8orig-1b'),   # non-leading original of case 1
                           ('requests/old/b.png', b'\x89PNG\r\n\x1a\nraw-2'),  # PNG original of case 2
                           ('reports/old/c.jpg', b'\xff\xd8out-1b'),    # non-leading outgoing
                           ('reports/old/d.jpg', b'\xff\xd8out-2')]:
            with self.assertRaises(ValueError): self.snapshot_scan({name: data})

    def test_history_holds_case_wording_and_photo_hash_aliases(self):
        for doc in [{'text': 'Synthetic wording two.'}, {'sha': hashlib.sha256(b'\xff\xd8orig-1a').hexdigest()}]:
            with self.assertRaises(ValueError): self.snapshot_scan({'reports/old/r.json': json.dumps(doc).encode()})


if __name__ == '__main__': unittest.main()
