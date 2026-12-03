"""Ask again when a read-only kubectl call is lost to a transient API-server transport error.

Two runs (R6-SHAKEOUT attempt 2, R6-CONFIRM paid 3k, 2026-12-02) ended on one `Unable to connect to the server: EOF`
from the shared control plane. A call whose verb is a read (`get`, `wait`, `logs`, `describe`, `top`) or an idempotent
`apply` is repeated with bounded back-off (5 tries over about 60 s) when kubectl's own message names a transport error
(EOF, connection refused or reset, i/o timeout, TLS handshake timeout, HTTP 429 or 5xx). Any other failure, any other
verb, and a subprocess timeout are returned or raised at once, exactly as `subprocess.run` would."""
import os
import re
import subprocess
import sys
import time

PAUSES = (4, 8, 16, 32)   # 5 tries; the pauses sum to 60 s
VERBS = frozenset({'get', 'wait', 'logs', 'describe', 'top', 'apply'})
VALUE_FLAGS = frozenset({'--context', '-n', '--namespace', '--kubeconfig', '--cluster', '--user', '-s', '--server'})
TRANSIENT = re.compile(
    rb'Unable to connect to the server|\bEOF\b|connection refused|connection reset|i/o timeout|TLS handshake timeout'
    rb'|ServiceUnavailable|TooManyRequests|\(InternalError\)|\(Timeout\)'
    rb'|\b(?:429|500|502|503|504)\b[^\n]{0,40}(?:Too Many|Internal Server|Bad Gateway|Service Unavailable|Gateway Time-?out)'
    rb'|(?:Too Many Requests|Internal Server Error|Bad Gateway|Service Unavailable|Gateway Time-?out)', re.I)


def verb(argv):
    """The kubectl verb of an argv (the first word that is not an option or an option's value), or None."""
    skip = False
    for word in map(str, argv):
        if skip:
            skip = False
        elif word in VALUE_FLAGS:
            skip = True
        elif not word.startswith('-') and not word.endswith(('kubectl', 'kubectl.exe')):
            return word
    return None


def transient(stderr):
    if isinstance(stderr, str):
        stderr = stderr.encode(errors='replace')
    return bool(TRANSIENT.search(stderr or b''))


def inject_path(environ=None):
    return (environ or os.environ).get('NS_KUBE_RETRY_INJECT', '/work/inject-transport-error')


def injected(argv, environ=None):
    """Survival-case shim: while the file named by NS_KUBE_RETRY_INJECT (default /work/inject-transport-error, the
    controller's scratch volume) holds a positive count, a retryable call is answered with kubectl's EOF message instead
    of being run, and the count falls by one; each use is appended to `<file>.log`. Absent file: no effect."""
    path = inject_path(environ)
    try:
        with open(path) as f:
            left = int(f.read().strip() or 0)
        if left <= 0 or verb(argv) not in VERBS:
            return False
        with open(path, 'w') as f:
            f.write(str(left - 1))
        with open(path + '.log', 'a') as f:
            f.write('%s %s %d left\n' % (time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), verb(argv), left - 1))
        return True
    except (OSError, ValueError):
        return False


def run(argv, *, pauses=PAUSES, sleep=time.sleep, runner=None, left=None, **kwargs):
    """`subprocess.run(argv, **kwargs)` with the retry above. `check` keeps its meaning: with check=True the final
    failure raises CalledProcessError. stderr is captured to be read; when the caller did not ask for it, it is
    written to sys.stderr afterwards, as an uncaptured run would have shown it. `left`, if given, returns the seconds
    the caller still has; a pause that would not fit ends the retrying."""
    check = kwargs.pop('check', False)
    wanted = bool(kwargs.get('capture_output') or kwargs.get('stderr') is not None)
    if not wanted:
        kwargs['stderr'] = subprocess.PIPE
    runner = runner or subprocess.run
    repeatable = verb(argv) in VERBS
    for pause in (*pauses, None):
        done = (subprocess.CompletedProcess(argv, 1, b'', b'Unable to connect to the server: EOF\n') if injected(argv)
                else runner(argv, **kwargs))
        failed = done.returncode != 0
        if (not failed or pause is None or not repeatable or not transient(done.stderr)
                or left is not None and left() <= pause + 1):
            break
        sleep(pause)
    if failed and not wanted and done.stderr:
        data = done.stderr
        sys.stderr.write(data if isinstance(data, str) else data.decode(errors='replace'))
    if failed and check:
        raise subprocess.CalledProcessError(done.returncode, argv, done.stdout, done.stderr)
    return done


def check_output(argv, **kwargs):
    """`subprocess.check_output` with the retry (stdout only, check always on)."""
    kwargs.pop('check', None)
    kwargs['stdout'] = subprocess.PIPE
    return run(argv, check=True, **kwargs).stdout
