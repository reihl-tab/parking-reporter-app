"""Bounded flat encrypted-batch inner ZIP, data only, no author-supplied paths."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

from approved_case_batch import LIMIT, prepare
from live_batch_input import need, no_duplicates

MAX_BYTES = 100 * 1024 * 1024
MAX_EXPANDED = 200 * 1024 * 1024


def validate(path):
    need(path.stat().st_size <= MAX_BYTES, 'batch ZIP size refused')
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        need(4 <= len(entries) <= 1 + LIMIT * 3, 'batch ZIP count refused')
        names = [e.filename for e in entries]
        need(len(names) == len(set(names)), 'batch ZIP duplicates refused')
        total = 0
        for entry in entries:
            total += entry.file_size
            need(not entry.is_dir() and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                 and not entry.flag_bits & 1 and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and 0 < entry.file_size <= 25 * 1024 * 1024 and total <= MAX_EXPANDED,
                 'batch ZIP entry refused')
        need('manifest.json' in names and archive.getinfo('manifest.json').file_size <= 65536,
             'batch manifest refused')
        try:
            manifest = json.loads(archive.read('manifest.json'), object_pairs_hook=no_duplicates,
                                  parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        except (ValueError, UnicodeError, RecursionError):
            need(False, 'batch manifest JSON refused')
        need(isinstance(manifest, dict) and set(manifest) == {'schemaVersion', 'cases'} and
             type(manifest['schemaVersion']) is int and manifest['schemaVersion'] == 1 and
             isinstance(manifest['cases'], list) and 1 <= len(manifest['cases']) <= LIMIT,
             'batch manifest schema refused')
        expected = {'manifest.json'}
        for i in range(len(manifest['cases'])):
            expected.update(f'cases/{i:03d}/' + name for name in ('trial.json', 'original.jpg', 'photos/approved.jpg'))
        need(set(names) == expected, 'batch ZIP inventory refused')
        cases, photos, photo_oids = [], [], {}
        for i, pin in enumerate(manifest['cases']):
            need(isinstance(pin, dict) and set(pin) == {'trialSha256', 'originalSha256', 'outgoingSha256'},
                 'batch case pin refused')
            parts = {}
            for name, key, limit in [('trial.json', 'trialSha256', 65536),
                                     ('original.jpg', 'originalSha256', 25 * 1024 * 1024),
                                     ('photos/approved.jpg', 'outgoingSha256', 1100000)]:
                member = f'cases/{i:03d}/{name}'
                need(archive.getinfo(member).file_size <= limit, 'batch case size refused')
                parts[name] = archive.read(member)
                need(hashlib.sha256(parts[name]).hexdigest() == pin[key], 'batch case bytes refused')
                if name != 'trial.json':
                    value = parts[name]
                    photo_oids[pin[key]] = hashlib.sha1(b'blob '+str(len(value)).encode()+b'\x00'+value).hexdigest()
            raw = parts['trial.json']
            parsed = prepare([dict(trial=raw, jsonSha256=pin['trialSha256'])])[0]
            need(parsed['originalSha256'] == pin['originalSha256'] and
                 parsed['outgoingSha256'] == pin['outgoingSha256'], 'batch case identity refused')
            photo = parts['photos/approved.jpg']
            need(photo.startswith(b'\xff\xd8'), 'batch outgoing JPEG refused')
            cases.append(dict(trial=raw, jsonSha256=pin['trialSha256']))
            photos.append(photo)
        trials = prepare(cases)  # Whole-batch duplicate/cross-identity checks.
        return cases, trials, photos, photo_oids


def stage_photos(root, trials, photos):
    """Only validated IDs become local directory names. Never extract ZIP paths."""
    need(len(trials) == len(photos) and 1 <= len(trials) <= LIMIT, 'batch photo inventory refused')
    need(root.is_dir() and not root.is_symlink() and root.resolve() == root.absolute() and
         not root.stat().st_mode & 0o077, 'private batch staging required')
    # Validate the entire staging inventory before the first file effect.
    from live_batch_input import identifier, digest
    ids = set()
    for trial, photo in zip(trials, photos):
        need(isinstance(trial, dict) and isinstance(trial.get('report'), dict), 'staged report refused')
        report = trial['report']
        identifier(report.get('reportId'))
        need(report['reportId'] not in ids, 'duplicate staged report')
        ids.add(report['reportId'])
        digest(trial.get('outgoingSha256'))
        need(isinstance(photo, bytes) and len(photo) <= 1100000 and
             hashlib.sha256(photo).hexdigest() == trial['outgoingSha256'], 'staged photo changed')
        need(report.get('photos') == [{'path': 'photos/approved.jpg', 'sha256': trial['outgoingSha256']}],
             'staged photo binding refused')
    for trial, photo in zip(trials, photos):
        report = trial['report']
        parent = root / 'reports' / report['reportId'] / 'photos'
        # IDs came from prepare; still reject symlink ancestry before any write.
        need(all(not p.is_symlink() for p in (parent, *parent.parents)), 'batch staging link refused')
        parent.mkdir(mode=0o700, parents=True, exist_ok=False)
        fd = os.open(parent / 'approved.jpg', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(photo); stream.flush(); os.fsync(stream.fileno())
