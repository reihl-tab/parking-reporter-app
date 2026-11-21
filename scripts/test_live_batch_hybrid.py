import copy
from pathlib import Path
import tempfile
import unittest

from live_batch_hybrid import partition, run_hybrid
from live_batch_input import InvalidBatch
from live_batch_journal import BatchJournal


class HybridTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.j = BatchJournal(Path(self.t.name) / 'journal.db'); self.addCleanup(self.j.close)
        self.m = {'schemaVersion': 2, 'batchId': 'batch', 'reports': [
            dict(reportId='a', textSha256='a' * 64, photos=[]),
            dict(reportId='b', textSha256='b' * 64, photos=[dict(sha256='c' * 64, path='photos/b.jpg')])]}
        self.events = []
        parent = self
        class Adapter:
            def __init__(self, lane): self.lane = lane
            def preflight(self, reports): parent.events.append(('preflight', self.lane))
            def create(self, report):
                parent.assertEqual(parent.j.state(report['reportId']), 'creating')
                parent.events.append(('create', self.lane))
                return {'WebCaseIdInCRM': 'synthetic-' + report['reportId']}
            def attach(self, case, report, photo):
                parent.assertEqual(parent.j.state(report['reportId']), 'attaching')
                parent.events.append(('attach', self.lane)); return True
        self.ui, self.direct = Adapter('ui'), Adapter('direct')

    def test_real_bridge_preflight_uses_only_prepare_then_one_login(self):
        from live_batch_hybrid import BridgeAdapter
        from unittest.mock import Mock
        bridge = object.__new__(BridgeAdapter)
        bridge.request = Mock(return_value={'success': True})
        bridge.preflight(self.m['reports'])
        self.assertEqual(['prepare', 'prepare', 'login'], [c.args[0] for c in bridge.request.call_args_list])
        self.assertEqual(self.m['reports'], [c.kwargs['report'] for c in bridge.request.call_args_list[:-1]])

    def test_prepare_refusal_prevents_login_and_any_write_operation(self):
        from live_batch_hybrid import BridgeAdapter
        from unittest.mock import Mock
        bridge = object.__new__(BridgeAdapter)
        bridge.request = Mock(side_effect=InvalidBatch('synthetic prepare refusal'))
        with self.assertRaises(InvalidBatch): bridge.preflight(self.m['reports'])
        self.assertEqual(['prepare'], [c.args[0] for c in bridge.request.call_args_list])

    def test_hybrid_order_and_zero_photo(self):
        run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(self.events, [('preflight','ui'), ('preflight','direct'), ('create','ui'), ('create','direct'), ('attach','direct')])
        self.assertEqual(self.j.state('a'), 'complete'); self.assertEqual(self.j.state('b'), 'complete')
        with self.assertRaises(InvalidBatch): run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(sum(e[0] == 'create' for e in self.events), 2)

    def test_missing_ui_or_invalid_partition_never_writes(self):
        for selected in [[], ['a','a'], ['unknown']]:
            with self.assertRaises(InvalidBatch): partition(self.m, selected)
        with self.assertRaises(InvalidBatch): run_hybrid(self.j, self.m, ['a'], self.direct, None)
        self.assertEqual(self.events, [])

    def test_absent_ui_never_reserves_even_when_direct_port_is_available(self):
        from unittest.mock import Mock
        journal, direct = Mock(), Mock()
        with self.assertRaisesRegex(InvalidBatch, 'UI boundary adapter not implemented'):
            run_hybrid(journal, self.m, ['a'], direct, None)
        self.assertEqual([], journal.mock_calls)
        self.assertEqual([], direct.mock_calls)
    def test_duplicate_or_malformed_report_identity_stops_before_ports(self):
        for reports in ([], None, [None], [{}], [dict(reportId=' ')],
                        [dict(reportId='a'), dict(reportId='a')]):
            with self.subTest(reports=reports), self.assertRaises(InvalidBatch):
                run_hybrid(self.j, {'reports': reports}, ['a'], self.direct, self.ui)
            self.assertEqual([], self.events)
            self.assertEqual(0, self.j.db.execute('SELECT count(*) FROM reports').fetchone()[0])
        for selected in ([{}], [None], ['a', []]):
            with self.assertRaises(InvalidBatch):
                run_hybrid(self.j, self.m, selected, self.direct, self.ui)
            self.assertEqual([], self.events)

    def test_readonly_preflight_failure_never_reserves(self):
        def fail(reports): raise InvalidBatch('synthetic login failure')
        self.direct.preflight = fail
        with self.assertRaises(InvalidBatch): run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(self.j.db.execute('SELECT count(*) FROM reports').fetchone()[0], 0)
        self.assertFalse(any(e[0] == 'create' for e in self.events))

    def test_create_failure_holds_and_prevents_other_lane(self):
        def fail(report): raise InvalidBatch('synthetic unknown create')
        self.ui.create = fail
        with self.assertRaises(InvalidBatch): run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(self.j.state('a'), 'creating'); self.assertEqual(self.j.state('b'), 'reserved')
        self.assertFalse(any(e == ('create','direct') for e in self.events))

    def test_attachment_failure_no_fallback_or_recreate(self):
        self.direct.attach = lambda *args: False
        with self.assertRaises(InvalidBatch): run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(self.j.state('a'), 'complete'); self.assertEqual(self.j.state('b'), 'attaching')
        self.assertEqual(sum(e[0] == 'create' for e in self.events), 2)

    def test_workflow_stays_protected_prepare_only_and_secret_free_public(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / '.github/workflows/live-batch-hybrid.yml').read_text()
        for required in ['workflow_dispatch:', 'if: ${{ false }}',
                         'environment: m0-trial-submit', 'group: live-emulator-e2e', 'cancel-in-progress: false',
                         'persist-credentials: false', 'BATCH_PREPARATION_ONLY_NO_SUBMISSION']:
            self.assertIn(required, workflow)
        self.assertNotIn('BATCH_BRIDGE_AUTHORIZED', workflow)
        self.assertNotIn('J106_APP_PASSWORD', workflow)
        self.assertNotIn('REPORTER_ID_NUMBER', workflow)
        self.assertNotIn('contents: write', workflow)
        self.assertNotIn('run_hybrid(', workflow)
        self.assertIn('path: /tmp/hybrid-prepared/effective.json.enc', workflow)
        prep = (root / 'scripts/prepare_hybrid_batch.py').read_text()
        self.assertNotIn('live_batch_hybrid', prep)
        self.assertNotIn('live_batch_persistence', prep)
        self.assertNotIn('CreateCase', prep)


    def test_preflight_receives_private_copy_and_cannot_change_approved_batch(self):
        expected = copy.deepcopy(self.m)
        self.ui.preflight = lambda reports: reports[0].update(textSha256='e' * 64)
        run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(expected, self.m)
        self.assertEqual('complete', self.j.state('a'))

    def test_shared_manifest_change_during_preflight_prevents_reservation(self):
        self.ui.preflight = lambda reports: self.m['reports'][0].update(textSha256='e' * 64)
        with self.assertRaisesRegex(InvalidBatch, 'changed during preflight'):
            run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(0, self.j.db.execute('SELECT count(*) FROM reports').fetchone()[0])
        self.assertFalse(any(e[0] in ('create', 'attach') for e in self.events))


    def test_effect_ports_cannot_change_reserved_photo_or_text_binding(self):
        approved = copy.deepcopy(self.m)
        original_create = self.direct.create
        original_attach = self.direct.attach
        observed = []
        def create(report):
            case = original_create(report)
            report['textSha256'] = 'd' * 64
            report['photos'][0]['path'] = 'photos/unapproved.jpg'
            return case
        def attach(case, report, photo):
            observed.append((copy.deepcopy(report), copy.deepcopy(photo)))
            answer = original_attach(case, report, photo)
            report['photos'].clear(); photo['sha256'] = 'e' * 64
            case['WebCaseIdInCRM'] = 'mutated'
            return answer
        self.direct.create, self.direct.attach = create, attach
        run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertEqual(approved, self.m)
        self.assertEqual(approved['reports'][1], observed[0][0])
        self.assertEqual(approved['reports'][1]['photos'][0], observed[0][1])
        self.assertEqual('complete', self.j.state('b'))

    def test_two_photos_keep_original_case_despite_each_port_mutation(self):
        self.m['reports'][1]['photos'].append(dict(sha256='d'*64,path='photos/second.jpg'))
        create, record = self.direct.create, self.j.record_case
        retained, cases = [], []
        def returning(report):
            case = create(report)
            retained.append(case)
            return case
        def recording(rid, case):
            record(rid, case)
            case['WebCaseIdInCRM'] = 'journal-mutated'
        def attaching(case, report, photo):
            cases.append(case['WebCaseIdInCRM'])
            case['WebCaseIdInCRM'] = 'attach-mutated'
            retained[-1]['WebCaseIdInCRM'] = 'retained-result-mutated'
            return True
        self.direct.create, self.direct.attach, self.j.record_case = returning, attaching, recording
        run_hybrid(self.j,self.m,['a'],self.direct,self.ui)
        self.assertEqual(['synthetic-b','synthetic-b'],cases)
        self.assertEqual('complete',self.j.state('b'))

    def test_journal_receives_only_a_copy_of_the_frozen_effect_plan(self):
        reserve = self.j.reserve
        def mutating_reserve(manifest):
            reserve(manifest)
            manifest['reports'][1]['textSha256'] = 'd' * 64
            manifest['reports'][1]['photos'].clear()
        self.j.reserve = mutating_reserve
        run_hybrid(self.j, self.m, ['a'], self.direct, self.ui)
        self.assertIn(('attach', 'direct'), self.events)
        self.assertEqual('complete', self.j.state('b'))


if __name__ == '__main__': unittest.main()
