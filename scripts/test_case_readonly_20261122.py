import io
import json
from pathlib import Path
import sys
import unittest
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parent))
import case_readonly_20261122 as r

class Fake:
    def __init__(self, replies): self.replies=list(replies);self.calls=[]
    def open(self,request,timeout):
        self.calls.append(request);assert timeout==45
        v=self.replies.pop(0)
        return io.BytesIO(v if isinstance(v,bytes) else json.dumps(v).encode())
class ReadOnly(unittest.TestCase):
    env=dict(REPORTER_ID_NUMBER='123456782',J106_SUBSCRIPTION_KEY='key',J106_APP_USERNAME='user',J106_APP_PASSWORD='password')
    def fake(self,cases):return Fake([dict(Success=True,Token='private/token'),dict(Success=True,incidents=cases)])
    def test_one_login_one_get_and_only_requested_plates(self):
        x=self.fake([dict(description='מספר רישוי 12345678',case_number='0000-0000001'),dict(description='מספר רישוי 1111111')]);got=r.run(self.env,x)
        self.assertEqual(len(got['matched_records']),2);self.assertEqual(got['total_records'],2)
        self.assertEqual([c.method for c in x.calls],['POST','GET']);self.assertTrue(x.calls[0].full_url.endswith('/Login'));self.assertIn('/GetContactCases/private%2Ftoken/100000000/123456782?from=2026-11-22&caseType=2',x.calls[1].full_url)
    def test_empty_day_has_no_records(self):
        self.assertEqual(r.run(self.env,self.fake([]))['matched_records'],[])
    def test_bad_identity_no_network(self):
        x=Fake([])
        with self.assertRaises(ValueError):r.run(dict(self.env,REPORTER_ID_NUMBER='bad'),x)
        self.assertEqual(x.calls,[])
    def test_failed_login_no_get(self):
        x=Fake([dict(Success=False,Token='bad')])
        with self.assertRaises(ValueError):r.run(self.env,x)
        self.assertEqual(len(x.calls),1)
    def test_missing_token_no_get(self):
        with self.assertRaises(ValueError):r.run(self.env,Fake([dict(Success=True)]))
    def test_oversized_cases_refused(self):
        with self.assertRaises(ValueError):r.run(self.env,Fake([dict(Success=True,Token='ok'),b'x'*(r.MAX_BYTES+1)]))
    def test_non_dict_case_refused(self):
        with self.assertRaises(ValueError):r.run(self.env,self.fake(['invalid']))
    def test_source_has_no_city_write_endpoints(self):
        source=Path(r.__file__).read_text()
        for endpoint in ['CreateCase','AddCaseFile','RegisterContact']:self.assertNotIn(endpoint,source)

class SourceReview(unittest.TestCase):
    def test_exact_head_pass_only(self):
        from case_readonly_source_guard import verify
        sha='a'*40;env=dict(READ_SOURCE_SHA=sha,GITHUB_SHA=sha)
        verify(env,lambda path,env:dict(total_count=1,statuses=[dict(context='Independent review gate',state='success')]),today=date(2026,11,22))
        for response in [dict(total_count=0,statuses=[]),dict(total_count=1,statuses=[dict(context='Independent review gate',state='pending')]),dict(total_count=2,statuses=[dict(context='Independent review gate',state='success')])]:
            with self.assertRaises(ValueError):verify(env,lambda path,env:response,today=date(2026,11,22))
        with self.assertRaises(ValueError):verify(dict(env,GITHUB_SHA='b'*40),lambda *x:self.fail('network before source binding'),today=date(2026,11,22))
    def test_fixed_day_expiry_precedes_network(self):
        from case_readonly_source_guard import verify
        with self.assertRaises(ValueError):verify({},lambda *x:self.fail('network outside date grant'),today=date(2026,11,23))
    def test_workflow_private_payload_only_encrypted_and_shared_fence(self):
        s=(Path(__file__).resolve().parents[1]/'.github/workflows/case-readonly-nov22.yml').read_text()
        self.assertIn('group: live-emulator-e2e',s);self.assertIn('environment: submission-no-review',s)
        self.assertIn('path: /tmp/city-readonly/selected-cases.json.enc',s)
        self.assertNotIn('path: /tmp/city-readonly/selected-cases.json\n',s)
        self.assertLess(s.index('case_readonly_source_guard.py'),s.index('up-bounded'))
        self.assertLess(s.index('openssl enc'),s.index('actions/upload-artifact@'))
        ci=(Path(__file__).resolve().parents[1]/'.github/workflows/repository-checks.yml').read_text();self.assertIn('scripts/test_case_readonly_20261122.py',ci)

if __name__=='__main__':unittest.main()
