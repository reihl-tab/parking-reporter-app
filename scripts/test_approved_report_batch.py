import copy, hashlib, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approved_report_batch as b

H = lambda data: hashlib.sha256(data).hexdigest()


def case(index, category, photos, png_first=False):
    originals = [(b'\x89PNG\r\n\x1a\nraw-' if png_first and i == 0 else b'\xff\xd8orig-') + f'{index}-{i}'.encode()
                 for i in range(photos)]
    outgoing = [b'\xff\xd8out-' + f'{index}-{i}'.encode() for i in range(photos)]
    ext = lambda i: 'png' if png_first and i == 0 else 'jpg'
    report = dict(reportId=f'case{index}', text=f'Synthetic approved wording {index}.', subjectCode=category,
                  streetCode='', streetName='', houseNumber='', locationDescription=f'Synthetic place {index}',
                  coordinateX=220000 + index, coordinateY=630000, photos=[
                      dict(path=f'photos/approved-{i+1}.jpg', sha256=H(p)) for i, p in enumerate(outgoing)])
    manifest = dict(schemaVersion=1, report=report, originals=[
        dict(path=f'originals/photo-{i+1}.{ext(i)}', sha256=H(o)) for i, o in enumerate(originals)])
    raw = json.dumps(manifest).encode()
    entries = {'trial.json': raw}
    entries.update({m['path']: d for m, d in zip(manifest['originals'], originals)})
    entries.update({m['path']: d for m, d in zip(report['photos'], outgoing)})
    pin = dict(trialSha256=H(raw), originalSha256=H(originals[0]), outgoingSha256=H(outgoing[0]))
    return manifest, pin, entries


def package(cases, tamper=None):
    entries = {}
    head = dict(schemaVersion=1, cases=[pin for _, pin, _ in cases])
    entries['manifest.json'] = json.dumps(head).encode()
    for i, (_, _, files) in enumerate(cases):
        for name, data in files.items():
            entries[f'cases/{i:03d}/{name}'] = data
    if tamper: tamper(entries)
    directory = tempfile.mkdtemp(); path = Path(directory) / 'batch.zip'
    with zipfile.ZipFile(path, 'w') as archive:
        for name, data in entries.items(): archive.writestr(name, data)
    return path


def three():
    return [case(1, '1280', 2), case(2, '1072', 1, png_first=True), case(3, '5164', 3)]


class Ports:
    def __init__(self, fail_create_at=0, fail_attach_at=0, reconcile_fail=False):
        self.events, self.saved = [], {}
        self.creates = self.attaches = 0
        self.fail_create_at, self.fail_attach_at, self.reconcile_fail = fail_create_at, fail_attach_at, reconcile_fail

    def claim(self, identity):
        outer = self
        class Claim:
            def save(self, record):
                outer.events.append(('save', identity, record['state']))
                outer.saved.setdefault(identity, []).append(copy.deepcopy(record))
        return Claim()

    def reconcile(self, trials):
        self.events.append(('reconcile', len(trials)))
        if self.reconcile_fail: raise ValueError('history held')

    def guard(self):
        self.events.append(('guard',))

    def preflight(self, reports):
        self.events.append(('preflight', [r['reportId'] for r in reports]))

    def create(self, report):
        self.creates += 1
        self.events.append(('create', report['reportId'], report['subjectCode']))
        if self.creates == self.fail_create_at: raise ValueError('create uncertain')
        return dict(CaseIdInCRM='0' * 8 + f'-{self.creates}', WebCaseIdInCRM=f'web{self.creates}')

    def attach(self, case, report, photo):
        self.attaches += 1
        self.events.append(('attach', report['reportId'], photo['path'], case['WebCaseIdInCRM']))
        if self.attaches == self.fail_attach_at: raise ValueError('attach uncertain')
        return True


def manifests():
    return [c[0] for c in three()]


