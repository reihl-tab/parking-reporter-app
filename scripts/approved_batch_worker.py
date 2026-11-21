"""Main-only one-run encrypted batch worker. Default-off workflow activation.

No report-content command execution, retry, resume, source branch or filing PR.
"""
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.request

from live_batch_input import need
from submission_branch import REPOSITORY, REPOSITORY_ID, OWNER_ID, GOOD, REQUIRED_CHECKS, github_read, NoRedirect
from approved_batch_package import validate, stage_photos
from approved_batch_history import reconcile
from audit_legacy_history import Snapshot
from approved_case_batch import run
from supervised_api_trial import PrivateTrialClaim, encrypt_record


def pin_inputs(env, now=None):
    now = now or datetime.now(timezone.utc)
    need(env.get('GITHUB_REPOSITORY') == REPOSITORY and env.get('GITHUB_REPOSITORY_ID') == REPOSITORY_ID,
         'batch repository refused')
    need(env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and env.get('GITHUB_RUN_ATTEMPT') == '1' and
         env.get('GITHUB_REF') == 'refs/heads/main', 'new main-only batch dispatch required')
    need(env.get('GITHUB_ACTOR_ID') == OWNER_ID and env.get('GITHUB_TRIGGERING_ACTOR') == 'reihlinstinct',
         'batch actor refused')
    need(env.get('BATCH_CONFIRM') == 'FILE_APPROVED_BATCH_ONCE' and
         env.get('TRIAL_OTHER_WRITERS_FENCED') == 'CONFIRMED', 'batch approval or fence refused')
    need(re.fullmatch('[0-9a-f]{40}', env.get('GITHUB_SHA', '')), 'batch source SHA refused')
    expiry = datetime.fromisoformat(env.get('SUBMISSION_EXPIRES_AT', ''))
    need(expiry.utcoffset() is not None and 0 < (expiry-now).total_seconds() <= 21600,
         'batch approval expired or too long')
    need(re.fullmatch('[0-9a-f]{40}', env.get('BATCH_PRIVATE_REF', '')), 'immutable batch ref required')
    need(re.fullmatch(r'batches/[A-Za-z0-9][A-Za-z0-9_-]{0,79}/input\.zip\.enc',
                      env.get('BATCH_PRIVATE_PATH', '')), 'batch encrypted path refused')
    need(re.fullmatch('[0-9a-f]{64}', env.get('BATCH_APPROVED_OUTER_SHA256', '')), 'batch outer pin refused')


def source_guard(env, read=github_read):
    pin_inputs(env)
    need(read('/git/ref/heads/main', env)['object']['sha'] == env['GITHUB_SHA'],
         'batch source is not exact current main')
    checks = read('/commits/'+env['GITHUB_SHA']+'/check-runs?per_page=100', env)
    rows = checks.get('check_runs', [])
    need(checks.get('total_count') == len(rows) and 0 < len(rows) <= 100, 'batch main checks incomplete')
    rows = [r for r in rows if r.get('name') not in {'batch-source', 'submit-batch'}]
    need(REQUIRED_CHECKS <= {r.get('name') for r in rows}, 'batch technical checks missing')
    need(all(r.get('status') == 'completed' and r.get('conclusion') in GOOD for r in rows),
         'batch main technical CI not green')


