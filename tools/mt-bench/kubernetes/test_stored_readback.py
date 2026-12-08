"""The runner's SQL on the one schema, through a real PostgreSQL: stored-count readback, its oracle control, and every
read the scorer sends.

Needs NS_PG_DOCKER: a PostgreSQL 16 container holding a restored one-schema fixture (fixture-files/restore-local.sh with
FIXTURE_KEEP=1; database nightscout_compose_test). The test adds run-marked rows for three roster tenants and removes
them; it leaves the fixture's own rows alone."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import kube_adapter as k
import write_outcomes as outcomes

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / 'connectors')]
CONTAINER = os.environ.get('NS_PG_DOCKER')
RUN = 'readback-run'
CONSUMER = 'evaluator-compose-demo-completed'
COMPLETION = {'kind': 'evaluator-work-v2', 'consumer': CONSUMER, 'writerDriven': True}
# Seeded per tenant: (entries, probe entries, device status, treatments), all stamped at or after SINCE.
SEED = (5, 2, 4, 3)


def psql(text, read_only=False):
    data = ('BEGIN READ ONLY;\n' + text + '\nROLLBACK;\n') if read_only else text
    run = subprocess.run(['docker', 'exec', '-i', CONTAINER, 'psql', '-X', '-qAt', '-F', '\t', '-v', 'ON_ERROR_STOP=1',
                          '-U', 'postgres', '-d', 'nightscout_compose_test'], input=data.encode(), capture_output=True)
    if run.returncode:
        raise RuntimeError(run.stderr.decode()[-600:])
    return run.stdout.decode()


def read(query):
    return psql(query, read_only=True)


def label(kind, value):
    return f"nightscout.intern_storage_label('{kind}', '{value}')"


def entry(tenant, n, marker, at, salt=''):
    return (f"INSERT INTO nightscout.entries_rows (object_id, date, sgv, type, device, srv_modified, srv_created) "
            f"SELECT decode(substr(md5('{RUN}{marker}{salt}' || g::text || '{tenant}'), 1, 24), 'hex'), {at} + g, 100 + g, "
            f"(SELECT type FROM nightscout.entries_rows WHERE tenant = nightscout.storage_tenant_key() AND type IS NOT NULL LIMIT 1), "
            f"{label('device', marker)}, {at} + g, {at} + g FROM generate_series(1, {n}) g;")


def bound(tenant, *statements):
    """Statements in one transaction with the tenant bound, as the product writes."""
    return '\n'.join(['BEGIN;', f"SELECT set_config('app.current_tenant_id', '{tenant}', true);", *statements, 'COMMIT;'])


def seed_sql(tenant, since):
    """Run-marked rows for one tenant."""
    entries, probes, statuses, treatments = SEED
    iso = k._iso_ms
    return bound(
        tenant, entry(tenant, entries, RUN, since + 60000), entry(tenant, probes, RUN + '-probe', since + 120000),
        *(f"INSERT INTO nightscout.devicestatus_rows (doc, day) VALUES (jsonb_build_object('_id', substr(md5('{RUN}ds{g}{tenant}'), 1, 24), "
          f"'device', '{RUN}', 'created_at', '{iso(since + 60000 + g)}', 'srvModified', {since + 60000 + g}), '{iso(since + 60000 + g)[:10]}');"
          for g in range(statuses)),
        f"INSERT INTO nightscout.treatments_rows (object_id, created_ms, entered_by, event_type, srv_modified, srv_created) "
        f"SELECT decode(substr(md5('{RUN}tx' || g::text || '{tenant}'), 1, 24), 'hex'), {since + 60000} + g, {label('enteredBy', RUN)}, "
        f"{label('eventType', 'Note')}, {since + 60000} + g, {since + 60000} + g FROM generate_series(1, {treatments}) g;")


def unseed_sql():
    markers = "('%s','%s-probe','%s-control')" % (RUN, RUN, RUN)
    return f"""BEGIN;
