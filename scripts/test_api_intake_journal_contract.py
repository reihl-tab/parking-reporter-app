"""Real offline intake -> API controller -> SQLite journal contract, synthetic ports only."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zipfile

from live_batch_input import InvalidBatch, validate_manifest, validate_zip
from live_batch_api import run_api_batch
from live_batch_journal import BatchJournal


class IntakeJournalContractTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.path = self.root/'journal.db'
        self.journal = BatchJournal(self.path); self.addCleanup(lambda: self.journal.close())
        self.image = b'\xff\xd8\xffsynthetic-image-signature-only'
        self.addresses = b'{}'
        self.files = {'manifest.json': b'{}', 'addresses.json': self.addresses, 'photos/a.jpg': self.image}
        self.manifest = dict(schemaVersion=1, batchId='contract', reports=[dict(
            reportId='first', text='synthetic first report', textSha256=self.sha(b'synthetic first report'),
            plate='1234567', address='synthetic street 1', latitude=31.0, longitude=35.0,
            capturedAt='2026-01-01T12:00:00+02:00', subjectCode='1145',
            photos=[dict(path='photos/a.jpg', sha256=self.sha(self.image))])])
        self.events = []
        parent = self
        class Api:
            def preflight(self, reports): parent.events.append('preflight')
            def create(self, report):
                parent.assertEqual('creating', parent.reopened_state(report['reportId']))
                parent.events.append('create'); return {'WebCaseIdInCRM': 'synthetic-case'}
            def attach(self, case, report, photo):
                parent.assertEqual('attaching', parent.reopened_state(report['reportId']))
                parent.events.append('attach'); return True
        self.api = Api()

    @staticmethod
    def sha(data): return hashlib.sha256(data).hexdigest()

    def reopened_state(self, rid):
        other = BatchJournal(self.path)
        try: return other.state(rid)
        finally: other.close()

    def validated_zip(self, manifest=None, bad_photo=False):
        path = self.root/'input.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('manifest.json', json.dumps(manifest or self.manifest))
            archive.writestr('addresses.json', self.addresses)
            archive.writestr('photos/a.jpg', self.image + (b'tamper' if bad_photo else b''))
        return validate_zip(path, self.sha(path.read_bytes()), {'1145'}, self.sha(self.addresses))

    def trigger(self, name, when):
        # Static test-controlled SQL; no report content enters executable statements.
        self.journal.db.execute('CREATE TRIGGER '+name+' '+when+" BEGIN SELECT RAISE(ABORT, 'synthetic persistence failure'); END")

    def test_contract_suite_is_executed_by_repository_ci(self):
        workflow=(Path(__file__).resolve().parents[1]/'.github/workflows/repository-checks.yml').read_text()
        self.assertIn('scripts/run_unittest_file.py scripts/test_api_intake_journal_contract.py',workflow)

    def test_validated_zip_and_actual_controller_complete_after_durable_intents(self):
        manifest = self.validated_zip()
        run_api_batch(self.journal, manifest, self.api)
        self.assertEqual(['preflight', 'create', 'attach'], self.events)
        self.assertEqual('complete', self.reopened_state('first'))
        before = list(self.events)
        with self.assertRaises(InvalidBatch): run_api_batch(self.journal, manifest, self.api)
        self.assertEqual(before+['preflight'], self.events)

    def test_intake_refusals_never_enter_controller_or_reserve(self):
        for change in ['bad-text', 'duplicate-id', 'wrong-photo', 'extra-field']:
            bad = copy.deepcopy(self.manifest)
            if change == 'bad-text': bad['reports'][0]['text'] += 'tamper'
            if change == 'duplicate-id': bad['reports'].append(copy.deepcopy(bad['reports'][0]))
            if change == 'extra-field': bad['reports'][0]['unapproved'] = True
            with self.subTest(change=change), self.assertRaises(InvalidBatch):
                run_api_batch(self.journal, self.validated_zip(bad, bad_photo=change=='wrong-photo'), self.api)
        self.assertEqual([], self.events)
        self.assertEqual(0, self.journal.db.execute('SELECT count(*) FROM batches').fetchone()[0])

    def test_modern_zero_photo_completion_through_actual_manifest_validator(self):
        modern = copy.deepcopy(self.manifest); modern['schemaVersion'] = 2
        modern['reports'][0].update(plate='', capturedAt=None, photos=[])
        files = {k:v for k,v in self.files.items() if not k.startswith('photos/')}
        validated = validate_manifest(modern, files, {'1145'})
        run_api_batch(self.journal, validated, self.api)
        self.assertEqual(['preflight','create'],self.events)
        self.assertEqual('complete',self.reopened_state('first'))
        # This only tests optional fields, not topic permission or v2 author derivation.

    def test_real_reservation_rollback_blocks_create_and_preserves_existing_identity(self):
        manifest = self.validated_zip(); self.journal.reserve(manifest)
        later = copy.deepcopy(manifest); later['batchId']='second'; later['reports'][0]['reportId']='new'
        with self.assertRaises(InvalidBatch): run_api_batch(self.journal,later,self.api)
        self.assertEqual(['preflight'],self.events)
        self.assertEqual('reserved',self.reopened_state('first'))
        self.assertIsNone(self.journal.db.execute("SELECT 1 FROM batches WHERE id='second'").fetchone())
        self.assertIsNone(self.journal.db.execute("SELECT 1 FROM reports WHERE id='new'").fetchone())

    def test_sql_failure_before_create_intent_blocks_write(self):
        self.trigger('deny_intent', "BEFORE UPDATE OF state ON reports WHEN NEW.state='creating'")
        with self.assertRaises(sqlite3.IntegrityError): run_api_batch(self.journal,self.validated_zip(),self.api)
        self.assertEqual(['preflight'],self.events)
        self.assertEqual('reserved',self.reopened_state('first'))

    def test_case_save_failure_after_acceptance_holds_creating_without_replay(self):
        self.trigger('deny_case', 'BEFORE UPDATE OF case_json ON reports')
        manifest = self.validated_zip()
        with self.assertRaises(sqlite3.IntegrityError): run_api_batch(self.journal,manifest,self.api)
        self.assertEqual(['preflight','create'],self.events)
        self.assertEqual('creating',self.reopened_state('first'))
        with self.assertRaises(InvalidBatch): run_api_batch(self.journal,manifest,self.api)
        self.assertEqual(1,self.events.count('create')); self.assertNotIn('attach',self.events)

    def test_photo_save_failure_after_acceptance_holds_attaching_without_replay(self):
        self.trigger('deny_photo', "BEFORE UPDATE OF state ON photos WHEN NEW.state='complete'")
        manifest = self.validated_zip()
        with self.assertRaises(sqlite3.IntegrityError): run_api_batch(self.journal,manifest,self.api)
        self.assertEqual(['preflight','create','attach'],self.events)
        self.assertEqual('attaching',self.reopened_state('first'))
        with self.assertRaises(InvalidBatch): run_api_batch(self.journal,manifest,self.api)
        self.assertEqual(1,self.events.count('create')); self.assertEqual(1,self.events.count('attach'))

    def test_confirmed_zero_photo_case_save_failure_is_not_false_completion(self):
        modern=copy.deepcopy(self.manifest); modern['schemaVersion']=2; modern['reports'][0]['photos']=[]
        files={k:v for k,v in self.files.items() if not k.startswith('photos/')}
        manifest=validate_manifest(modern,files,{'1145'})
        self.trigger('deny_case', 'BEFORE UPDATE OF case_json ON reports')
        with self.assertRaises(sqlite3.IntegrityError):run_api_batch(self.journal,manifest,self.api)
        self.assertEqual('creating',self.reopened_state('first'))
        self.assertEqual(['preflight','create'],self.events)


if __name__ == '__main__': unittest.main()
