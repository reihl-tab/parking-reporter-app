"""Explicit issue batches with immutable history and exact CAS write fencing.

No CLI, source policy, approval inference or municipal transport lives here.
All exact logical issues reserve before the first create, including mixed evidence reuse.
"""
import copy
from approved_report import canonical, normalize, reserve, perform
from bound_issue_input import verify
from issue_claim_store import IssueClaim
from issue_history_snapshot import scan
from issue_writer_fence import WriterFence
from live_batch_input import need
from report_issue_identity import admit


def execute(manifests,approvals,*,snapshots,photo_oids,key_id,seed,password,token,
            api,guard,current_trees,run_id,opener=None,results=None):
    need(len(manifests)==len(approvals) and 1<=len(manifests)<=10,'issue batch shape refused')
    done=results if results is not None else []
    need(done==[] and isinstance(run_id,str) and 0<len(run_id)<=100,'issue batch run refused')
    manifests=[normalize(m)[0] for m in manifests]
    approvals=copy.deepcopy(approvals)
    frozen=canonical([manifests,approvals])
    trees=[{p:e[2] for p,e in s.entries.items()} for s in snapshots]
    need(len(trees)==2,'both snapshots required')
    fence=WriterFence(*trees);states=[];seen=set();report_ids=set()
    # Full package identity and history validation before any reservation or effects.
    for m,a in zip(manifests,approvals):
        need(isinstance(a,dict) and set(a)=={'kind','stableIssueId','admission'},'issue approval envelope refused')
        rid=m['report']['reportId'];need(rid not in report_ids,'duplicate batch report');report_ids.add(rid)
        binding=verify(m,a['admission'],key_id=key_id,seed=seed,kind=a['kind'],stable_issue_id=a['stableIssueId'])
        identity=binding['issueIdentity'];need(identity not in seen,'duplicate batch issue');seen.add(identity)
        original=m['originals'][0]['sha256'];out=m['report']['photos'][0]['sha256']
        state=scan(snapshots,original,out,identity,password,key_id=key_id,seed=seed,
                   photo_oids={h:photo_oids[h] for h in {original,out}},allow_unclaimed=True)
        # Same-package evidence reuse also needs the explicit nonvehicle Warning choice.
        state['reused']=state['reused'] or sum(x['originals'][0]['sha256']==original for x in manifests)>1
        states.append(state)
    def current_guard():
        need(canonical([manifests,approvals])==frozen,'issue batch changed')
        guard();fence.check(*current_trees())
        need(canonical([manifests,approvals])==frozen,'issue batch changed during guard')
    for m,a,state in zip(manifests,approvals,states):
        binding=a['admission']
        admission=admit(kind=a['kind'],original_sha=m['originals'][0]['sha256'],
            identity=binding['issueIdentity'],manifest_sha=binding['manifestSha256'],
            evidence_snapshot=state['snapshot'],evidence_reused=state['reused'],
            same_issue_held=state['sameIssueHeld'],acknowledgment=binding.get('acknowledgment'))
        if not admission['mayReserve']:
            return dict(outcome='warning',warning=admission['warning'],completed=done)
    current_guard()
    api.preflight([copy.deepcopy(m['report']) for m in manifests])
    current_guard()
    reserved=[]
    for m,a in zip(manifests,approvals):
        identity=a['admission']['issueIdentity']
        claim=IssueClaim(identity,token,password,dict(a['admission'],stableIssueId=a['stableIssueId'],keyId=key_id),
                         opener=opener,acknowledged=fence.acknowledge)
        reserved.append(reserve(m,canonical(m),lambda unused:claim,run_id))
        current_guard()
    for state in reserved:
        done.append(perform(state,api,current_guard))
    return dict(outcome='complete',completed=done)
