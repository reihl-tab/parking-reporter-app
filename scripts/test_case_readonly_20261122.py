import io
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
import sys
import unittest
from datetime import datetime, timezone
NOW = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
sys.path.insert(0,str(Path(__file__).resolve().parent))
import case_readonly_20261122 as r

class Fake:
    def __init__(self, replies): self.replies=list(replies);self.calls=[]
    def open(self,request,timeout):
        self.calls.append(request);assert timeout==45
        v=self.replies.pop(0)
        return io.BytesIO(v if isinstance(v,bytes) else json.dumps(v).encode())
class ReadOnly(unittest.TestCase):
    # Conventional invented fixture, never read from reporter secrets or records.
    env=dict(REPORTER_ID_NUMBER='123456782',J106_SUBSCRIPTION_KEY='key',J106_APP_USERNAME='user',J106_APP_PASSWORD='password')
    def read(self, env, opener, clock=None):
        return r.run(env, opener, clock=clock or (lambda: NOW))
    def fake(self,cases):return Fake([dict(Success=True,Token='private/token'),dict(is_success=True,incidents=cases)])
    def test_one_login_one_get_returns_own_day_records_for_private_matching(self):
        x=self.fake([dict(description='synthetic record A',case_number='TEST-A',createdon='2026-11-22T12:00:00'),dict(description='synthetic record B',createdon='2026-11-22T13:00:00')]);got=self.read(self.env,x)
        self.assertEqual(len(got['day_records']),2);self.assertEqual(got['total_records'],2)
        self.assertEqual([c.method for c in x.calls],['POST','GET']);self.assertTrue(x.calls[0].full_url.endswith('/Login'));self.assertIn('/GetContactCases/private%2Ftoken/100000000/123456782?from=2026-11-22&caseType=2',x.calls[1].full_url)
    def test_empty_day_has_no_records(self):
        self.assertEqual(self.read(self.env,self.fake([]))['day_records'],[])
    def test_bad_identity_no_network(self):
        x=Fake([])
        with self.assertRaises(ValueError):self.read(dict(self.env,REPORTER_ID_NUMBER='bad'),x)
        self.assertEqual(x.calls,[])
    def test_failed_login_no_get(self):
        x=Fake([dict(Success=False,Token='bad')])
        with self.assertRaises(ValueError):self.read(self.env,x)
        self.assertEqual(len(x.calls),1)
    def test_missing_token_no_get(self):
        with self.assertRaises(ValueError):self.read(self.env,Fake([dict(Success=True)]))
    def test_oversized_cases_refused(self):
        with self.assertRaises(ValueError):self.read(self.env,Fake([dict(Success=True,Token='ok'),b'x'*(r.MAX_BYTES+1)]))
    def test_non_dict_case_refused(self):
        with self.assertRaises(ValueError):self.read(self.env,self.fake(['invalid']))
    def test_expired_read_entry_has_no_login(self):
        for stamp in ['2026-11-21T21:59:59+00:00','2026-11-22T22:00:00+00:00']:
            x=self.fake([])
            with self.assertRaisesRegex(ValueError,'fixed-day'):
                self.read(self.env,x,clock=lambda:datetime.fromisoformat(stamp))
            self.assertEqual(x.calls,[])
    def test_login_crossing_midnight_has_no_get(self):
        x=self.fake([]);times=iter([NOW,datetime(2026,11,23,tzinfo=timezone.utc)])
        with self.assertRaisesRegex(ValueError,'fixed-day'):
            self.read(self.env,x,clock=lambda:next(times))
        self.assertEqual([c.method for c in x.calls],['POST'])
    def test_get_crossing_midnight_does_not_retain_records(self):
        x=self.fake([]);times=iter([NOW,NOW,datetime(2026,11,23,tzinfo=timezone.utc)])
        with self.assertRaisesRegex(ValueError,'fixed-day'):
            self.read(self.env,x,clock=lambda:next(times))
        self.assertEqual([c.method for c in x.calls],['POST','GET'])
    def test_cases_need_explicit_success(self):
        for reply in [dict(incidents=[]),dict(is_success=False,incidents=[]),dict(is_success=1,incidents=[]),dict(Success=True,incidents=[])]:
            with self.assertRaisesRegex(ValueError,'case shape'):
                self.read(self.env,Fake([dict(Success=True,Token='ok'),reply]))
    def test_naive_clock_is_refused(self):
        x=self.fake([])
        with self.assertRaisesRegex(ValueError,'aware time'):
            self.read(self.env,x,clock=lambda:datetime(2026,11,22))
        self.assertEqual(x.calls,[])
    def test_only_jerusalem_day_records_retained(self):
        stamps=[('2026-11-21T21:59:59Z',False),
                ('2026-11-21T22:00:00Z',True),
                ('2026-11-22T21:59:59Z',True),
                ('2026-11-22T22:00:00Z',False),
                ('2026-11-22T00:00:00',True),
                ('2026-11-23T00:00:00',False),
                ('2026-11-21T23:59:59',False),
                ('2026-11-22T23:59:59',False),
                ('2026-11-22T00:00:00+02:00',True),
                ('2026-11-23T00:30:00+03:00',True),
                ('2026-11-21T23:30:00-01:00',True)]
        cases=[dict(createdon=stamp,marker=str(i)) for i,(stamp,keep) in enumerate(stamps)]
        got=self.read(self.env,self.fake(cases))
        self.assertEqual(got['day_records'],[case for case,(_,keep) in zip(cases,stamps) if keep])
        self.assertEqual(got['total_records'],len(cases))
        self.assertEqual(got['excluded_records'],len([1 for _,keep in stamps if not keep]))
    def test_missing_or_invalid_createdon_never_retained(self):
        cases=[{},*[dict(createdon=x)for x in [None,False,3,[],{},'', '2026-11-22',
            'not-a-date','2026-11-22T25:00:00','2026-11-22T12:00:00junk']]]
        got=self.read(self.env,self.fake(cases))
        self.assertEqual(got['day_records'],[])
        self.assertEqual(got['excluded_records'],len(cases))
    def test_source_has_no_city_write_endpoints(self):
        source=Path(r.__file__).read_text()
        for endpoint in ['CreateCase','AddCaseFile','RegisterContact']:self.assertNotIn(endpoint,source)

