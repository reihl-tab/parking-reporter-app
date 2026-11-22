"""Synthetic approved-data tests. Never load credentials or call a municipality."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import approved_report as a


def fixture(count=2, category='7654321'):
    originals = [b'\xff\xd8original-' + str(i).encode() for i in range(count)]
    photos = [b'\xff\xd8outgoing-' + str(i).encode() for i in range(count)]
    hashed = lambda data: hashlib.sha256(data).hexdigest()
    report = dict(reportId='synthetic-case', text='Synthetic approved wording.', subjectCode=category,
        streetCode='', streetName='', houseNumber='', locationDescription='Synthetic opposite-side location',
        coordinateX=220000, coordinateY=630000,
        photos=[dict(path=f'photos/approved-{i+1}.jpg', sha256=hashed(p)) for i, p in enumerate(photos)])
    manifest = dict(schemaVersion=1, report=report,
        originals=[dict(path=f'originals/photo-{i+1}.jpg', sha256=hashed(p)) for i, p in enumerate(originals)])
    raw = json.dumps(manifest).encode()
    pin = dict(trialSha256=hashed(raw), originalSha256=hashed(originals[0]), outgoingSha256=hashed(photos[0]))
    entries = {'trial.json': raw}
    entries.update({item['path']: data for item, data in zip(manifest['originals'], originals)})
    entries.update({item['path']: data for item, data in zip(report['photos'], photos)})
    return manifest, pin, entries


class Ports:
    def __init__(self, fail_save=0, fail_attach=0, fail_create=False, fail_guard=0):
        self.events = []; self.saved = {}; self.saves = 0; self.attachments = 0; self.guards = 0
        self.fail_save, self.fail_attach, self.fail_create, self.fail_guard = fail_save, fail_attach, fail_create, fail_guard

    def claim(self, identity):
        outer = self
        class Claim:
            def save(self, record):
                outer.saves += 1
                outer.saved.setdefault(identity, []).append(copy.deepcopy(record))
                outer.events.append(('save', identity, record['state']))
                if outer.saves == outer.fail_save:
                    raise ValueError('synthetic persistence response lost')
        return Claim()

    def guard(self):
        self.guards += 1
        if self.guards == self.fail_guard:
            raise ValueError('synthetic guard refusal')

    def preflight(self, reports):
        self.events.append(('preflight',))
        reports[0]['text'] = 'Port mutation must not reach approved data'

    def create(self, report):
        self.events.append(('create', copy.deepcopy(report)))
        assert report['text'] == 'Synthetic approved wording.'
        if self.fail_create:
            raise ValueError('synthetic create response lost')
        return dict(CaseIdInCRM='00000000-0000-0000-0000-000000000000', WebCaseIdInCRM='synthetic-web')

    def attach(self, case, report, photo):
        self.attachments += 1
        self.events.append(('attach', photo['path']))
        latest = [rows[-1] for rows in list(self.saved.values())[:1]]
        assert all(r['state'] == 'attaching' and r['case'] == case for r in latest)
        index = self.attachments - 1
        assert all(r['photos'][index]['state'] == 'attaching' for r in latest)
        if self.attachments == self.fail_attach:
            raise ValueError('synthetic AddFile response lost')
        return True


class ApprovedReportTests(unittest.TestCase):
    def test_arbitrary_category_is_data_and_both_photos_bind(self):
        for category in ['1280', '1145', '7654321', '987654321012']:
            manifest, pin, entries = fixture(category=category)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'input.zip'
                with zipfile.ZipFile(path, 'w') as archive:
                    for name, data in entries.items(): archive.writestr(name, data)
                actual, photos = a.validate_package(path, pin)
                self.assertEqual(actual, manifest)
                self.assertEqual(len(photos), 2)
                self.assertEqual(actual['report']['subjectCode'], category)

    def test_no_fixed_one_or_two_photo_cap(self):
        manifest, _, _ = fixture(count=4)
        ports = Ports()
        result = a.execute(manifest, ports.claim, ports, ports.guard, 'synthetic-run')
        self.assertEqual(result['state'], 'complete')
        self.assertEqual(ports.attachments, 4)
        self.assertEqual(len(ports.saved), 4)

    def test_package_tampering_extra_duplicate_traversal_and_pin_changes_refuse(self):
        manifest, pin, entries = fixture()
        alterations = [dict(entries, **{'photos/approved-2.jpg': b'\xff\xd8changed'}),
                       dict(entries, **{'../outside': b'not permitted'}),
                       {k:v for k,v in entries.items() if k != 'originals/photo-2.jpg'}]
        for modified in alterations:
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/'bad.zip'
                with zipfile.ZipFile(path,'w') as archive:
                    for name,data in modified.items(): archive.writestr(name,data)
                with self.assertRaises(ValueError): a.validate_package(path,pin)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bound.zip'
            with zipfile.ZipFile(path,'w') as archive:
                for name,data in entries.items():archive.writestr(name,data)
            for key in pin:
                with self.assertRaises(ValueError):a.validate_package(path,dict(pin,**{key:'f'*64}))

    def test_invalid_structures_refuse_without_category_inference(self):
        report = fixture()[0]['report']
        for change in [dict(subjectCode=''),dict(subjectCode='12x'),dict(subjectCode=1280),
                       dict(coordinateX=True),dict(coordinateX=220000.5),dict(text=' '),
                       dict(locationDescription=''),dict(photos=[]),dict(unapprovedExtra='value')]:
            with self.assertRaises(ValueError):a.validate_report(dict(report,**change))
        changed=copy.deepcopy(report);changed['photos'][1]['sha256']=changed['photos'][0]['sha256']
        with self.assertRaises(ValueError):a.validate_report(changed)

    def test_all_originals_reserved_and_creating_acknowledged_before_create(self):
        manifest,_,_=fixture();ports=Ports()
        result=a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
        create=next(i for i,e in enumerate(ports.events)if e[0]=='create')
        self.assertEqual([e[2]for e in ports.events[:create]if e[0]=='save'],['reserved','reserved','creating'])
        self.assertTrue(result['photosAttached'])
        self.assertTrue(all(p['state']=='attached'for p in result['photos']))
        self.assertEqual(len([e for e in ports.events if e[0]=='create']),1)
        self.assertEqual(len(ports.saved),2)
        self.assertTrue(all(r[-1]['state']=='complete'for r in ports.saved.values()))

    def test_write_count_is_linear_in_photo_count(self):
        counts=[]
        for n in [1,2,5,10,20]:
            manifest,_,_=fixture(n);ports=Ports()
            a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
            counts.append(ports.saves)
            self.assertLessEqual(ports.saves,4*n+3)
        self.assertEqual(counts[0],6)

    def test_create_uncertainty_never_attaches_or_repeats_create(self):
        manifest,_,_=fixture();ports=Ports(fail_create=True)
        with self.assertRaises(ValueError):a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
        self.assertEqual(ports.attachments,0)
        self.assertEqual(len([e for e in ports.events if e[0]=='create']),1)
        self.assertEqual(list(ports.saved.values())[0][-1]['state'],'creating')
        self.assertTrue(all(rows[-1]['state']=='reserved'for rows in list(ports.saved.values())[1:]))

    def test_each_partial_attachment_preserves_receipt_and_its_inflight_marker(self):
        for failed in [1,2]:
            manifest,_,_=fixture();ports=Ports(fail_attach=failed)
            with self.assertRaises(ValueError):a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
            self.assertEqual(ports.attachments,failed)
            for rows in list(ports.saved.values())[:1]:
                self.assertEqual(rows[-1]['state'],'attaching')
                self.assertTrue(rows[-1]['municipalCreateAccepted'])
                self.assertEqual(rows[-1]['photos'][failed-1]['state'],'attaching')
                self.assertFalse(rows[-1]['photosAttached'])
                if failed==2:self.assertEqual(rows[-1]['photos'][0]['state'],'attached')

    def test_persistence_failure_stops_at_every_ack_boundary(self):
        manifest,_,_=fixture();success=Ports();a.execute(manifest,success.claim,success,success.guard,'synthetic-run')
        for failed in range(1,success.saves):  # last save is secondary finalization, reported not raised
            ports=Ports(fail_save=failed)
            with self.assertRaises(ValueError):a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
            self.assertEqual(ports.saves,failed)
            self.assertLessEqual(len([e for e in ports.events if e[0]=='create']),1)
            attached=[e[1]for e in ports.events if e[0]=='attach']
            self.assertEqual(len(attached),len(set(attached)))
            if failed<=3:self.assertFalse(any(e[0]in['create','attach']for e in ports.events))

    def test_secondary_finalization_failure_is_reported_after_complete_primary(self):
        manifest,_,_=fixture();success=Ports();a.execute(manifest,success.claim,success,success.guard,'synthetic-run')
        ports=Ports(fail_save=success.saves)
        result=a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
        self.assertEqual(result['secondaryFinalizationFailed'],[1])
        self.assertEqual(list(ports.saved.values())[0][-1]['state'],'complete')

    def test_source_or_route_guard_failure_never_continues_effects(self):
        manifest,_,_=fixture()
        for failed,expected_create,expected_attach in [(1,0,0),(2,0,0),(3,1,0),(4,1,1)]:
            ports=Ports(fail_guard=failed)
            with self.assertRaises(ValueError):a.execute(manifest,ports.claim,ports,ports.guard,'synthetic-run')
            self.assertEqual(len([e for e in ports.events if e[0]=='create']),expected_create)
            self.assertEqual(ports.attachments,expected_attach)


if __name__=='__main__':unittest.main()
