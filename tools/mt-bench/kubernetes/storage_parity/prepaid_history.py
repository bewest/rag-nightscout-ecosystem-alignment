"""Receipt callback for a storage case using the standard prepaid lifecycle."""
from collections import defaultdict
import json
from pathlib import Path
import re
import time

from .replay_postgres import DOMAINS, attest, replay
from .kubernetes_seal import seal

HERE = Path(__file__).resolve().parent


def tables(sql):
    rows = sql("""SELECT c.relname, n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
      WHERE c.relkind IN ('r','p','v') AND n.nspname LIKE 'nsdemo%'
        AND c.relname IN ('entries','devicestatus','treatments','profile');""")
    result = {}
    for line in rows.splitlines():
        name, schema = line.split('\t')
        if name in result or not schema.replace('_', '').isalnum():
            raise ValueError('Ambiguous clinical logical relation')
        result[name] = f'"{schema}"."{name}"'
    if set(result) != {'entries', 'devicestatus', 'treatments', 'profile'}:
        raise ValueError('Missing clinical logical relation')
    return result


EXPECTED = 'seed-authored.json'
ATTESTATION = 'fixture-attestation.json'
DAY_MS = 86_400_000


def witness(sql, tables, tenants, low_ms, high_ms):
    """Per tenant and clinical domain, the rows whose time key is in (LOW_MS, HIGH_MS] with the first and last
    key, read from (tenant_id, "date") and (tenant_id, created_at); profile rows are counted per tenant.
    No statement reads a document, so a sealed device status costs the same as a live one."""
    import history_continuation
    from datetime import datetime
    ids = sorted(tenants)
    if not ids or not all(re.fullmatch('[0-9a-f-]{36}', ident) for ident in ids):
        raise ValueError('Storage witness needs synthetic tenant ids')
    roster = ','.join(f"('{ident}'::uuid)" for ident in ids)
    found = {ident: {} for ident in ids}
    for domain in DOMAINS[:3]:
        column, literal = history_continuation.TIME_KEY[domain]
        rows = sql(f"""SELECT b.id::text, t.n, t.lo::text, t.hi::text FROM (VALUES {roster}) b(id) CROSS JOIN LATERAL (
            SELECT count(*) AS n, min(d.{column}) AS lo, max(d.{column}) AS hi FROM {tables[domain]} d
            WHERE d.tenant_id=b.id AND d.{column} > {literal(low_ms)} AND d.{column} <= {literal(high_ms)}) t;""")
        for line in rows.splitlines():
            ident, count, low, high = line.split('\t')
            stamp = int if domain == 'entries' else lambda text: round(datetime.fromisoformat(text).timestamp() * 1000)
            found[ident][domain] = {'count': int(count), **({'firstMs': stamp(low), 'lastMs': stamp(high)} if int(count) else {})}
    listed = ','.join(f"'{ident}'::uuid" for ident in ids)
    for line in sql(f"SELECT tenant_id::text, count(*) FROM {tables['profile']} WHERE tenant_id IN ({listed}) GROUP BY tenant_id;").splitlines():
        ident, count = line.split('\t')
        found[ident]['profile'] = {'count': int(count)}
    return found


def attestation(d, c, objects, client, *, k, now=time.time):
    """After the load: read every seeded row once and compare it with what the seed wrote.

    PASS and FAIL are measurements. A read that does not finish inside the work grant leaves the fixture's
    content attested by its write receipts and the indexed witness only, and says so (UNMEASURED)."""
    out = d / 'experiment'
    authored = json.loads((out / EXPECTED).read_text())
    started = now()
    try:
        import looping_history_v2
        remaining = k.timestamp(c['deadlines']['workUntil']) - started
        if remaining < 5:
            raise TimeoutError('no work grant left for the seeded-row census')

        def sql(query):
            return k.sql(d, c, objects, query, client, timeout=max(1, min(k.table_read_seconds(c), int(remaining - (now() - started)))))

        result = attest(authored['values'], lambda: looping_history_v2.census(sql, tables(sql), authored['observedUnixMs'], authored['horizonMs']))
    except ValueError as error:
        result = {'verdict': 'FAIL', 'code': 'K8S_SEED_ATTESTATION_MISMATCH', 'detail': str(error)[:300]}
    except Exception as error:
        result = {'verdict': 'UNMEASURED', 'code': 'K8S_SEED_ATTESTATION_UNREAD', 'detail': type(error).__name__ + ': ' + str(error)[:300]}
    result.update(logicalSha256=authored['logicalSha256'], elapsedSeconds=round(now() - started, 3))
    k.write(out / ATTESTATION, result)
    return result