class CleanupFailure(unittest.TestCase):
    def test_staging_removal_is_independent_of_failed_vpn_teardown(self):
        workflow=(Path(__file__).resolve().parents[1]/'.github/workflows/case-readonly-nov22.yml').read_text()
        steps=re.split(r'^      - name: ', workflow, flags=re.M)[1:]
        tunnel=next(step for step in steps if step.startswith('Always remove tunnel\n'))
        staging=next(step for step in steps if step.startswith('Always remove private staging independently\n'))
        self.assertIn('if: ${{ always() }}',tunnel)
        self.assertIn('if: ${{ always() }}',staging)
        self.assertLess(workflow.index(tunnel),workflow.index(staging))
        tunnel_command=tunnel.split('        run: ',1)[1].strip()
        staging_command=staging.split('        run: ',1)[1].strip()
        self.assertEqual(tunnel_command,'sudo python3 trial/l2tp.py down')
        self.assertEqual(staging_command,'rm -rf /tmp/city-readonly')
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'private-staging';target.mkdir(mode=0o700)
            # Model an interrupted JSON write, before the encryption step/trap runs.
            (target/'day-records.json').write_text('synthetic incomplete JSON {')
            env=dict(os.environ,STAGING_TEST=str(target))
            teardown=subprocess.run(['bash','-e','-o','pipefail','-c',
                'sudo() { return 23; };\n'+tunnel_command],env=env,capture_output=True)
            self.assertEqual(teardown.returncode,23)
            self.assertTrue(target.exists())
            cleanup=subprocess.run(['bash','-e','-o','pipefail','-c',
                staging_command.replace('/tmp/city-readonly','"$STAGING_TEST"')],
                env=env,capture_output=True)
            self.assertEqual(cleanup.returncode,0)
            self.assertFalse(target.exists())

class SourceReview(unittest.TestCase):
    def test_exact_head_pass_only(self):
        from case_readonly_source_guard import verify
        sha='a'*40;env=dict(READ_SOURCE_SHA=sha,GITHUB_SHA=sha)
        verify(env,lambda path,env:dict(total_count=1,statuses=[dict(context='Independent review gate',state='success')]),now=NOW)
        for response in [dict(total_count=0,statuses=[]),dict(total_count=1,statuses=[dict(context='Independent review gate',state='pending')]),dict(total_count=2,statuses=[dict(context='Independent review gate',state='success')])]:
            with self.assertRaises(ValueError):verify(env,lambda path,env:response,now=NOW)
        with self.assertRaises(ValueError):verify(dict(env,GITHUB_SHA='b'*40),lambda *x:self.fail('network before source binding'),now=NOW)
    def test_fixed_day_boundaries_use_valid_source_and_reader(self):
        from case_readonly_source_guard import verify
        sha='a'*40;env=dict(READ_SOURCE_SHA=sha,GITHUB_SHA=sha)
        for stamp, allowed in [
            ('2026-11-21T21:59:59+00:00',False),
            ('2026-11-21T22:00:00+00:00',True),
            ('2026-11-22T21:59:59+00:00',True),
            ('2026-11-22T22:00:00+00:00',False)]:
            with self.subTest(stamp=stamp):
                calls=[]
                def success_reader(path,env):
                    calls.append(path)
                    return dict(total_count=1,statuses=[dict(context='Independent review gate',state='success')])
                if allowed:
                    verify(env,success_reader,now=datetime.fromisoformat(stamp))
                    self.assertEqual(len(calls),1)
                else:
                    with self.assertRaisesRegex(ValueError,'fixed-day'):
                        verify(env,success_reader,now=datetime.fromisoformat(stamp))
                    self.assertEqual(calls,[])
    def test_workflow_private_payload_only_encrypted_and_shared_fence(self):
        s=(Path(__file__).resolve().parents[1]/'.github/workflows/case-readonly-nov22.yml').read_text()
        self.assertIn('persist-credentials: false',s)
        self.assertIn('group: live-emulator-e2e',s);self.assertIn('environment: submission-no-review',s)
        self.assertIn('path: /tmp/city-readonly/day-records.json.enc',s)
        self.assertNotIn('path: /tmp/city-readonly/day-records.json\n',s)
        self.assertLess(s.index('case_readonly_source_guard.py'),s.index('up-bounded'))
        self.assertLess(s.index('openssl enc'),s.index('actions/upload-artifact@'))
        ci=(Path(__file__).resolve().parents[1]/'.github/workflows/repository-checks.yml').read_text();self.assertIn('scripts/test_case_readonly_20261122.py',ci)

if __name__=='__main__':unittest.main()
