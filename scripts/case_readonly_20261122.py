"""One bounded read of this reporter's Nov22 cases. No municipal write API."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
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

def assert_read_day(now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('aware time required')
    if now.astimezone(ZoneInfo('Asia/Jerusalem')).date() != date(2026, 11, 22):
        raise ValueError('fixed-day read authority expired')

def on_authorized_day(record):
    # The established app history contract uses createdon. Unzoned provider
    # timestamps have no proven zone. Keep only dates that agree under both
    # UTC and Jerusalem interpretations; explicit offsets are converted.
    value = record.get('createdon')
    if not isinstance(value, str) or not re.fullmatch(
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?(?:Z|[+-]\d{2}:\d{2})?', value):
        return False
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            if stamp.replace(tzinfo=timezone.utc).astimezone(ZoneInfo('Asia/Jerusalem')).date() != date(2026,11,22):
                return False
            stamp = stamp.replace(tzinfo=ZoneInfo('Asia/Jerusalem'))
        return stamp.astimezone(ZoneInfo('Asia/Jerusalem')).date() == date(2026, 11, 22)
    except (ValueError, OverflowError):
        return False

def run(env, opener, clock=None):
    clock = clock or (lambda: datetime.now(timezone.utc))
    assert_read_day(clock())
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
    # Recheck after Login as well: even that request may cross midnight.
    assert_read_day(clock())
    with opener.open(request, timeout=45) as response:
        raw = response.read(MAX_BYTES+1)
    # The API has only a documented lower bound. Never retain a response that
    # crossed the authorized day; do not invent an undocumented upper parameter.
    assert_read_day(clock())
    if len(raw)>MAX_BYTES:
        raise ValueError('cases size refused')
    data = json.loads(raw)
    incidents = data.get('incidents')
    if data.get('is_success') is not True or not isinstance(incidents,list) or any(not isinstance(c,dict) for c in incidents):
        raise ValueError('case shape refused')
    # Keep the bounded own-reporter day slice encrypted. Match plates only after
    # private decryption; no report identifiers belong in public source code.
    day_records = [record for record in incidents if on_authorized_day(record)]
    return {'date':'2026-11-22', 'day_records':day_records,
            'total_records':len(incidents), 'excluded_records':len(incidents)-len(day_records)}

if __name__=='__main__':
    try:
        result=run(os.environ,urllib.request.build_opener(NoRedirect()))
        target=Path('/tmp/city-readonly/day-records.json');target.parent.mkdir(mode=0o700,exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        print('READ_ONLY_COMPLETE_PRIVATE_ARTIFACT')
    except Exception:
        raise SystemExit('READ_ONLY_FAILED_NO_CASE_WRITES') from None