DELETE FROM nightscout.entries_rows e USING nightscout.storage_labels l WHERE l.label_key = e.device AND l.kind = 'device' AND l.value IN {markers};
DELETE FROM nightscout.treatments_rows e USING nightscout.storage_labels l WHERE l.label_key = e.entered_by AND l.kind = 'enteredBy' AND l.value IN {markers};
DELETE FROM nightscout.devicestatus_rows WHERE device IN {markers};
DELETE FROM nightscout.storage_labels WHERE value IN {markers};
DELETE FROM nightscout.devicestatus_days WHERE body = '\\x6b7273'::bytea;
COMMIT;"""


@unittest.skipUnless(CONTAINER, 'requires NS_PG_DOCKER (a restored one-schema fixture)')
class OneSchemaReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.since = int(read("SELECT floor(extract(epoch FROM clock_timestamp()) * 1000)::bigint;").strip()) - 600000
        ids = read('SELECT tenant_id::text FROM nightscout.storage_tenant_keys ORDER BY tenant_key;').split()
        cls.roster, cls.tenants = ids, ids[:3]
        psql(unseed_sql())
        for tenant in cls.tenants:
            psql(seed_sql(tenant, cls.since))

    @classmethod
    def tearDownClass(cls):
        psql(unseed_sql())

    def stored(self, since):
        with mock.patch.object(k, 'sql', lambda d, c, objects, query, client=None, timeout=None: read(query)), \
             mock.patch.object(k, 'table_read_seconds', lambda c: 60):
            return k.stored(None, {}, None, RUN, client=object(), since_ms=since)

    def test_counts_each_tenant_on_the_time_range_and_on_the_whole_table(self):
        entries, probes, statuses, treatments = SEED
        ranged = {t: {'entries': entries, 'probe': probes, 'devicestatus': statuses, 'treatments': treatments} for t in self.tenants}
        self.assertEqual(self.stored(self.since), ranged)
        self.assertEqual(self.stored(None), ranged)
        # A run-marked row stamped before the range is read only by the whole-table form.
        old = self.tenants[0]
        psql(bound(old, entry(old, 1, RUN, self.since - 3600000, 'old')))
        try:
            self.assertEqual(self.stored(self.since), ranged)
            self.assertEqual(self.stored(None), dict(ranged, **{old: dict(ranged[old], entries=entries + 1)}))
        finally:
            psql(f"DELETE FROM nightscout.entries_rows WHERE date < {self.since} AND object_id = "
                 f"decode(substr(md5('{RUN}{RUN}old1{old}'), 1, 24), 'hex');")

    def test_a_sealed_day_in_the_read_is_refused_unmeasured(self):
        day = k._iso_ms(self.since)[:10]
        psql("INSERT INTO nightscout.devicestatus_days (tenant, day, body, ids, count) SELECT tenant_key, '" + day +
             "', '\\x6b7273', ARRAY[decode(repeat('ab', 12), 'hex')], 1 FROM nightscout.storage_tenant_keys ORDER BY tenant_key LIMIT 1;")
        try:
            for since in (self.since, None):
                with self.assertRaises(k.Refused) as refused:
                    self.stored(since)
                self.assertEqual((str(refused.exception), refused.exception.verdict), ('K8S_DEVICESTATUS_SEALED_DAY_IN_READ', 'UNMEASURED'))
        finally:
            psql("DELETE FROM nightscout.devicestatus_days WHERE body = '\\x6b7273'::bytea;")
        self.assertEqual(set(self.stored(self.since)), set(self.tenants))

    def test_the_write_readback_names_each_stored_document(self):
        import accepted_inputs
        batches = (dict(tenants=self.tenants[:2]), dict(exclude=self.tenants[:2]))
        rows = {}
        for batch in batches:
            query = accepted_inputs.writer_queries(COMPLETION, RUN, inputs=outcomes.sql_inputs(self.since, **batch))[1]
            for line in read('SELECT * FROM (' + query.rstrip().removesuffix(';') + ') AS observed;').splitlines():
                row = json.loads(line)
                self.assertNotIn(row['tenant'], rows)
                rows[row['tenant']] = row
        self.assertEqual(set(rows), set(self.tenants))
        entries, probes, statuses, treatments = SEED
        for row in rows.values():
            by = {}
            for domain, marker, (key, detail), stamp in row['inputs']:
                by.setdefault((domain, marker), []).append((key, detail, stamp))
            self.assertEqual({key: len(v) for key, v in by.items()},
                             {('entries', RUN): entries, ('entries', RUN + '-probe'): probes, ('devicestatus', RUN): statuses,
                              ('treatments', RUN): treatments})
            self.assertEqual(sorted(by[('entries', RUN)])[0], (str(self.since + 60001), '', self.since + 60001))
            self.assertEqual(sorted(by[('treatments', RUN)])[0], (str(self.since + 60001), 'Note', self.since + 60001))
            self.assertEqual(sorted(by[('devicestatus', RUN)])[0], (k._iso_ms(self.since + 60000), '', self.since + 60000))
            self.assertEqual((row['phase'], row['generation']), ('active', 1))

    def verdict(self, out):
        """The C5(1) accepted-equals-stored reducer (m7-joined/discovery_counts.observe, as execute.accepted_writes calls
        it) over this database's stored counts and the seeded acknowledgements."""
        entries, probes, statuses, treatments = SEED
        n = len(self.tenants)
        metrics = {'writes_ok': {'count': n * (entries + statuses + treatments)}, 'writes_uncertain': {'count': 0},
                   'writes_ok{kind:entries}': {'count': n * entries}, 'writes_ok{kind:devicestatus}': {'count': n * statuses},
                   'writes_ok{kind:treatments}': {'count': n * treatments}}
        k.write(out / 'tenants.private.json', [{'id': t} for t in self.roster])
        k.write(out / 'fanout.json', {'probeWrites': {'byTenant': {t: probes for t in self.tenants}}})
        k.write(out / 'probe-accounting.json', {
            'version': 2, 'kind': 'm7-discovery-probe-accounting', 'runId': RUN, 'roster': self.roster, 'admissionsClosed': True,
            'attempts': n * probes, 'byTenant': {t: {'attempts': probes, 'accepted': probes, 'uncertain': 0, 'refused': 0, 'pending': 0}
                                                 for t in self.tenants}})
        facade = SimpleNamespace(document=k.document, write=k.write, stored=lambda *_: self.stored(self.since))
        try:
            findings, known = k.discovery_counts.observe(facade, out, out, RUN, metrics, ordinary_ids=self.tenants)
            return 'PASS' if known else 'UNMEASURED'
        except RuntimeError as error:
            return (error.verdict, str(error), error.oracleFindings['failures'])

    def test_the_stored_count_oracle_fails_when_one_row_leaves_the_run_and_passes_when_it_returns(self):
        sys.path.insert(0, str(HERE.parent / 'm7-joined'))
        import adapter as m7
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(self.verdict(out), 'PASS')
            for domain in ('entries', 'treatments', 'devicestatus'):
                moved = psql(m7.control_sql(domain, RUN, RUN + '-control'))
                try:
                    self.assertEqual(moved.splitlines().count('m7-count-control-victim'), 1, domain)
                    verdict, code, failures = self.verdict(out)
                    self.assertEqual((verdict, code), ('FAIL', 'M7_DISCOVERY_WRONG_DATA'), domain)
                    self.assertIn({'kind': 'domain-count-bound:' + domain}, failures)
                finally:
                    psql(m7.control_sql(domain, RUN, RUN + '-control', restore=True))
                self.assertEqual(self.verdict(out), 'PASS', domain)
        self.assertEqual(read("SELECT count(*) FROM nightscout.storage_labels WHERE value = '" + RUN + "-control';").strip(), '0')

    def test_every_read_the_scorer_sends_runs_on_the_schema(self):
        import accepted_inputs
        import catchup_alarms
        import catchup_gate
        import plannable
        import progress_sql
        import stage
        gate = json.loads(read(catchup_gate.query(COMPLETION, 60)))
        self.assertEqual((gate['tenants'], set(gate)), (len(self.roster), {'readAtMs', 'tenants', 'overdue', 'pending', 'oldestPendingAgeMs'}))
        self.assertEqual(catchup_gate.decode(json.dumps(gate))['tenants'], len(self.roster))
        progress = progress_sql.decode(read(progress_sql.query(COMPLETION)), self.roster)
        self.assertEqual((len(progress['tenants']), progress['foreignActiveTenants']), (len(self.roster), 0))
        baseline = json.loads(read(accepted_inputs.writer_queries(COMPLETION, RUN)[0]))
        self.assertEqual(set(baseline['tenants']), set(self.roster))
        whole = [json.loads(line) for line in read(accepted_inputs.writer_queries(COMPLETION, RUN)[1]).splitlines()]
        self.assertEqual({row['tenant'] for row in whole}, set(self.tenants))
        self.assertEqual(json.loads(read(catchup_alarms.query(self.tenants))), [])
        self.assertEqual(read(plannable.first_alarm_query(self.since)).strip(), '-1')
        floors = dict(line.split('\t') for line in read(stage.floor_sql(self.roster)).splitlines())
        self.assertEqual(set(floors), set(self.roster))
        self.assertEqual(int(floors[self.tenants[0]]), self.since + 120000 + SEED[1])   # the newest reading: the last probe entry
        # The completion oracle's one-snapshot read (completed-oracle.cjs query), with the probe's stored readings.
        binding = {'kind': 'evaluator-work-v2', 'pair': {'core': 'a' * 40, 'deploy': 'b' * 40}, 'imageId': 'sha256:' + 'c' * 64,
                   'instrument': 'd' * 64}
        code = ("const o=require(process.argv[1]),[c,ids,m]=JSON.parse(process.argv[2]);"
                "console.log(o.query(o.source({inputTransport:'writer-driven',consumer:c},{completedOutput:{consumer:c}},JSON.parse(process.argv[3])),ids,m));")
        query = subprocess.check_output(['node', '-e', code, str(HERE.parent / 'm7-joined/completed-oracle.cjs'),
                                         json.dumps([CONSUMER.removesuffix('-completed'), self.tenants, RUN]), json.dumps(binding)], text=True)
        rows = [json.loads(line) for line in read(query).splitlines()]
        self.assertEqual({row['tenant'] for row in rows}, set(self.tenants))
        for row in rows:
            self.assertEqual(sorted(doc['date'] for doc in row['stored']), [self.since + 120000 + g for g in range(1, SEED[1] + 1)])
            self.assertEqual({(type(doc['srvModified']), len(doc['_id']), type(doc['sgv'])) for doc in row['stored']}, {(int, 24, int)})
            self.assertEqual((row['writer']['phase'], row['checkpointPresent']), ('active', True))


if __name__ == '__main__':
    unittest.main()
