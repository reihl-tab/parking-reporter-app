"""Public, non-secret reasons for a refused source guard, plus a bounded wait for pending checks.

Nothing here relaxes admission. Success still needs every non-own check on the exact source to be
completed with success or skipped. A failure, a missing check, a moved branch or an expired
approval refuses immediately. Only the single state "no check failed, some are still queued or
running" may be re-read within a short bound, and every read re-runs the WHOLE guard (refs, pins,
expiry, evidence), never just the check list. Output is a fixed token plus counts and
sanitized public check names. No private input, response body, credential or path is printed.
"""
import re
import time

from live_batch_input import InvalidBatch

GOOD = {'success', 'skipped'}
# Below the 5-minute timeout-minutes of the submission-source/batch-source jobs, so a bounded
# wait still leaves room for the reads and the clean CHECKS_PENDING line before Actions kills the job.
MAX_WAIT_SECONDS = 180
NAME = re.compile(r'[A-Za-z0-9 ()_.:/#-]{1,60}\Z')
TOKEN = re.compile(r'[A-Za-z][A-Za-z0-9 ,.\'-]{0,79}\Z')


class SourcePending(InvalidBatch):
    """Only unfinished checks stand between the exact source and admission."""


class SourceRefusal(InvalidBatch):
    def __init__(self, message, token, detail=''):
        super().__init__(message)
        self.token, self.detail = token, detail


def _names(rows):
    clean = []
    for row in rows[:10]:
        name = row.get('name')
        clean.append(name if isinstance(name, str) and NAME.fullmatch(name) else 'other')
    return ','.join(clean)


def check_green(rows, message):
    """Raise unless every row is completed with a good conclusion. Never admits anything else."""
    unfinished = [r for r in rows if r.get('status') != 'completed']
    failed = [r for r in rows if r.get('status') == 'completed' and r.get('conclusion') not in GOOD]
    if failed:
        raise SourceRefusal(message, 'CHECKS_FAILED', f'failed={len(failed)} pending={len(unfinished)} names={_names(failed)}')
    if unfinished:
        raise _pending(message, unfinished)


def _pending(message, unfinished):
    error = SourcePending(message)
    error.token, error.detail = 'CHECKS_PENDING', f'pending={len(unfinished)} names={_names(unfinished)}'
    return error


def reason(error):
    """One fixed log line fragment for a refusal. Class name only for anything unexpected."""
    token = getattr(error, 'token', None)
    if token:
        detail = getattr(error, 'detail', '')
        return f'reason={token}' + (f' {detail}' if detail else '')
    message = str(error)
    if isinstance(error, InvalidBatch) and TOKEN.fullmatch(message):
        return 'reason=' + re.sub(r'[^A-Z0-9]+', '_', message.upper()).strip('_')
    return 'reason=UNEXPECTED_' + re.sub(r'[^A-Za-z0-9]', '', type(error).__name__)[:40]


def guard_with_wait(guard_once, wait_seconds, sleep=time.sleep, clock=time.monotonic, interval=10):
    """Run the whole guard; re-run it only after SourcePending, for at most wait_seconds."""
    wait_seconds = max(0, min(int(wait_seconds), MAX_WAIT_SECONDS))
    deadline = clock() + wait_seconds
    while True:
        try:
            return guard_once()
        except SourcePending:
            remaining = deadline - clock()
            if remaining <= 0:
                raise
            sleep(min(interval, remaining))


def wait_from_env(env, default=0):
    value = env.get('SOURCE_PENDING_WAIT_SECONDS', '')
    # A malformed explicit value never silently falls back to the default wait: it disables the
    # wait (fail closed, immediate refusal) so a typo cannot add delay the operator did not ask for.
    if value == '':
        return default
    return int(value) if re.fullmatch('[0-9]{1,3}', value) else 0
