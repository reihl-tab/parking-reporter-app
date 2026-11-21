"""Inactive one-run controller for validated individual car packages.

No CLI, environment credentials, network transport, trigger or live activation.
The future queue worker supplies exact approved packages, reconciles ALL legacy
and app claims, and provides one exclusive writer guard before this boundary.
"""
import copy
import hashlib
import json
import re

from live_batch_input import need
from supervised_api_trial import digest
from two_car_ci import execute_reserved

LIMIT = 20
HEX = re.compile(r'[0-9a-f]{64}\Z')
REPORT_FIELDS = {'reportId', 'text', 'subjectCode', 'streetCode', 'streetName',
                 'houseNumber', 'coordinateX', 'coordinateY', 'plate', 'photos'}


def prepare(cases):
    """Freeze 1..20 validated single-case trials, bound to their exact JSON bytes.

    Image decode/ZIP verification and owner authority are caller prerequisites,
    not inferred from this schema or an approved-looking field in input data.
    This first slice deliberately permits only established sidewalk topic1145.
    """
    need(isinstance(cases, list) and 1 <= len(cases) <= LIMIT, 'batch size refused')
    frozen, identities, ids, texts = [], set(), set(), set()
    for case in cases:
        need(isinstance(case, dict) and set(case) == {'trial', 'jsonSha256'}, 'batch entry refused')
        raw = case['trial']
        need(isinstance(raw, bytes) and 0 < len(raw) <= 65536, 'case JSON size refused')
        need(isinstance(case['jsonSha256'], str) and HEX.fullmatch(case['jsonSha256']) and
             digest(raw) == case['jsonSha256'], 'case JSON pin refused')
        from live_batch_input import no_duplicates
        try:
            trial = json.loads(raw, object_pairs_hook=no_duplicates,
                               parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        except (ValueError, UnicodeError, RecursionError):
            need(False, 'case JSON refused')
        need(isinstance(trial, dict) and set(trial) == {'report', 'originalSha256', 'outgoingSha256'},
             'case fields refused')
        original, outgoing = trial['originalSha256'], trial['outgoingSha256']
        need(all(isinstance(x, str) and HEX.fullmatch(x) for x in (original, outgoing)), 'case hashes refused')
        current = {original, outgoing}
        need(not identities.intersection(current), 'repeated batch photo refused')
        identities.update(current)
        r = trial['report']
        need(isinstance(r, dict) and set(r) == REPORT_FIELDS, 'report fields refused')
        rid = r['reportId']
        need(isinstance(rid, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,80}', rid) and rid not in ids,
             'batch report identity refused')
        ids.add(rid)
        need(r['subjectCode'] == '1145', 'batch category refused')
        need(isinstance(r['plate'], str) and re.fullmatch(r'[0-9]{7,8}', r['plate']), 'case plate refused')
        need(isinstance(r['text'], str) and 1 <= len(r['text']) <= 10000 and r['plate'] in r['text'],
             'case text refused')
        text_hash = digest(r['text'].encode())
        need(text_hash not in texts, 'repeated batch text refused')
        texts.add(text_hash)
        need(isinstance(r['streetCode'], str) and re.fullmatch('[0-9]{1,8}', r['streetCode']) and
             isinstance(r['streetName'], str) and 0 < len(r['streetName']) <= 200 and
             isinstance(r['houseNumber'], str) and re.fullmatch(r'[0-9]{1,4}[A-Za-zא-ת]?', r['houseNumber']),
             'case address refused')
        need(all(type(r[k]) is int and low <= r[k] <= high for k, low, high in
                 [('coordinateX', 200000, 240000), ('coordinateY', 610000, 650000)]), 'case coordinates refused')
        need(r['photos'] == [{'path': 'photos/approved.jpg', 'sha256': outgoing}], 'case photo binding refused')
        frozen.append(trial)
    return frozen


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False, separators=(',', ':')).encode()).hexdigest()


def run(cases, *, api, claim_factory, reconcile, guard, run_id):
    """All preflight and all durable reservations precede the first city write.

    Each claim uses the existing original-photo namespace. If any record already
    exists or any save is uncertain, stop and retain ALL holds. On create/attach
    ambiguity or post-write persistence failure, stop the entire batch, without
    resume/release/retry or replacement case. Earlier completed receipts remain.
    The adapter must support sequential reports and keep each case/photo bound.
    """
    trials = prepare(cases)
    expected = fingerprint(trials)
    need(isinstance(run_id, str) and 0 < len(run_id) <= 100, 'batch run identity refused')

    def check():
        need(fingerprint(trials) == expected, 'batch mutated after validation')
        guard()
        need(fingerprint(trials) == expected, 'batch mutated during guard')

    check()
    reconcile(copy.deepcopy(trials))  # Verifies live prior claims/legacy history; read-only.
    check()
    api.preflight([copy.deepcopy(t['report']) for t in trials])  # All prepare + one login.
    check()
    reserved = []
    for trial in trials:
        claim = claim_factory(trial['originalSha256'])
        record = dict(schemaVersion=1, originalHash=trial['originalSha256'],
                      outgoingHash=trial['outgoingSha256'], report=copy.deepcopy(trial['report']),
                      runId=run_id, state='reserved')
        claim.save(copy.deepcopy(record))
        check()
        reserved.append((claim, record))
    results = []
    for claim, record in reserved:
        approved = fingerprint(record['report'])

        def write_guard():
            check()
            need(fingerprint(record['report']) == approved, 'reserved report mutated')

        results.append(execute_reserved(record, claim, api, write_guard))
    return results