def history_receipt(d, c, objects, client, plan_file, *, k, execute, history):
    """Use the original authority, grant, workload, and cleanup with the storage corpus."""
    plan = json.loads(Path(plan_file).read_bytes())
    if (plan['runId'], plan['namespace']) != (c['runId'], c['namespace']) or not c['namespace'].startswith('ns-synth-sp-'):
        raise ValueError('Storage plan names a different case')
    if plan['pair'] != c['pins']['pair'] or c.get('restoredHistory'):
        raise ValueError('Storage plan source pair or database mode mismatch')
    fixture = Path(plan['fixture']).resolve()
    manifest = json.loads((fixture / 'manifest.json').read_text())
    if c['history'] != manifest['spec'] or plan['arrivalSha256'] != manifest['arrivalSha256']:
        raise ValueError('Storage arrival stream and supplied history profile disagree')
    until = k.timestamp(c['deadlines']['workUntil'])
    observed = int(time.time() * 1000)
    horizon = max(history.window(c['workload']) * 1000, int(until * 1000) - observed)
    if not manifest['spec']['anchorUnixMs'] <= observed or observed + horizon > history.eligible_through_ms(manifest['spec']):
        raise ValueError('Storage case is outside its shared clinical window')

    def sql(query):
        return k.sql(d, c, objects, query, client, timeout=k.table_read_seconds(c))

    measured_tables = tables(sql)
    roster = sorted(execute.roster(c), key=lambda row: row['host'])
    by_kind = defaultdict(list)
    for site in manifest['tenants']:
        by_kind[site['kind']].append(roster[site['ordinal']]['id'])
    import looping_history_v2

    def census():
        return looping_history_v2.census(sql, measured_tables, observed, horizon)

    raw_measure = (HERE / 'postgres-allocation.sql').read_text().split('WITH relations AS', 1)[1].rstrip().removesuffix(';')
    measure = 'SELECT (WITH relations AS' + raw_measure + ');'
    out = d / 'experiment'

    def capture(label):
        for attempt in range(5):
            report = json.loads(sql(measure))
            if not report['ownerReconciliationDiffs']:
                k.write(out / ('allocation-' + label + '.json'), report)
                return
            k.write(out / f'allocation-reconcile-{label}-{attempt + 1}.json', report)
            time.sleep(.4 * (attempt + 1))
        raise ValueError('Physical relation allocation failed reconciliation')

    def checkpoint(label):
        # The baseline and candidate share the read meter. The candidate's operator runs its bounded
        # shipping sealer before the cohort's scored allocation so all older structures are charged.
        if plan['runId'].startswith('sp-cand-') and label != 'initial':
            capture('before-seal-' + label)
            result = seal(client, c, plan, label, by_kind[label], until)
            k.write(out / ('sealed-' + label + '.json'), result)
        capture(label)

    anchor = manifest['spec']['anchorUnixMs']
    # The fixture's own depth rule (fixture.verify): every event is in (anchor - days, anchor + 2 s].
    seeded = [row['id'] for row in roster]

    def indexed():
        return witness(sql, measured_tables, seeded, anchor - plan['days'] * DAY_MS, anchor + 2_000)

    receipt, values = replay(fixture, plan['days'], execute.roster(c), c['baseUrl'], until, out / 'arrivals.jsonl',
                             census=census, entry_fields=history.FIELDS, checkpoint=checkpoint, witness=indexed)
    if receipt.get('attestation') == 'DEFERRED':
        k.write(out / EXPECTED, {'values': values, 'observedUnixMs': observed, 'horizonMs': horizon,
                                 'logicalSha256': receipt['logicalSha256']})
    receipt.update(observedUnixMs=observed, eligibilityThroughUnixMs=observed + horizon,
                   rows=receipt['collections']['entries']['rows'])
    return receipt
