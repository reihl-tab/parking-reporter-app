"""Synthetic ZIP fixtures only, no network or real reports."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from test_approved_case_batch import cases, pack
from approved_batch_package import validate, stage_photos


def entries(n=3):
    pins, data = [], {}
    for i, item in enumerate(cases(n)):
        trial = json.loads(item['trial']); original = ('synthetic original'+str(i)).encode()
        photo = b'\xff\xd8synthetic JPEG'+str(i).encode()
        trial['originalSha256'] = hashlib.sha256(original).hexdigest()
        trial['outgoingSha256'] = hashlib.sha256(photo).hexdigest()
        trial['report']['photos'][0]['sha256'] = trial['outgoingSha256']
        raw = pack(trial)['trial']
        pins.append(dict(trialSha256=hashlib.sha256(raw).hexdigest(),
                         originalSha256=trial['originalSha256'], outgoingSha256=trial['outgoingSha256']))
        for name, value in [('trial.json', raw), ('original.jpg', original), ('photos/approved.jpg', photo)]:
            data[f'cases/{i:03d}/{name}'] = value
    data['manifest.json'] = json.dumps(dict(schemaVersion=1, cases=pins)).encode()
    return data


class PackageTest(unittest.TestCase):
    def package(self, root, data):
        p = root / 'input.zip'
        with zipfile.ZipFile(p, 'w') as z:
            for k,v in data.items(): z.writestr(k,v)
        return p

    def test_three_cases_flat_inventory_and_private_per_case_stage(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); c,t,p,oids = validate(self.package(root,entries()))
            self.assertEqual(len(c), 3)
            for i,trial in enumerate(t):
                original=('synthetic original'+str(i)).encode()
                for value,key in ((original,'originalSha256'),(p[i],'outgoingSha256')):
                    self.assertEqual(oids[trial[key]],hashlib.sha1(b'blob '+str(len(value)).encode()+b'\x00'+value).hexdigest())
            target=root/'private';target.mkdir(mode=0o700)
            stage_photos(target,t,p)
            for trial,photo in zip(t,p):
                f=target/'reports'/trial['report']['reportId']/'photos'/'approved.jpg'
                self.assertEqual(f.read_bytes(),photo);self.assertEqual(f.stat().st_mode&0o077,0)

    def test_extra_path_traversal_missing_file_and_changed_bytes_refused(self):
        for change in ('extra','traversal','missing','corrupt'):
            with tempfile.TemporaryDirectory() as d:
                value=entries()
                if change=='extra':value['extra.txt']=b'x'
                if change=='traversal':value['../escape']=b'x'
                if change=='missing':value.pop('cases/002/original.jpg')
                if change=='corrupt':value['cases/002/original.jpg']=b'changed'
                with self.assertRaises(ValueError):validate(self.package(Path(d),value))

    def test_duplicate_manifest_keys_and_nonfinite_refused(self):
        for manifest in (b'{"schemaVersion":1,"schemaVersion":1,"cases":[]}',b'{"schemaVersion":NaN,"cases":[]}'):
            with tempfile.TemporaryDirectory() as d:
                value=entries();value['manifest.json']=manifest
                with self.assertRaises(ValueError):validate(self.package(Path(d),value))

    def test_duplicate_zip_name_symlink_and_directory_refused(self):
        for bad in ('duplicate','symlink','directory'):
            with tempfile.TemporaryDirectory() as d:
                p=self.package(Path(d),entries())
                with zipfile.ZipFile(p,'a') as z:
                    if bad=='duplicate':z.writestr('manifest.json',b'{}')
                    else:
                        info=zipfile.ZipInfo('link' if bad=='symlink' else 'dir/')
                        if bad=='symlink':info.external_attr=(0o120777<<16)
                        z.writestr(info,b'x')
                with self.assertRaises(ValueError):validate(p)

    def test_changed_staging_photo_or_symlink_ancestry_never_write(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);_,t,p,oids=validate(self.package(root,entries()))
            target=root/'private';target.mkdir(mode=0o700)
            (target/'reports').symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError):stage_photos(target,t,p)
            (target/'reports').unlink();p[-1]=b'changed'
            with self.assertRaises(ValueError):stage_photos(target,t,p)


    def test_last_bad_photo_or_report_identity_refuses_before_first_staged_file(self):
        import copy
        for mutation in ('photo', 'traversal', 'duplicate', 'binding'):
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                _, trials, photos, _ = validate(self.package(root, entries()))
                target = root / 'private'; target.mkdir(mode=0o700)
                if mutation == 'photo': photos[-1] = b'changed'
                if mutation == 'traversal': trials[-1]['report']['reportId'] = '../escape'
                if mutation == 'duplicate': trials[-1]['report']['reportId'] = trials[0]['report']['reportId']
                if mutation == 'binding': trials[-1]['report']['photos'][0]['sha256'] = '0' * 64
                with self.assertRaises(ValueError): stage_photos(target, trials, photos)
                self.assertEqual([], list(target.iterdir()))


if __name__=='__main__': unittest.main()
