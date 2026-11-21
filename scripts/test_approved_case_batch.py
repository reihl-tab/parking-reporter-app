"""Synthetic only. Never opens an account, subprocess, VPN or municipal route."""
import copy
import hashlib
import json
import unittest
from approved_case_batch import prepare, run


def cases(n=3):
    result = []
    for i in range(n):
        photo = hashlib.sha256(('photo'+str(i)).encode()).hexdigest()
        trial = dict(originalSha256=hashlib.sha256(('original'+str(i)).encode()).hexdigest(),
                     outgoingSha256=photo, report=dict(reportId='synthetic-'+str(i),
                     plate='1234567', text='synthetic1234567 '+str(i), subjectCode='1145',
                     streetCode='1', streetName='synthetic', houseNumber='8',
                     coordinateX=220000, coordinateY=630000,
                     photos=[dict(path='photos/approved.jpg', sha256=photo)]))
        result.append(pack(trial))
    return result


def pack(trial):
    raw = json.dumps(trial, ensure_ascii=False).encode()
    return dict(trial=raw, jsonSha256=hashlib.sha256(raw).hexdigest())


class Harness:
    def __init__(self, failure=None):
        self.events, self.claims, self.records = [], {}, {}
        self.failure = failure
        self.create_count = 0

    def claim(self, identity):
        h = self
        if identity in self.claims:
            raise ValueError('existing durable original')
        self.claims[identity] = True
        class Claim:
            def save(self, row):
                rid, state = row['report']['reportId'], row['state']
                h.events.append((rid, state))
                if h.failure == (rid, state):
                    raise ValueError('uncertain durable save')
                h.records[identity] = copy.deepcopy(row)
        return Claim()

    def reconcile(self, trials):
        self.events.append('reconcile')
        if self.failure == 'reconcile':
            raise ValueError('historical alias')

    def guard(self):
        self.events.append('guard')
        if self.failure == 'guard':
            raise ValueError('expired or fenced')

    def preflight(self, reports):
        self.events.append(('preflight', len(reports)))
        if self.failure == 'preflight':
            raise ValueError('last image/category invalid')

    def create(self, report):
        self.create_count += 1
        self.events.append(('create', report['reportId']))
        if self.failure == ('create', self.create_count):
            raise ValueError('unknown create')
        return dict(CaseIdInCRM='00000000-0000-0000-0000-000000000000',
                    WebCaseIdInCRM='synthetic-web-'+report['reportId'], CaseNumberInCRM=None)

    def attach(self, case, report, photo):
        assert case['WebCaseIdInCRM'] == 'synthetic-web-'+report['reportId']
        assert photo['sha256'] == report['photos'][0]['sha256']
        self.events.append(('attach', report['reportId']))
        if self.failure == ('attach', report['reportId']):
            raise ValueError('unknown attachment')
        return True

    def run(self, value=None):
        return run(cases() if value is None else value, api=self,
                   claim_factory=self.claim, reconcile=self.reconcile,
                   guard=self.guard, run_id='synthetic-run')


