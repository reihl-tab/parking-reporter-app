"""One bounded read of this reporter's Nov22 cases. No municipal write API."""
import json
import os
from pathlib import Path
import re
import urllib.parse
import urllib.request

BASE = 'https://api.jerusalem.muni.il/CRMCityConnect/api/jerusalem/'
MAX_BYTES = 16 * 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def run(env, opener):
    identity = env['REPORTER_ID_NUMBER']
    if not re.fullmatch(r'[0-9]{9}', identity):
        raise ValueError('identity refused')
    headers = {'Content-Type':'text/plain','User-Agent':'App 106',
               'Ocp-Apim-Subscription-Key':env['J106_SUBSCRIPTION_KEY']}
    request = urllib.request.Request(BASE+'Login', method='POST', headers=headers,
        data=json.dumps({'UserName':env['J106_APP_USERNAME'],
                         'Password':env['J106_APP_PASSWORD']}).encode())
    with opener.open(request, timeout=45) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError('login size refused')
    login = json.loads(raw)
    token = login.get('Token')
    if login.get('Success') is not True or not isinstance(token,str) or not token or len(token)>4096:
        raise ValueError('login refused')
    endpoint = BASE+'GetContactCases/'+urllib.parse.quote(token,safe='')+'/100000000/'+identity+'?from=2026-11-22&caseType=2'
    request = urllib.request.Request(endpoint, method='GET', headers=headers)
    with opener.open(request, timeout=45) as response:
        raw = response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError('cases size refused')
    data = json.loads(raw)
    incidents = data.get('incidents')
    if data.get('Success') is False or not isinstance(incidents,list) or any(not isinstance(c,dict) for c in incidents):
        raise ValueError('case shape refused')
    # Keep the bounded own-reporter day slice encrypted. Match plates only after
    # private decryption; no report identifiers belong in public source code.
    return {'date':'2026-11-22','matched_records':incidents,'total_records':len(incidents)}

if __name__=='__main__':
    try:
        result=run(os.environ,urllib.request.build_opener(NoRedirect()))
        target=Path('/tmp/city-readonly/selected-cases.json');target.parent.mkdir(mode=0o700,exist_ok=True)
        target.write_text(json.dumps(result,ensure_ascii=False,indent=2));target.chmod(0o600)
        print('READ_ONLY_COMPLETE_PRIVATE_ARTIFACT')
    except Exception:
        raise SystemExit('READ_ONLY_FAILED_NO_CASE_WRITES') from None
