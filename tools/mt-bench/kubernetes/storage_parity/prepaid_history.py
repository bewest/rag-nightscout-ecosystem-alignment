"""Receipt callback for a storage case using the standard prepaid lifecycle."""
from collections import defaultdict
import json
from pathlib import Path
import time

from .replay_postgres import replay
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

    receipt = replay(fixture, plan['days'], execute.roster(c), c['baseUrl'], until, out / 'arrivals.jsonl',
                     census=census, entry_fields=history.FIELDS, checkpoint=checkpoint)
    receipt.update(observedUnixMs=observed, eligibilityThroughUnixMs=observed + horizon,
                   rows=receipt['collections']['entries']['rows'])
    return receipt
