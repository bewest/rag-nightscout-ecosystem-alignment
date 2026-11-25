"""Replay the byte-identical synthetic seed through the prepaid product API."""
from collections import defaultdict
from decimal import Decimal
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
from time import sleep, time
from urllib.parse import quote, urlsplit

from .fixture import verify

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


def compare(expected, logical, roster, manifest):
    exposed = {tenant['id'] for tenant in roster}
    if set(logical) - exposed:
        raise ValueError('Unexpected tenant in independent storage census')
    for site in manifest['tenants']:
        slot = site['slot']
        seen = logical.get(roster[site['ordinal']]['id'], {})
        authored = expected[slot]
        entries = '|'.join(row for _, row in sorted(authored['entryFingerprint'])).encode()
        values = {'entriesMd5': hashlib.md5(entries).hexdigest(),
                  **{c: authored['counts'][c] for c in DOMAINS},
                  **{k: authored[k] for k in ('dsBattery', 'insulinX100', 'carbs')}}
        for name, value in values.items():
            if seen.get(name, 0) != value:
                raise ValueError(f'Storage readback mismatch for slot {slot}, {name}: {seen.get(name, 0)} vs {value}')


def replay(fixture, days, tenants, base, until, output, *, census, entry_fields, checkpoint, writer=send):
    fixture = Path(fixture)
    manifest = json.loads((fixture / 'manifest.json').read_text())
    integrity = verify(fixture)
    if days not in manifest['depths'] or len(tenants) != len(manifest['tenants']):
        raise ValueError('Matched fixture depth or roster mismatch')
    roster = sorted(tenants, key=lambda v: v['host'])
    expected = defaultdict(lambda: {'counts': defaultdict(int), 'entryFingerprint': [],
                                    'dsBattery': 0, 'insulinX100': 0, 'carbs': 0})
    submitted = hashlib.sha256()
    stages = ['initial']
    if census():
        raise ValueError('Expected an empty synthetic history fixture')
    checkpoint('initial')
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
    logical = census()
    compare(expected, logical, roster, manifest)
    digest = submitted.hexdigest()
    if digest != integrity['depthSha256'][days]:
        raise ValueError('Selected fixture arrivals did not reconcile')
    return {'verdict': 'PASS', 'history': manifest['spec'], 'days': days,
            'logicalSha256': digest, 'recentSha256': integrity['recentSha256'],
            'documents': integrity['documents'][days], 'readback': 'INDEPENDENT', 'stages': stages,
            'collections': {c: {'rows': sum(v['counts'][c] for v in expected.values())} for c in DOMAINS}}
