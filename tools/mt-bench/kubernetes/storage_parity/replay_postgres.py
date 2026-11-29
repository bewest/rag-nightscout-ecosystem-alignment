"""Replay the byte-identical synthetic seed through the prepaid product API."""
from collections import defaultdict
from decimal import Decimal
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
from time import sleep, time
from urllib.parse import quote, urlsplit

from .fixture import event_ms, verify

DOMAINS = ('entries', 'devicestatus', 'treatments', 'profile')


def send(base, tenant, route, body, until):
    """Same pre-processing refusal retry policy as populated_history.post."""
    address = urlsplit(base)
    if address.scheme != 'http' or address.hostname != '127.0.0.1' or not address.port:
        raise ValueError('Expected synthetic loopback edge')
    if not tenant['host'].endswith('.test'):
        raise ValueError('Expected synthetic tenant host')
    target = route + '?token=' + quote(tenant['token'], safe='')
    statuses = []
    for attempt in range(6):
        timeout = min(120, until - time())
        if timeout <= 0:
            raise TimeoutError('Fixture write deadline')
        connection = HTTPConnection(address.hostname, address.port, timeout=timeout)
        try:
            connection.request('POST', target, body=body,
                               headers={'Host': tenant['host'], 'Content-Type': 'application/json'})
            response = connection.getresponse()
            statuses.append(response.status)
            response.read()
        except OSError:
            # A transport exception may follow a successful write. Preserve uncertainty instead of retrying it.
            raise RuntimeError('Fixture writer connection interrupted') from None
        finally:
            connection.close()
        if 200 <= statuses[-1] < 300 or statuses[-1] not in (429, 503) or attempt == 5:
            return statuses
        sleep(min(2 ** attempt, max(0, until - time())))
    raise RuntimeError('Fixture writer retry exhausted')


def authored(census, collection, docs, entry_fields):
    if collection == 'entries':
        for doc in docs:
            census['entryFingerprint'].append((doc['date'], ','.join(str(doc[key]) for key in entry_fields)))
    if collection == 'devicestatus':
        census['dsBattery'] += sum(doc['uploader']['battery'] for doc in docs)
    if collection == 'treatments':
        census['insulinX100'] += sum(int(Decimal(str(doc.get('insulin', 0))) * 100) for doc in docs)
        census['carbs'] += sum(doc.get('carbs', 0) for doc in docs)
    census['counts'][collection] += len(docs)
    if collection != 'profile':
        stamps = [event_ms(collection, doc) for doc in docs]
        low, high = census['bounds'].get(collection, (min(stamps), max(stamps)))
        census['bounds'][collection] = [min(low, *stamps), max(high, *stamps)]


def authored_values(expected, roster, manifest):
    """The seed's own account of each tenant, keyed by tenant id: counts, checked sums and time bounds."""
    values = {}
    for site in manifest['tenants']:
        authored = expected[site['slot']]
        entries = '|'.join(row for _, row in sorted(authored['entryFingerprint'])).encode()
        values[roster[site['ordinal']]['id']] = {
            'slot': site['slot'], 'entriesMd5': hashlib.md5(entries).hexdigest(),
            **{c: authored['counts'][c] for c in DOMAINS},
            **{k: authored[k] for k in ('dsBattery', 'insulinX100', 'carbs')},
            'bounds': {c: authored['bounds'][c] for c in DOMAINS[:3] if c in authored['bounds']}}
    return values


def compare(values, logical):
    """The full logical census against the seed's account: every row's checked content."""
    if set(logical) - set(values):
        raise ValueError('Unexpected tenant in independent storage census')
    for tenant, authored in values.items():
        seen = logical.get(tenant, {})
        for name, value in authored.items():
            if name not in ('slot', 'bounds') and seen.get(name, 0) != value:
                raise ValueError(f'Storage readback mismatch for slot {authored["slot"]}, {name}: {seen.get(name, 0)} vs {value}')


def compare_witness(values, before, after):
    """The indexed witness against the seed's account: per tenant and domain, the rows added inside the seed's
    time range and, where the range was empty before the seed, its first and last time key."""
    for tenant, authored in values.items():
        for domain in DOMAINS:
            was, now = before.get(tenant, {}).get(domain, {}), after.get(tenant, {}).get(domain, {})
            if now.get('count', 0) - was.get('count', 0) != authored[domain]:
                raise ValueError(f'Storage witness mismatch for slot {authored["slot"]}, {domain} rows: '
                                 f'{now.get("count", 0) - was.get("count", 0)} vs {authored[domain]}')
            bounds = authored['bounds'].get(domain)
            if bounds and not was.get('count', 0) and [now.get('firstMs'), now.get('lastMs')] != bounds:
                raise ValueError(f'Storage witness mismatch for slot {authored["slot"]}, {domain} time range: '
                                 f'{[now.get("firstMs"), now.get("lastMs")]} vs {bounds}')


