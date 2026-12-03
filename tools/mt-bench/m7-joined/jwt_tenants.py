"""Give each tenant a data JWT before k6 starts; the clients renew it during the run.

A roster row that already carries the provisioning call's JWT (`jwt`, `jwtExpiresAt` in
epoch seconds) is used as is when it stays valid until `covers_until` (the end of the run
plus a margin); any other row exchanges its access token. A freshly seeded roster makes no
exchange; a reused fixture older than the JWT lifetime (8 h) still exchanges.

The product caps a data JWT at 8 h, so a longer window needs renewal. capacity/k6/workload.js
and m7-joined/joined-probe.cjs renew each tenant's JWT before its `exp`, as the stock web client
does (lib/client/index.js refreshAuthIfNeeded). A caller whose clients renew passes
`renews=True`; without it, `attach` refuses a run that would outlive any tenant's JWT
(M7_JWT_LIFETIME_SHORTER_THAN_RUN) instead of letting the load turn into 401s at the expiry.
`lifetime()` is the record of what was handed out (no credential in it).

The k6 workload loads the resulting tenants file once into a SharedArray and its
setup() returns nothing, so driver memory does not grow with roster x VUs. The
exchange runs concurrently, bounded by the existing `jwtSetupConcurrency` setting.
The first refusal stops the run before load, as the k6 setup exchange did.

CLI (compose-baseline/bench.sh): jwt_tenants.py <tenants.json> <base-url> <concurrency> <output.json>
"""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import time
import urllib.parse
import urllib.request

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def exchange(base, row, timeout=60):
    url = base.rstrip('/') + '/api/v2/authorization/request/' + urllib.parse.quote(row['token'], safe='')
    request = urllib.request.Request(url, headers={'Host': row['host'], 'Accept': 'application/json'})
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            token = json.loads(response.read()).get('token')
    except urllib.error.HTTPError as error:
        raise RuntimeError('M7_JWT_EXCHANGE_REFUSED:%d' % error.code) from None
    if not isinstance(token, str) or not token:
        raise RuntimeError('M7_JWT_EXCHANGE_MISSING')
    return token


def covers(row, covers_until):
    """True when the row's own JWT is still valid at covers_until (epoch seconds)."""
    return (covers_until is not None and isinstance(row.get('jwt'), str) and bool(row['jwt'])
            and type(row.get('jwtExpiresAt')) is int and row['jwtExpiresAt'] >= covers_until)


def claims(jwt):
    """The unverified `iat`/`exp` of a JWT (epoch seconds); {} when it is not a JWT."""
    try:
        payload = jwt.split('.')[1]
        value = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
    except Exception:
        return {}
    return {key: value[key] for key in ('iat', 'exp') if type(value.get(key)) is int} if isinstance(value, dict) else {}


def lifetime(rows, covers_until=None, renews=False):
    """What the clients were handed: shortest lifetime, earliest expiry, and whether renewal is needed."""
    found = [claims(row.get('jwt') or '') for row in rows]
    spans = [c['exp'] - c['iat'] for c in found if 'iat' in c and 'exp' in c]
    expiries = [c['exp'] for c in found if 'exp' in c]
    earliest = min(expiries) if expiries else None
    return {'tokens': len(rows), 'decoded': len(expiries), 'lifetimeSeconds': min(spans) if spans else None,
            'earliestExpiresAt': earliest, 'coversUntil': covers_until, 'renewal': 'client' if renews else 'none',
            'outlivesToken': None if covers_until is None else (earliest is None or len(expiries) < len(rows) or earliest < covers_until)}


def attach(rows, base, concurrency=1, *, timeout=60, deadline=None, covers_until=None, renews=False):
    """Return the rows with a `jwt` field, in roster order.

    With `covers_until` and no client renewal, a JWT that expires (or cannot be read) before
    `covers_until` refuses the run before load."""
    def token(row):
        if covers(row, covers_until):
            return row['jwt']
        seconds = min(timeout, deadline-time.time()) if deadline is not None else timeout
        if seconds <= 0:
            raise TimeoutError('M7_JWT_SETUP_DEADLINE')
        return exchange(base, row, seconds)
    with ThreadPoolExecutor(max_workers=max(1, min(int(concurrency), len(rows) or 1))) as pool:
        tokens = list(pool.map(token, rows))
    result = [{**row, 'jwt': token} for row, token in zip(rows, tokens)]
    if covers_until is not None and not renews and lifetime(result, covers_until)['outlivesToken']:
        raise RuntimeError('M7_JWT_LIFETIME_SHORTER_THAN_RUN')
    return result


def write(path, rows):
    """Private file: tokens and JWTs are credentials."""
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(rows, stream, separators=(',', ':'))
    return path


if __name__ == '__main__':
    source, base, concurrency, output = sys.argv[1:5]
    write(output, attach(json.loads(Path(source).read_text()), base, int(concurrency)))