def private_heads(env):
    result = []
    for branch in ('main', '106-ledger'):
        request = urllib.request.Request('https://api.github.com/repos/reihlinstinct/parking-reports/git/ref/heads/'+branch,
            headers={'Authorization': 'Bearer '+env['BATCH_PRIVATE_CONTENTS_TOKEN'],
                     'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=45) as response:
            raw = response.read(65537)
        need(len(raw) <= 65536, 'private history response too large')
        sha = json.loads(raw)['object']['sha']
        need(isinstance(sha, str) and re.fullmatch('[0-9a-f]{40}', sha), 'private history ref invalid')
        result.append(sha)
    return result


def history_snapshot(root, env, heads):
    destination = root / 'history.git'
    destination.mkdir(mode=0o700, exist_ok=False)
    # No shell, checkout, hooks, repo scripts, inherited credential helpers or
    # user-supplied URL/ref. Authorization stays in the child environment only.
    child = {k: env[k] for k in ('PATH', 'LANG', 'LC_ALL') if k in env}
    child.update(GIT_TERMINAL_PROMPT='0', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null',
                 GIT_CONFIG_COUNT='3', GIT_CONFIG_KEY_0='http.https://github.com/.extraheader',
                 GIT_CONFIG_VALUE_0='AUTHORIZATION: basic '+base64.b64encode(
                     ('x-access-token:'+env['BATCH_PRIVATE_CONTENTS_TOKEN']).encode()).decode(),
                 GIT_CONFIG_KEY_1='http.followRedirects', GIT_CONFIG_VALUE_1='false',
                 GIT_CONFIG_KEY_2='credential.helper', GIT_CONFIG_VALUE_2='')
    commands = [ ['git', '-c', 'init.templateDir=', 'init', '--bare', str(destination)],
                 ['git', '-C', str(destination), 'fetch', '--depth=1', '--no-tags',
                  'https://github.com/reihlinstinct/parking-reports.git', *heads] ]
    for command in commands:
        subprocess.run(command, check=True, env=child, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=180)
    return [Snapshot(destination, sha) for sha in heads]


def main():
    env = os.environ
    if sys.argv[1:] == ['--source-only']:
        try:
            source_guard(env); print('APPROVED_BATCH_SOURCE_VERIFIED'); return 0
        except BaseException:
            print('APPROVED_BATCH_SOURCE_REFUSED'); return 1
    root = Path('/tmp/approved-case-batch')
    adapter = None
    try:
        need(not sys.argv[1:], 'batch arguments refused')
        need(env.get('APPROVED_BATCH_ROUTE_ENABLED') == 'APPROVED_BATCH_V1', 'batch route not activated')
        source_guard(env)
        os.umask(0o077); root.mkdir(mode=0o700, exist_ok=False)
        from fetch_live_batch import stage
        stage(root/'input.zip.enc', env=env, encrypted_only=True)
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-md','sha256','-iter','200000',
                        '-in',str(root/'input.zip.enc'),'-out',str(root/'input.zip'),'-pass','env:TRIAL_DATA_KEY'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        cases, trials, photos = validate(root/'input.zip')
        stage_photos(root, trials, photos)
        heads = private_heads(env)
        snapshots = history_snapshot(root, env, heads)
        password = env['TRIAL_DATA_KEY'].encode()
        history = reconcile(snapshots, trials, password)
        need(private_heads(env) == heads, 'private history moved during scan')
        (root/'history-check.json.enc').write_bytes(encrypt_record(history, password))
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from trial.l2tp import verify_municipal_routes

        def guard():
            source_guard(env)
            verify_municipal_routes()

        def reconcile_current(approved):
            # No prior claim has been created yet. Freshness is checked again
            # immediately before the controller preflight/reservation boundary.
            need(approved == trials and private_heads(env) == heads, 'batch history changed before reservation')

        guard()
        keys = ('PATH','JAVA_HOME','J106_SUBSCRIPTION_KEY','J106_APP_USERNAME','J106_APP_PASSWORD',
                'REPORTER_FIRST_NAME','REPORTER_LAST_NAME','REPORTER_PHONE','REPORTER_ID_NUMBER','REPORTER_EMAIL')
        child = {k: env[k] for k in keys if k in env}
        child.update(BATCH_CASES_AUTHORIZED='APPROVED_CASES_ONCE', BATCH_PRIVATE_ROOT=str(root))
        cp = Path('app/build/batch-bridge/classpath.txt').read_text().strip()
        need(bool(cp), 'batch production bridge unavailable')
        from live_batch_hybrid import BridgeAdapter
        with (root/'bridge-private.stderr').open('wb') as error:
            adapter = BridgeAdapter(['java','-cp',cp,'io.github.reihlinstinct.reporter.municipal.ApprovedCaseBatchBridge'],child,error)
            results = run(cases, api=adapter,
                          claim_factory=lambda original: PrivateTrialClaim(original,env['BATCH_PRIVATE_CONTENTS_TOKEN'],password),
                          reconcile=reconcile_current, guard=guard, run_id=env['GITHUB_RUN_ID'])
            (root/'result.json.enc').write_bytes(encrypt_record({'reports':results}, password))
        print('APPROVED_BATCH_COMPLETE_ENCRYPTED_RECEIPTS_NO_REPLAY'); return 0
    except BaseException:
        print('APPROVED_BATCH_STOPPED_RECONCILE_NO_REPLAY'); return 1
    finally:
        if adapter is not None: adapter.close()


if __name__ == '__main__': raise SystemExit(main())