def replay(fixture, days, tenants, base, until, output, *, census, entry_fields, checkpoint, writer=send, witness=None):
    """Write the selected depth and verify it before load.

    With WITNESS (a callable returning per-tenant, per-domain count and first/last time key from the existing
    indexes), the verification that holds up the load is that witness against the seed's own account, on top of
    a 2xx receipt and a body digest for every batch. The census that reads every row is then the caller's to
    run after the load (`attest`), from the `authored` values returned here. If the witness disagrees or cannot
    be read, the census decides here, as it did before."""
    fixture = Path(fixture)
    manifest = json.loads((fixture / 'manifest.json').read_text())
    integrity = verify(fixture)
    if days not in manifest['depths'] or len(tenants) != len(manifest['tenants']):
        raise ValueError('Matched fixture depth or roster mismatch')
    roster = sorted(tenants, key=lambda v: v['host'])
    expected = defaultdict(lambda: {'counts': defaultdict(int), 'entryFingerprint': [], 'bounds': {},
                                    'dsBattery': 0, 'insulinX100': 0, 'carbs': 0})
    submitted = hashlib.sha256()
    stages = ['initial']
    if census():
        raise ValueError('Expected an empty synthetic history fixture')
    checkpoint('initial')
    before = failure = None
    if witness:
        try:
            before = witness()
        except Exception as error:
            failure = type(error).__name__ + ': ' + str(error)[:300]
    previous_kind = None
    with (fixture / 'arrivals.jsonl').open('rb') as source, output.open('x') as receipt:
        for raw in source:
            batch = json.loads(raw)
            if batch['minDays'] > days:
                continue
            slot = batch['slot']
            site = manifest['tenants'][slot]
            if previous_kind and site['kind'] != previous_kind:
                checkpoint(previous_kind)
                stages.append(previous_kind)
            previous_kind = site['kind']
            route = batch['route']
            collection = route.rsplit('/', 1)[-1]
            if collection not in DOMAINS or route != '/api/v1/' + collection:
                raise ValueError('Unexpected synthetic write route')
            docs = batch['body'] if collection != 'profile' else [batch['body']]
            body = raw.split(b',"body":', 1)[1][:-2]
            if hashlib.sha256(body).hexdigest() != batch['bodySha256']:
                raise ValueError(f'Input checksum mismatch at batch {batch["sequence"]}')
            begin = time()
            statuses = writer(base, roster[site['ordinal']], route, body, until)
            receipt.write(json.dumps({'sequence': batch['sequence'], 'slot': slot, 'route': route,
                                      'documents': len(docs), 'bodySha256': batch['bodySha256'],
                                      'statuses': statuses, 'elapsedMs': round((time() - begin) * 1000, 2)}) + '\n')
            receipt.flush()
            if not 200 <= statuses[-1] < 300:
                raise RuntimeError(f'HTTP refused batch {batch["sequence"]} with status {statuses[-1]}')
            submitted.update(raw)
            authored(expected[slot], collection, docs, entry_fields)
    checkpoint(previous_kind)
    stages.append(previous_kind)
    digest = submitted.hexdigest()
    if digest != integrity['depthSha256'][days]:
        raise ValueError('Selected fixture arrivals did not reconcile')
    values = authored_values(expected, roster, manifest)
    receipt = {'verdict': 'PASS', 'history': manifest['spec'], 'days': days,
               'logicalSha256': digest, 'recentSha256': integrity['recentSha256'],
               'documents': integrity['documents'][days], 'stages': stages,
               'collections': {c: {'rows': sum(v['counts'][c] for v in expected.values())} for c in DOMAINS}}
    if before is not None:
        try:
            compare_witness(values, before, witness())
        except Exception as error:
            failure = type(error).__name__ + ': ' + str(error)[:300]
    if witness and failure is None:
        receipt.update(readback='INDEXED_WITNESS', attestation='DEFERRED')
    else:
        compare(values, census())
        receipt.update(readback='INDEPENDENT', **({'witnessUnavailable': failure} if failure else {}))
    return receipt, values


def attest(values, census):
    """The read of every seeded row, off the path to the load: the same comparison `replay` made before it."""
    compare(values, census())
    return {'verdict': 'PASS', 'readback': 'INDEPENDENT', 'tenants': len(values)}
