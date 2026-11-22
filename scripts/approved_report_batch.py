"""One-run batch of general approved reports: any known numeric category, one or more photos each.

Every case stays a separate municipal case with its own approved wording, photos, original
claims and receipt. Nothing here merges cases, infers a category or retries. All preflight and
ALL original reservations of ALL cases precede the first municipal write. Any uncertainty stops
the whole batch and keeps every hold; completed receipts are preserved by the caller.
No CLI, credentials, network or live activation lives in this module.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile

from approved_report import (MAX_JSON, canonical, check_archive, normalize, perform, reserve,
                             validate_case)
from live_batch_input import need, no_duplicates

LIMIT = 20
MAX_BATCH = 200 * 1024 * 1024
SAFE_ID = re.compile(r'[A-Za-z0-9_-]{1,80}\Z')
HEX = re.compile(r'[0-9a-f]{64}\Z')
CASE_NAME = re.compile(r'cases/([0-9]{3})/')


def check_batch(manifests):
    """Whole-batch identity rules over already validated single-case manifests."""
    need(isinstance(manifests, list) and 1 <= len(manifests) <= LIMIT, 'batch size refused')
    ids, hashes = set(), set()
    for manifest in manifests:
        report = manifest['report']
        need(isinstance(report['reportId'], str) and SAFE_ID.fullmatch(report['reportId']) and
             report['reportId'] not in ids, 'batch report identity refused')
        ids.add(report['reportId'])
        for sha in [o['sha256'] for o in manifest['originals']] + [p['sha256'] for p in report['photos']]:
            # Deliberately stricter than the single route: one set covers originals AND outgoing
            # photos, so a case whose own original bytes equal its outgoing JPEG is refused too,
            # not only cross-case repeats. Fails closed; single-route admission is unchanged.
            need(sha not in hashes, 'repeated batch photo refused')
            hashes.add(sha)


def validate_batch_package(path):
    """Return (manifests, outgoing_by_case, pseudo_trials, object_ids). Never extracts ZIP paths."""
    path = Path(path)
    need(0 < path.stat().st_size <= MAX_BATCH, 'batch package size invalid')
    with zipfile.ZipFile(path) as archive:
        indexes = check_archive(archive, MAX_BATCH)
        need('manifest.json' in indexes and indexes['manifest.json'].file_size <= MAX_JSON,
             'batch manifest missing or too large')
        try:
            head = json.loads(archive.read('manifest.json'), object_pairs_hook=no_duplicates,
                              parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        except (ValueError, UnicodeError, RecursionError):
            need(False, 'batch manifest JSON refused')
        need(isinstance(head, dict) and set(head) == {'schemaVersion', 'cases'} and
             type(head['schemaVersion']) is int and head['schemaVersion'] == 1 and
             isinstance(head['cases'], list) and 1 <= len(head['cases']) <= LIMIT, 'batch manifest schema refused')
        count = len(head['cases'])
        for name in indexes:
            need(name == 'manifest.json' or (CASE_NAME.match(name) and int(CASE_NAME.match(name).group(1)) < count),
                 'unexpected batch package content')
        manifests, outgoing, object_ids = [], [], {}
        for i, pin in enumerate(head['cases']):
            need(isinstance(pin, dict) and set(pin) == {'trialSha256', 'originalSha256', 'outgoingSha256'} and
                 all(isinstance(v, str) and HEX.fullmatch(v) for v in pin.values()), 'batch case pin refused')
            manifest, photos = validate_case(archive, indexes, pin, f'cases/{i:03d}/', object_ids)
            manifests.append(manifest); outgoing.append(photos)
    check_batch(manifests)
    return manifests, outgoing, history_trials(manifests), object_ids


def history_trials(manifests):
    """Per-photo identity pairs in the shape the read-only history check already understands."""
    return [dict(originalSha256=o['sha256'], outgoingSha256=p['sha256'], report=dict(text=m['report']['text']))
            for m in manifests for o, p in zip(m['originals'], m['report']['photos'])]


def stage_photos(root, manifests, outgoing):
    """Only validated IDs and fixed names become local paths: root/reports/<id>/photos/approved-N.jpg."""
    root = Path(root)
    need(len(manifests) == len(outgoing) and 1 <= len(manifests) <= LIMIT, 'batch photo inventory refused')
    need(root.is_dir() and not root.is_symlink() and root.resolve() == root.absolute() and
         not root.stat().st_mode & 0o077, 'private batch staging required')
    check_batch(manifests)
    for manifest, photos in zip(manifests, outgoing):
        need(set(photos) == {p['path'] for p in manifest['report']['photos']}, 'staged photo inventory refused')
        for photo in manifest['report']['photos']:
            need(hashlib.sha256(photos[photo['path']]).hexdigest() == photo['sha256'], 'staged photo changed')
    for manifest, photos in zip(manifests, outgoing):
        base = root / 'reports' / manifest['report']['reportId']
        need(all(not q.is_symlink() for q in (base, *base.parents)), 'batch staging link refused')
        (base / 'photos').mkdir(mode=0o700, parents=True, exist_ok=False)
        for name, data in photos.items():
            fd = os.open(base / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())


def run_batch(manifests, *, api, claim_factory, reconcile, guard, run_id, results):
    """Sequential effects after whole-batch preflight and reservation.

    `results` is filled in place with each COMPLETED case record so the caller can persist partial
    outcomes even when this raises. Any failure or uncertainty stops everything: no resume, release,
    retry, replacement case or later case. The primary claim of each case holds its exact receipt.
    """
    need(isinstance(run_id, str) and 0 < len(run_id) <= 100 and results == [], 'batch run identity refused')
    states_in, frozen_each = [], []
    for manifest in manifests:
        normalized, frozen = normalize(manifest)
        states_in.append(normalized); frozen_each.append(frozen)
    check_batch(states_in)
    expected = canonical(states_in)

    def check():
        need(canonical(states_in) == expected, 'batch mutated after validation')
        guard()
        need(canonical(states_in) == expected, 'batch mutated during guard')

    check()
    reconcile(copy.deepcopy(history_trials(states_in)))  # Read-only history and claim check.
    check()
    api.preflight([copy.deepcopy(m['report']) for m in states_in])  # All prepare, one login.
    check()
    states = []
    for manifest, frozen in zip(states_in, frozen_each):
        states.append(reserve(manifest, frozen, claim_factory, run_id))
        check()
    for state in states:
        results.append(perform(state, api, check))
    return results