class BatchTests(unittest.TestCase):
    def run_batch(self, ports, items=None):
        results = []
        try:
            b.run_batch(items or manifests(), api=ports, claim_factory=ports.claim, reconcile=ports.reconcile,
                        guard=ports.guard, run_id='synthetic-run', results=results)
            error = None
        except ValueError as exc:
            error = exc
        return results, error

    def test_package_validates_mixed_categories_multiphoto_png_and_blank_house(self):
        loaded, outgoing, trials, oids = b.validate_batch_package(package(three()))
        self.assertEqual([m['report']['subjectCode'] for m in loaded], ['1280', '1072', '5164'])
        self.assertEqual(len(trials), 6)  # one identity pair per photo
        self.assertEqual(len(oids), 12)   # every original and every outgoing blob
        self.assertTrue(loaded[1]['originals'][0]['path'].endswith('.png'))

    def test_history_check_identity_contract_matches_the_existing_reconcile_inputs(self):
        _, _, trials, oids = b.validate_batch_package(package(three()))
        wanted = {t[k] for t in trials for k in ('originalSha256', 'outgoingSha256')}
        self.assertEqual(set(oids), wanted)  # exactly what approved_batch_history.reconcile requires
        self.assertTrue(all(len(v) == 40 for v in oids.values()))

    def test_worker_accepts_only_the_two_exact_batch_confirmations(self):
        import approved_batch_worker as w
        from datetime import datetime, timezone, timedelta
        now = datetime(2026, 11, 21, 16, tzinfo=timezone.utc)
        env = dict(GITHUB_REPOSITORY=w.REPOSITORY, GITHUB_REPOSITORY_ID=w.REPOSITORY_ID, GITHUB_ACTOR_ID=w.OWNER_ID,
                   GITHUB_TRIGGERING_ACTOR='reihlinstinct', GITHUB_REF='refs/heads/main',
                   GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_RUN_ATTEMPT='1', GITHUB_SHA='a' * 40,
                   TRIAL_OTHER_WRITERS_FENCED='CONFIRMED', SUBMISSION_EXPIRES_AT=(now + timedelta(hours=1)).isoformat(),
                   BATCH_PRIVATE_REF='b' * 40, BATCH_PRIVATE_PATH='batches/synthetic/input.zip.enc',
                   BATCH_APPROVED_OUTER_SHA256='c' * 64)
        for confirm in ('FILE_APPROVED_BATCH_ONCE', 'FILE_APPROVED_REPORT_BATCH_ONCE'):
            w.pin_inputs(dict(env, BATCH_CONFIRM=confirm), now)
        for confirm in ('', 'FILE_APPROVED_REPORT_ONCE', 'FILE_APPROVED_REPORT_BATCH_ONCE ', 'file_approved_report_batch_once'):
            with self.assertRaises(ValueError): w.pin_inputs(dict(env, BATCH_CONFIRM=confirm), now)

    def test_package_tampering_refuses(self):
        for tamper in [lambda e: e.update({'cases/000/extra.jpg': b'x'}),
                       lambda e: e.update({'cases/009/trial.json': b'x'}),
                       lambda e: e.update({'../x': b'x'}),
                       lambda e: e.update({'cases/002/photos/approved-1.jpg': b'\xff\xd8changed'}),
                       lambda e: e.pop('cases/001/originals/photo-1.png')]:
            with self.assertRaises(ValueError): b.validate_batch_package(package(three(), tamper))

    def test_duplicate_report_ids_or_photos_across_cases_refuse(self):
        dup_id = three(); m = dup_id[1][0]; m['report']['reportId'] = 'case1'
        with self.assertRaises(ValueError): b.check_batch([c[0] for c in dup_id])
        shared = [case(1, '1280', 1), case(1, '1280', 1)]
        shared[1][0]['report']['reportId'] = 'other'
        with self.assertRaises(ValueError): b.check_batch([c[0] for c in shared])
        unsafe = three(); unsafe[0][0]['report']['reportId'] = '../x'
        with self.assertRaises(ValueError): b.check_batch([c[0] for c in unsafe])

    def test_every_original_of_every_case_reserved_before_first_create(self):
        ports = Ports(); results, error = self.run_batch(ports)
        self.assertIsNone(error); self.assertEqual(len(results), 3)
        first_create = next(i for i, e in enumerate(ports.events) if e[0] == 'create')
        before = [e for e in ports.events[:first_create] if e[0] == 'save']
        self.assertEqual([e[2] for e in before][:6], ['reserved'] * 6)  # 2+1+3 claims reserved, no municipal effect yet
        self.assertEqual(len(before), 7)  # then only case1 'creating' intent precedes its create
        self.assertEqual(len(ports.saved), 6)
        self.assertEqual([e[0] for e in ports.events[:first_create] if e[0] != 'save'][:4],
                         ['guard', 'reconcile', 'guard', 'preflight'])
        creates = [e for e in ports.events if e[0] == 'create']
        self.assertEqual([c[1:] for c in creates], [('case1', '1280'), ('case2', '1072'), ('case3', '5164')])
        attaches = [e for e in ports.events if e[0] == 'attach']
        self.assertEqual([(a[1], a[2]) for a in attaches], [
            ('case1', 'photos/approved-1.jpg'), ('case1', 'photos/approved-2.jpg'), ('case2', 'photos/approved-1.jpg'),
            ('case3', 'photos/approved-1.jpg'), ('case3', 'photos/approved-2.jpg'), ('case3', 'photos/approved-3.jpg')])
        # each case's photos use the case reference created for THAT case
        self.assertEqual({(a[1], a[3]) for a in attaches}, {('case1', 'web1'), ('case2', 'web2'), ('case3', 'web3')})
        self.assertTrue(all(r['state'] == 'complete' for r in results))

    def test_history_hold_or_preflight_refusal_creates_nothing(self):
        ports = Ports(reconcile_fail=True); results, error = self.run_batch(ports)
        self.assertIsNotNone(error); self.assertEqual(results, [])
        self.assertFalse(any(e[0] in ('save', 'create', 'attach') for e in ports.events))

    def test_create_uncertainty_stops_whole_batch_keeping_completed_receipts(self):
        ports = Ports(fail_create_at=2); results, error = self.run_batch(ports)
        self.assertIsNotNone(error)
        self.assertEqual([r['report']['reportId'] if 'report' in r else r['manifest']['report']['reportId'] for r in results], ['case1'])
        self.assertEqual(ports.creates, 2)  # case3 is never contacted, case2 never repeated
        self.assertEqual(ports.attaches, 2)
        case2_primary = ports.saved[manifests()[1]['originals'][0]['sha256']]
        self.assertEqual(case2_primary[-1]['state'], 'creating')

    def test_attach_uncertainty_stops_without_retry_or_next_case(self):
        ports = Ports(fail_attach_at=2); results, error = self.run_batch(ports)
        self.assertIsNotNone(error); self.assertEqual(results, [])
        self.assertEqual(ports.creates, 1); self.assertEqual(ports.attaches, 2)
        primary = ports.saved[manifests()[0]['originals'][0]['sha256']][-1]
        self.assertEqual(primary['state'], 'attaching')
        self.assertTrue(primary['municipalCreateAccepted'])
        self.assertEqual(primary['photos'][0]['state'], 'attached')
        self.assertEqual(primary['photos'][1]['state'], 'attaching')

    def test_mutation_by_port_or_guard_is_refused(self):
        ports = Ports(); items = manifests()
        def mutate(reports): reports[0]['text'] = 'changed by port'
        ports.preflight = lambda reports: mutate(reports)
        results, error = self.run_batch(ports, items)  # copies protect the approved input
        self.assertIsNone(error)
        self.assertEqual([m['report']['text'] for m in items][0], 'Synthetic approved wording 1.')
        ports2 = Ports(); items2 = manifests()
        calls = []
        def refuse():
            calls.append(1)
            if len(calls) == 6: raise ValueError('route or source guard refused')
        ports2.guard = refuse
        results, error = self.run_batch(ports2, items2)
        self.assertIsNotNone(error); self.assertEqual(ports2.creates, 0)

    def test_stage_photos_uses_only_validated_ids_and_fixed_names(self):
        loaded, outgoing, _, _ = b.validate_batch_package(package(three()))
        root = Path(tempfile.mkdtemp()); root.chmod(0o700)
        b.stage_photos(root, loaded, outgoing)
        self.assertEqual(sorted(p.relative_to(root).as_posix() for p in root.rglob('*.jpg')), [
            'reports/case1/photos/approved-1.jpg', 'reports/case1/photos/approved-2.jpg',
            'reports/case2/photos/approved-1.jpg', 'reports/case3/photos/approved-1.jpg',
            'reports/case3/photos/approved-2.jpg', 'reports/case3/photos/approved-3.jpg'])
        with self.assertRaises(Exception): b.stage_photos(root, loaded, outgoing)  # never overwrite


if __name__ == '__main__': unittest.main()
