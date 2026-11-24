"""Inactive version-3 package reader for exact approved issue envelopes.

Uses the existing byte/signature/EXIF checks for every actual original and outgoing image.
No default upgrade from a legacy batch, no fake plate or inferred acknowledgment.
"""
import json
import zipfile
from pathlib import Path
from approved_report_batch import MAX_BATCH,MAX_JSON,LIMIT,CASE_NAME,HEX,check_archive,validate_case,history_trials
from live_batch_input import need,no_duplicates


def validate(path):
    path=Path(path);need(0<path.stat().st_size<=MAX_BATCH,'issue package size refused')
    with zipfile.ZipFile(path) as archive:
        indexes=check_archive(archive,MAX_BATCH)
        need('manifest.json' in indexes and indexes['manifest.json'].file_size<=MAX_JSON,'issue package manifest unavailable')
        head=json.loads(archive.read('manifest.json'),object_pairs_hook=no_duplicates,
                        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('invalid issue JSON')))
        need(isinstance(head,dict) and set(head)=={'schemaVersion','cases','issueApprovals'} and
             type(head['schemaVersion']) is int and head['schemaVersion']==3 and
             isinstance(head['cases'],list) and 1<=len(head['cases'])<=LIMIT and
             isinstance(head['issueApprovals'],list) and len(head['issueApprovals'])==len(head['cases']),
             'explicit issue package schema required')
        count=len(head['cases'])
        for name in indexes:
            need(name=='manifest.json' or (CASE_NAME.match(name) and int(CASE_NAME.match(name).group(1))<count),
                 'unexpected issue package content')
        manifests=[];outgoing=[];object_ids={};seen=set()
        for i,(pin,approval) in enumerate(zip(head['cases'],head['issueApprovals'])):
            need(isinstance(pin,dict) and set(pin)=={'trialSha256','originalSha256','outgoingSha256'} and
                 all(isinstance(v,str) and HEX.fullmatch(v) for v in pin.values()),'issue package pin refused')
            manifest,photos=validate_case(archive,indexes,pin,f'cases/{i:03d}/',object_ids)
            need(len(manifest['originals'])==1,'single original issue integration only')
            need(isinstance(approval,dict) and set(approval)=={'kind','stableIssueId','admission'} and
                 approval['kind']=='nonvehicle' and isinstance(approval['stableIssueId'],str) and
                 isinstance(approval['admission'],dict),'explicit nonparking issue approval required')
            identity=approval['admission'].get('issueIdentity')
            need(isinstance(identity,str) and HEX.fullmatch(identity) and identity not in seen,
                 'duplicate or invalid issue identity')
            seen.add(identity);manifests.append(manifest);outgoing.append(photos)
    return manifests,outgoing,history_trials(manifests),object_ids,head['issueApprovals']