class BatchTest(unittest.TestCase):
    def test_three_cases_one_preflight_all_held_before_first_create(self):
        h = Harness(); result = h.run()
        self.assertEqual(len(result), 3)
        self.assertEqual(sum(e == ('preflight', 3) for e in h.events), 1)
        first = h.events.index(('create', 'synthetic-0'))
        for i in range(3):
            self.assertLess(h.events.index(('synthetic-'+str(i), 'reserved')), first)
        self.assertEqual([e for e in h.events if isinstance(e, tuple) and e[0] in {'create', 'attach'}],
                         [(op, 'synthetic-'+str(i)) for i in range(3) for op in ('create', 'attach')])
        self.assertTrue(all(r['state'] == 'complete' and r['noReplay'] and r['photoAttached'] for r in result))

    def test_limit_twenty_completes_in_one_preflight(self):
        h = Harness(); self.assertEqual(len(h.run(cases(20))), 20)
        self.assertEqual(h.events.count(('preflight', 20)), 1)

    def test_false_attach_and_invalid_receipt_stop_batch(self):
        class FalseAttach(Harness):
            def attach(self, *args): return False
        class InvalidReceipt(Harness):
            def create(self, report):
                super().create(report)
                return dict(CaseIdInCRM='', WebCaseIdInCRM='', CaseNumberInCRM=None)
        for cls in (FalseAttach, InvalidReceipt):
            h = cls()
            with self.assertRaises(ValueError): h.run()
            self.assertEqual(h.create_count, 1)

    def test_last_preflight_failure_creates_no_claim_or_write(self):
        h = Harness('preflight')
        with self.assertRaises(ValueError): h.run()
        self.assertEqual(h.create_count, 0); self.assertFalse(h.claims)

    def test_history_or_guard_failure_has_no_side_effect(self):
        for failure in ('guard', 'reconcile'):
            h = Harness(failure)
            with self.assertRaises(ValueError): h.run()
            self.assertFalse(h.claims); self.assertEqual(h.create_count, 0)

    def test_last_reservation_failure_retains_holds_no_city_write(self):
        h = Harness(('synthetic-2', 'reserved'))
        with self.assertRaises(ValueError): h.run()
        self.assertEqual(h.create_count, 0); self.assertEqual(len(h.claims), 3)

    def test_existing_original_blocks_entire_batch_without_writing(self):
        h = Harness(); h.claims[prepare(cases())[2]['originalSha256']] = True
        with self.assertRaises(ValueError): h.run()
        self.assertEqual(h.create_count, 0)

    def test_second_create_uncertain_stops_keeps_first_complete_and_last_reserved(self):
        h = Harness(('create', 2))
        with self.assertRaises(ValueError): h.run()
        self.assertEqual([r['state'] for r in h.records.values()], ['complete', 'creating', 'reserved'])
        self.assertEqual(h.create_count, 2)
        with self.assertRaises(ValueError): h.run()
        self.assertEqual(h.create_count, 2)  # Replay never gets a new city create.

    def test_attachment_uncertainty_preserves_accepted_zero_crm_web_receipt(self):
        h = Harness(('attach', 'synthetic-1'))
        with self.assertRaises(ValueError): h.run()
        rows = list(h.records.values())
        self.assertEqual([r['state'] for r in rows], ['complete', 'attaching', 'reserved'])
        self.assertTrue(rows[1]['municipalCreateAccepted']); self.assertTrue(rows[1]['noReplay'])
        self.assertFalse(rows[1]['photoAttached']); self.assertIn('WebCaseIdInCRM', rows[1]['case'])

    def test_post_create_save_failure_no_attach_or_next_case(self):
        h = Harness(('synthetic-1', 'created'))
        with self.assertRaises(ValueError): h.run()
        self.assertEqual(h.create_count, 2)
        self.assertNotIn(('attach', 'synthetic-1'), h.events)

    def test_creating_save_failure_prevents_that_create(self):
        h = Harness(('synthetic-1', 'creating'))
        with self.assertRaises(ValueError): h.run()
        self.assertEqual(h.create_count, 1)

    def test_input_bytes_pin_duplicate_json_and_inventory_refused(self):
        for raw in (b'{}', b'{"x":1,"x":2}', b'[]', b'{"x":NaN}', b'\xff'):
            with self.assertRaises(ValueError): prepare([dict(trial=raw, jsonSha256=hashlib.sha256(raw).hexdigest())])
        value = cases(); value[0]['jsonSha256'] = 'a'*64
        with self.assertRaises(ValueError): prepare(value)
        for value in ([], cases(21), None):
            with self.assertRaises(ValueError): prepare(value)

    def test_duplicate_identity_text_report_or_cross_hash_refused(self):
        original = cases()
        for change in ('identity', 'text', 'report', 'cross'):
            v = copy.deepcopy(original); a,b = [json.loads(e['trial']) for e in v[:2]]
            if change == 'identity': b['originalSha256'] = a['originalSha256']
            if change == 'text': b['report']['text'] = a['report']['text']
            if change == 'report': b['report']['reportId'] = a['report']['reportId']
            if change == 'cross': b['originalSha256'] = a['outgoingSha256']
            v[1] = pack(b)
            with self.assertRaises(ValueError): prepare(v)

    def test_mixed_or_unproven_category_and_schema_refused(self):
        for field,value in [('subjectCode','1068'), ('subjectCode','1015'), ('plate',None),
                            ('coordinateX',True), ('coordinateY',630000.9), ('photos',[]),
                            ('houseNumber',''), ('text','without plate')]:
            v = cases(); trial = json.loads(v[0]['trial']); trial['report'][field]=value; v[0]=pack(trial)
            with self.assertRaises(ValueError): prepare(v)

    def test_production_claim_conflict_at_first_save_keeps_prior_holds(self):
        from supervised_api_trial import PrivateTrialClaim
        from unittest.mock import patch
        import io
        import urllib.error
        h = Harness()
        acknowledged = []
        class Opener:
            def open(self, request, timeout):
                if acknowledged:
                    raise urllib.error.HTTPError(request.full_url, 409, 'synthetic conflict', {}, None)
                # This is the real claim save and blob acknowledgement algorithm.
                blob = b'synthetic encrypted record'
                sha = hashlib.sha1(b'blob ' + str(len(blob)).encode() + b'\x00' + blob).hexdigest()
                acknowledged.append(json.loads(request.data))
                return io.BytesIO(json.dumps({'content': {'sha': sha}}).encode())
        objects = []
        def factory(identity):
            claim = PrivateTrialClaim(identity, 'synthetic-token', b'x'*32, Opener())
            objects.append(claim)
            return claim
        with patch('supervised_api_trial.encrypt_record', return_value=b'synthetic encrypted record'):
            with self.assertRaises(ValueError):
                run(cases(), api=h, claim_factory=factory, reconcile=h.reconcile,
                    guard=h.guard, run_id='synthetic-run')
        self.assertEqual(h.create_count, 0)
        self.assertEqual(len(objects), 2)
        self.assertIsNotNone(objects[0].revision)
        self.assertTrue(objects[1].poisoned)
        self.assertNotIn('sha', acknowledged[0])

    def test_claim_boundary_report_mutation_refuses_before_create(self):
        h = Harness()
        class Claim:
            def save(self, record):
                if record['state'] == 'creating': record['report']['text'] = 'changed at claim boundary'
        with self.assertRaisesRegex(ValueError, 'reserved report mutated'):
            run(cases(), api=h, claim_factory=lambda _: Claim(), reconcile=h.reconcile,
                guard=h.guard, run_id='synthetic-run')
        self.assertEqual(h.create_count, 0)

    def test_later_distinct_observation_same_plate_and_address_is_not_silently_merged(self):
        # Incident equivalence needs explicit policy, not plate/address alone.
        h = Harness()
        result = h.run()
        self.assertEqual(len(result), 3)
        self.assertEqual(len({r['report']['plate'] for r in result}), 1)
        self.assertEqual(len({r['report']['houseNumber'] for r in result}), 1)

    def test_preflight_mutation_cannot_change_frozen_approved_case(self):
        class Mutating(Harness):
            def preflight(self, reports):
                super().preflight(reports); reports[0]['text'] = 'changed'
        result = Mutating().run()
        self.assertEqual(result[0]['report']['text'], 'synthetic1234567 0')


    def test_lost_writer_fence_at_each_guard_stops_all_later_effects(self):
        baseline = Harness(); baseline.run()
        guard_count = baseline.events.count('guard')
        self.assertGreater(guard_count, 3)
        for stop in range(1, guard_count + 1):
            h = Harness(); seen = [0]; effects_after_loss = []
            def guard():
                h.events.append('guard'); seen[0] += 1
                if seen[0] == stop: raise ValueError('synthetic fence lost')
            h.guard = guard
            with self.assertRaises(ValueError): h.run()
            self.assertEqual(stop, seen[0])
            self.assertEqual('guard', h.events[-1])
            self.assertLessEqual(h.create_count, 3)
        # This proves callback ordering, never an actual external writer fence.


if __name__ == '__main__': unittest.main()
