"""Inactive fail-closed snapshot adapter prototype, never a submission permission.

Every target-photo occurrence must be correlated to authenticated canonical manifests.
Unrecognized aliases refuse. Caller still verifies both live refs and fences writers.
"""
import hashlib
import json
from pathlib import PurePosixPath
from approved_batch_history import decrypt_claim, PHOTOS, SCOPES, MAX_TOTAL
from audit_legacy_history import Snapshot
from live_batch_input import need, no_duplicates
from issue_claim_history import inspect


def contains(value, wanted):
    if isinstance(value, str): return value in wanted
    if isinstance(value, dict): return any(contains(k,wanted) or contains(v,wanted) for k,v in value.items())
    if isinstance(value, list): return any(contains(v,wanted) for v in value)
    return False


def scan(snapshots, original_sha, outgoing_sha, current_identity, password, *, key_id, seed):
    need(len(snapshots)==2 and all(isinstance(s,Snapshot) for s in snapshots), 'both immutable snapshots required')
    need('ledger.json' in snapshots[1].entries, 'legacy ledger missing')
    wanted={original_sha,outgoing_sha};rows=[];total=0;claim_results=[];relevant=[]
    for index,snapshot in enumerate(snapshots):
        for path,(mode,kind,oid,size) in sorted(snapshot.entries.items()):
            scope=path.startswith(SCOPES)
            claim=path.startswith('api-trials/') and path.endswith('.aesgcm')
            document=path.endswith('.json') and (scope or '/' not in path) and path!='addresses.json'
            # New identity journals need a dedicated authenticated reader before activation.
            need(not path.startswith('api-issues/'), 'issue journal adapter unavailable')
            need(path!='journal/live-batch.sqlite.aesgcm','live journal unresolved')
            if not(claim or document): continue
            need(mode in ('100644','100755') and kind=='blob' and 0<=size<=1024*1024,'history object refused')
            total+=size;need(total<=MAX_TOTAL,'history capacity refused')
            raw=snapshot.read(path,1024*1024)
            decoded=decrypt_claim(raw,password) if claim else raw
            value=json.loads(decoded,object_pairs_hook=no_duplicates,
                             parse_constant=lambda _:(_ for _ in ()).throw(ValueError('invalid history')))
            hit=contains(value,wanted) or (claim and PurePosixPath(path).stem in wanted)
            rows.append([index,path,oid])
            if not hit: continue
            if claim and PurePosixPath(path).stem==original_sha:
                result=inspect(raw,password,original_sha,current_identity,key_id=key_id,seed=seed)
                claim_results.append(result)
            else:
                # Until exact report/receipt/ledger alias correlation is implemented, refuse
                # rather than treating a known hash or matching folder as harmless evidence.
                relevant.append(path)
    need(not relevant,'legacy archive aliases unresolved')
    need(bool(claim_results),'authenticated original claim missing')
    digest=hashlib.sha256(json.dumps(dict(commits=[s.commit for s in snapshots],rows=rows),
        sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return dict(snapshot=digest,reused=True,sameIssueHeld=any(r['sameIssueHeld'] for r in claim_results))
