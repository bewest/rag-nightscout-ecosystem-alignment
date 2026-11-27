"""A seeded case's own verification cannot take the load's work grant (2026-11-25).

Storage case sp-cand-60d-b seeded 405,181 documents, read every one back for 334 s and reached the native
driver with 583 s of a 4,716 s grant; the driver needs 600 s. Three properties are held here:

- the storage replay verifies before load with per-tenant, per-domain counts and first/last time keys, and the
  read of every row runs only when asked for afterwards;
- the witness SQL counts the seed's range on a real PostgreSQL without reading a document
  (SEED_WITNESS_PSQL, the psql command of a disposable server, such as
  `docker exec -i NAME psql -U postgres`; skipped without it);
- the derived grant and the case preflight include the seed, from the planned document count.
"""
import hashlib
import json
import os
import shlex
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined')]

import budget
import populated_history as h
import preflight
from storage_parity import prepaid_history, replay_postgres

ANCHOR = 1_795_564_500_000
SPEC_60D = {'mode': 'synthetic-history-looping-2d-v2', 'anchorUnixMs': ANCHOR, 'seed': 20261131, 'cgmOnlyPercent': 25,
            'cgmOnlyWithoutProfilePercent': 50, 'deepHistoryTenants': 0, 'deepHistoryDays': 90, 'phaseSpreadMs': 299000,
            'historyDays': 60}
TENANTS = [{'id': '00000000-0000-4000-8000-00000000000%d' % i, 'host': 't%d.test' % i, 'token': 'x'} for i in range(2)]


# The point's own components (attach, JWT setup, load, the 180 s drain bound, export, viewer prime).
POINT_SECONDS = 1176


def profile(history=SPEC_60D, tenants=8, **phases):
    return {'history': history, 'population': {'provisionedTenants': tenants, 'ordinaryRosterTenants': tenants},
            'phases': dict({'workSeconds': POINT_SECONDS, 'accessSetupSeconds': 60}, **phases),
            'workload': {'loadSeconds': 300, 'setupSeconds': 60, 'jwtSetupConcurrency': 16,
                         'logicalPollingClients': tenants, 'pointId': 'storage-parity'}}


def fixture(directory):
    """Two tenants, one day each of five-minute entries and device statuses, one treatment and one profile."""
    lines, counts = [], {}
    for slot in range(2):
        stamps = [ANCHOR - slot * 1000 - i * 300_000 for i in range(288)]
        bodies = [('entries', [{'date': ms, 'sgv': 100 + i % 50, 'type': 'sgv', 'device': 'seed', 'direction': 'Flat',
                                'dateString': h._iso(ms)} for i, ms in enumerate(stamps)]),
                  ('devicestatus', [{'created_at': h._iso(ms), 'device': 'seed', 'uploader': {'battery': 50 + i % 40}}
                                    for i, ms in enumerate(stamps)]),
                  ('treatments', [{'created_at': h._iso(stamps[10]), 'eventType': 'Meal Bolus', 'insulin': 1.25, 'carbs': 20}]),
                  ('profile', {'defaultProfile': 'Default', 'startDate': h._iso(stamps[-1])})]
        for collection, body in bodies:
            encoded = json.dumps(body)
            head = {'sequence': len(lines), 'slot': slot, 'minDays': 2, 'route': '/api/v1/' + collection,
                    'bodySha256': hashlib.sha256(encoded.encode()).hexdigest()}
            lines.append(json.dumps(head)[:-1] + ',"body":' + encoded + '}\n')
            counts[slot, collection] = len(body) if collection != 'profile' else 1
    (directory / 'arrivals.jsonl').write_text(''.join(lines))
    manifest = {'spec': dict(SPEC_60D, historyDays=2), 'depths': [2, 14, 60],
                'tenants': [{'slot': slot, 'ordinal': slot, 'kind': 'loop'} for slot in range(2)]}
    (directory / 'manifest.json').write_text(json.dumps(manifest))
    submitted = hashlib.sha256(''.join(lines).encode()).hexdigest()
    return {'depthSha256': {2: submitted}, 'recentSha256': submitted, 'documents': {2: sum(counts.values())}}, counts


class Store:
    """What the witness and the census would read: rows by tenant and domain, filled by the fake writer."""

    def __init__(self):
        self.rows = {tenant['id']: {name: [] for name in replay_postgres.DOMAINS} for tenant in TENANTS}
        self.censuses = self.witnesses = 0

    def write(self, base, tenant, route, body, until):
        docs = json.loads(body)
        self.rows[tenant['id']][route.rsplit('/', 1)[1]] += docs if isinstance(docs, list) else [docs]
        return [200]

    def witness(self):
        self.witnesses += 1
        found = {}
        for tenant, domains in self.rows.items():
            found[tenant] = {'profile': {'count': len(domains['profile'])}}
            for name in replay_postgres.DOMAINS[:3]:
                stamps = [replay_postgres.event_ms(name, doc) for doc in domains[name]]
                found[tenant][name] = {'count': len(stamps), **({'firstMs': min(stamps), 'lastMs': max(stamps)} if stamps else {})}
        return found

    def census(self):
        self.censuses += 1
        measured = {}
        for tenant, domains in self.rows.items():
            if not any(domains.values()):
                continue
            entries = sorted(domains['entries'], key=lambda doc: doc['date'])
            text = '|'.join(','.join(str(doc[key]) for key in h.FIELDS) for doc in entries)
            measured[tenant] = {'entries': len(entries), 'entriesMd5': hashlib.md5(text.encode()).hexdigest(),
                                'devicestatus': len(domains['devicestatus']),
                                'dsBattery': sum(doc['uploader']['battery'] for doc in domains['devicestatus']),
                                'treatments': len(domains['treatments']),
                                'insulinX100': sum(round(doc.get('insulin', 0) * 100) for doc in domains['treatments']),
                                'carbs': sum(doc.get('carbs', 0) for doc in domains['treatments']),
                                'profile': len(domains['profile'])}
        return measured


class ViewerPrimeGrant(unittest.TestCase):
    def test_measured_first_frames_extend_the_planning_grant(self):
        case = profile(tenants=5000, viewerPrimeMeasuredMs=513332)
        case['workload'].update(logicalPollingClients=13000, viewerSetup={'mix': {
            'seed': 20261123, 'shares': [[0,10], [1,20], [2,40], [4,20], [8,10]]}})
        prime = lambda: budget.point(case)['components']['viewerPrime']
        self.assertEqual(prime()['seconds'], 642)
        self.assertEqual(prime()['from']['planningSocketsPerSecond'], 30.993)
        case['phases']['viewerPrimeMeasuredMs'] = 100
        self.assertEqual(prime()['seconds'], 420)
        del case['phases']['viewerPrimeMeasuredMs']
        self.assertEqual(prime()['seconds'], 420)
        case['workload']['logicalPollingClients'] = 0
        case['workload'].pop('viewerSetup')
        case['phases']['viewerPrimeMeasuredMs'] = 513332
        self.assertEqual(prime()['seconds'], 0, 'a storage-and-latency case has no viewer prime, measured or not')
        case['workload'].update(logicalPollingClients=13000)
        for bad in (True, 0, -1, '313332'):
            case['phases']['viewerPrimeMeasuredMs'] = bad
            with self.assertRaisesRegex(budget.Refused, 'K8S_VIEWER_PRIME_MEASUREMENT'):
                prime()


class Replay(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name)
        self.integrity, self.counts = fixture(self.directory)
        self.store = Store()
        patch = mock.patch.object(replay_postgres, 'verify', return_value=self.integrity)
        patch.start()
        self.addCleanup(patch.stop)

    def run_replay(self, name='arrivals-out.jsonl', **options):
        options.setdefault('witness', self.store.witness)
        options.setdefault('writer', self.store.write)
        return replay_postgres.replay(self.directory, 2, TENANTS, 'http://127.0.0.1:1', 0, self.directory / name,
                                      census=self.store.census, entry_fields=h.FIELDS, checkpoint=lambda label: None,
                                      **options)

    def test_the_witness_verifies_before_load_and_the_census_is_deferred(self):
        receipt, values = self.run_replay()
        self.assertEqual((receipt['verdict'], receipt['readback'], receipt['attestation']), ('PASS', 'INDEXED_WITNESS', 'DEFERRED'))
        # One census proves the fixture empty before the first write. None follows the last write.
        self.assertEqual((self.store.censuses, self.store.witnesses), (1, 2))
        self.assertEqual(values[TENANTS[1]['id']]['bounds']['entries'], [ANCHOR - 1000 - 287 * 300_000, ANCHOR - 1000])
        # After the load the same values pass the read of every row, including after a JSON round trip.
        self.assertEqual(replay_postgres.attest(json.loads(json.dumps(values)), self.store.census)['verdict'], 'PASS')
        self.assertEqual(self.store.censuses, 2)

    def test_the_deferred_census_still_refuses_changed_content(self):
        _, values = self.run_replay()
        self.store.rows[TENANTS[0]['id']]['entries'][5]['sgv'] += 1   # same count and time range: only content differs
        replay_postgres.compare_witness(values, {}, self.store.witness())
        with self.assertRaisesRegex(ValueError, 'Storage readback mismatch for slot 0, entriesMd5'):
            replay_postgres.attest(values, self.store.census)

    def test_a_lost_row_or_a_moved_boundary_fails_the_witness(self):
        _, values = self.run_replay()
        seen = self.store.witness()
        seen[TENANTS[1]['id']]['devicestatus']['count'] -= 1
        with self.assertRaisesRegex(ValueError, 'slot 1, devicestatus rows: 287 vs 288'):
            replay_postgres.compare_witness(values, {}, seen)
        seen = self.store.witness()
        seen[TENANTS[0]['id']]['entries']['firstMs'] += 300_000
        with self.assertRaisesRegex(ValueError, 'slot 0, entries time range'):
            replay_postgres.compare_witness(values, {}, seen)

    def test_rows_present_before_the_seed_are_subtracted(self):
        primer = {'date': ANCHOR - 5, 'sgv': 99, 'type': 'sgv', 'device': 'primer', 'direction': 'Flat', 'dateString': h._iso(ANCHOR - 5)}
        self.store.rows[TENANTS[0]['id']]['entries'].append(primer)
        self.store.census = lambda: {}   # the census counts the fixture's marker only: a primer row is not in it
        receipt, values = self.run_replay()
        self.assertEqual(receipt['readback'], 'INDEXED_WITNESS')
        # Without the reading taken before the seed, the same rows are one too many.
        with self.assertRaisesRegex(ValueError, 'slot 0, entries rows: 289 vs 288'):
            replay_postgres.compare_witness(values, {}, self.store.witness())

    def test_a_disagreeing_or_unreadable_witness_falls_back_to_the_census_before_load(self):
        def short():
            seen = Store.witness(self.store)
            if self.store.witnesses == 2:
                seen[TENANTS[0]['id']]['treatments']['count'] = 0
            return seen
        receipt, _ = self.run_replay(witness=short)
        self.assertEqual(receipt['readback'], 'INDEPENDENT')
        self.assertNotIn('attestation', receipt)
        self.assertIn('treatments rows: 0 vs 1', receipt['witnessUnavailable'])
        self.assertEqual(self.store.censuses, 2)
        self.store = Store()

        def broken():
            raise RuntimeError('K8S_SQL_READ_ONLY')
        receipt, _ = self.run_replay('second.jsonl', witness=broken)
        self.assertEqual((receipt['readback'], self.store.censuses), ('INDEPENDENT', 2))
        # The census still decides: content the seed did not write is refused before load.
        self.store = Store()

        def corrupt(base, tenant, route, body, until):
            return self.store.write(base, tenant, route, body.replace(b'"battery": 50', b'"battery": 51'), until)
        with self.assertRaisesRegex(ValueError, 'dsBattery'):
            self.run_replay('third.jsonl', witness=broken, writer=corrupt)

    def test_without_a_witness_the_census_runs_as_before(self):
        receipt, _ = self.run_replay(witness=None)
        self.assertEqual((receipt['readback'], self.store.censuses), ('INDEPENDENT', 2))


class Attestation(unittest.TestCase):
    """prepaid_history.attestation: the after-load read, its three verdicts and the file it leaves."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.d = Path(scratch.name)
        (self.d / 'experiment').mkdir()
        self.values = {TENANTS[0]['id']: {'slot': 0, 'entries': 2, 'entriesMd5': 'a', 'devicestatus': 0, 'treatments': 0,
                                           'profile': 0, 'dsBattery': 0, 'insulinX100': 0, 'carbs': 0, 'bounds': {}}}
        (self.d / 'experiment' / prepaid_history.EXPECTED).write_text(json.dumps(
            {'values': self.values, 'observedUnixMs': ANCHOR, 'horizonMs': 0, 'logicalSha256': 'f' * 64}))

    def attest(self, measured, until=10_000.0):
        writes = {}
        k = mock.Mock()
        k.timestamp.return_value = until
        k.table_read_seconds.return_value = 900
        k.write.side_effect = lambda path, value: writes.update({Path(path).name: value})
        with mock.patch.object(prepaid_history, 'tables', return_value={}), \
                mock.patch('looping_history_v2.census', side_effect=measured):
            result = prepaid_history.attestation(self.d, {'deadlines': {'workUntil': 'x'}}, {}, None, k=k, now=lambda: 9_000.0)
        self.assertEqual(writes[prepaid_history.ATTESTATION], result)
        return result

    def test_pass_fail_and_unmeasured(self):
        good = {TENANTS[0]['id']: {'entries': 2, 'entriesMd5': 'a'}}
        self.assertEqual(self.attest(lambda *a: good)['verdict'], 'PASS')
        failed = self.attest(lambda *a: {TENANTS[0]['id']: {'entries': 1, 'entriesMd5': 'a'}})
        self.assertEqual((failed['verdict'], failed['code']), ('FAIL', 'K8S_SEED_ATTESTATION_MISMATCH'))

        def late(*a):
            raise subprocess.TimeoutExpired('kubectl', 900)
        self.assertEqual(self.attest(late)['verdict'], 'UNMEASURED')
        # No grant left: nothing is read, and the receipt says the content was not read back.
        spent = self.attest(lambda *a: self.fail('read after the work grant'), until=9_001.0)
        self.assertEqual((spent['verdict'], spent['code']), ('UNMEASURED', 'K8S_SEED_ATTESTATION_UNREAD'))


class Grant(unittest.TestCase):
    def test_planned_documents_are_the_generators_exact_count(self):
        self.assertEqual(budget.seed_documents(SPEC_60D, 8), 405181)   # sp-cand-60d-b's verified fixture
        self.assertIsNone(budget.seed_documents(h.BASELINE, 8))
        self.assertIsNone(budget.seed(profile(h.BASELINE)))
        self.assertIsNone(budget.seed(profile(), restored=True))

    def test_a_storage_replay_is_granted_its_writes_witness_and_deferred_census(self):
        seeded = budget.seed(profile(seedWriter='api-replay-v1'))
        parts = seeded['components']
        self.assertEqual((parts['write']['seconds'], parts['witness']['seconds'], parts['census']['seconds']), (4574, 60, 418))
        self.assertEqual((parts['census']['when'], seeded['beforeLoadSeconds'], seeded['seconds']), ('after load', 4634, 5052))
        plan = budget.grant([profile(seedWriter='api-replay-v1')], 0, at=0, history={}, seed=seeded)
        self.assertEqual(plan['workSeconds'], 5052 + plan['points'][0]['seconds'])
        self.assertEqual(plan['seed'], seeded)

    def test_any_other_fresh_history_is_granted_its_census_before_load(self):
        seeded = budget.seed(profile())
        self.assertEqual((seeded['components']['census']['when'], seeded['seconds'], seeded['beforeLoadSeconds']),
                         ('before load', 418, 418))
        self.assertEqual(budget.seed(profile(seedCensusSeconds=30))['seconds'], 30)


class CaseReplay(unittest.TestCase):
    """preflight.case on a prepared storage case: refused offline when the grant outside the points cannot
    hold the seed, admitted when it can."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.d = Path(scratch.name)

    def prepared(self, work_seconds, storage=True):
        write = lambda name, value: (self.d / name).write_text(json.dumps(value))
        write('environment.json', {'runId': 'sp-cand-60d-x', 'workDeadlineSeconds': work_seconds})
        write('lifecycle-input.json', {'candidate': {'app': 'registry.example.test/app@sha256:' + '1' * 64}})
        write('native-run-template.json', {'deadlines': {'workUntil': '2026-11-25T03:46:23Z'}})
        write('intent.json', {'profile': profile()})
        write('render.json', {})
        if storage:
            write('storage-case.json', {'days': 60})
        return preflight.case(self.d)

    def codes(self, report):
        return [refusal['code'] for refusal in report['refusals']]

    def test_the_grant_that_lost_the_attempt_is_refused_and_the_derived_one_is_admitted(self):
        lost = self.prepared(3600 + POINT_SECONDS)
        refusal = next(r for r in lost['refusals'] if r['code'] == 'K8S_SEED_GRANT_TOO_SHORT')
        self.assertEqual((refusal['givenSeconds'], refusal['neededSeconds'], refusal['documents']), (3600, 5052, 405181))
        self.assertEqual(lost['verdict'], 'REFUSED')
        needed = lost['derived']['neededWorkSeconds']
        self.assertEqual(needed, 5052 + POINT_SECONDS)
        self.assertNotIn('K8S_SEED_GRANT_TOO_SHORT', self.codes(self.prepared(needed)))
        self.assertIn('K8S_SEED_GRANT_TOO_SHORT', self.codes(self.prepared(needed - 1)))

    def test_a_fresh_case_without_a_storage_plan_needs_only_its_census(self):
        self.assertIn('K8S_SEED_GRANT_TOO_SHORT', self.codes(self.prepared(POINT_SECONDS + 417, storage=False)))
        self.assertNotIn('K8S_SEED_GRANT_TOO_SHORT', self.codes(self.prepared(POINT_SECONDS + 418, storage=False)))


SCHEMA = '''
CREATE SCHEMA nsdemo_w;
CREATE TABLE nsdemo_w.entries (tenant_id uuid NOT NULL, doc jsonb NOT NULL, "date" bigint GENERATED ALWAYS AS ((doc->>'date')::bigint) STORED);
CREATE INDEX entries_tenant_date ON nsdemo_w.entries (tenant_id, "date" ASC);
CREATE TABLE nsdemo_w.treatments (tenant_id uuid NOT NULL, doc jsonb NOT NULL, created_at text COLLATE "C" GENERATED ALWAYS AS (doc->>'created_at') STORED);
CREATE INDEX treatments_tenant_created_at ON nsdemo_w.treatments (tenant_id, created_at DESC);
CREATE TABLE nsdemo_w.devicestatus_rows (tenant_id uuid NOT NULL, doc jsonb NOT NULL, created_at text COLLATE "C" GENERATED ALWAYS AS (doc->>'created_at') STORED);
CREATE INDEX devicestatus_tenant_created_at ON nsdemo_w.devicestatus_rows (tenant_id, created_at DESC);
-- The sealed shape: reading doc through the view fails, so a witness that touched a document would error.
CREATE VIEW nsdemo_w.devicestatus AS SELECT r.tenant_id, (r.doc || jsonb_build_object('x', 1 / (length(r.doc::text) - length(r.doc::text)))) AS doc, r.created_at FROM nsdemo_w.devicestatus_rows r;
CREATE TABLE nsdemo_w.profile (tenant_id uuid NOT NULL, doc jsonb NOT NULL);
'''


@unittest.skipUnless(os.environ.get('SEED_WITNESS_PSQL'), 'SEED_WITNESS_PSQL is the psql command of a disposable PostgreSQL')
class WitnessSql(unittest.TestCase):
    """The witness statements on PostgreSQL, with the index definitions of core's v1 migrations and a view whose
    document cannot be read."""

    @classmethod
    def psql(cls, text):
        done = subprocess.run([*shlex.split(os.environ['SEED_WITNESS_PSQL']), '-X', '-qAt', '-F', '\t', '-v', 'ON_ERROR_STOP=1'],
                              input=text, capture_output=True, text=True, timeout=120)
        if done.returncode:
            raise RuntimeError(done.stderr[-400:])
        return done.stdout

    @classmethod
    def setUpClass(cls):
        cls.psql('DROP SCHEMA IF EXISTS nsdemo_w CASCADE;' + SCHEMA)
        a, b = TENANTS[0]['id'], TENANTS[1]['id']
        low = ANCHOR - 2 * 86_400_000
        rows = lambda table, tenant, key, stamps, form: ''.join(
            f"INSERT INTO nsdemo_w.{table} (tenant_id, doc) VALUES ('{tenant}', jsonb_build_object('{key}', {form(ms)}));" for ms in stamps)
        text = lambda ms: "'" + h._iso(ms) + "'"
        inside = [ANCHOR - i * 300_000 for i in range(100)]
        cls.psql(rows('entries', a, 'date', inside + [low, ANCHOR + 2_001, low - 5], str)        # three outside (low, high]
                 + rows('entries', b, 'date', inside[:7], str)
                 + rows('devicestatus_rows', a, 'created_at', inside[:50] + [ANCHOR + 2_000], text)
                 + rows('treatments', a, 'created_at', inside[3:5], text)
                 + f"INSERT INTO nsdemo_w.profile VALUES ('{a}', '{{}}'), ('{a}', '{{}}'), ('{b}', '{{}}');")
        cls.low = low

    def read(self, query):
        self.assertTrue(query.strip().startswith('SELECT '))   # adapter.sql admits nothing else
        return self.psql('BEGIN READ ONLY;\n' + query + '\nROLLBACK;\n')

    def test_counts_and_first_and_last_keys_come_from_the_seeds_range(self):
        tables = prepaid_history.tables(self.read)
        self.assertEqual(tables['devicestatus'], '"nsdemo_w"."devicestatus"')
        ids = [tenant['id'] for tenant in TENANTS]
        seen = prepaid_history.witness(self.read, tables, ids, self.low, ANCHOR + 2_000)
        self.assertEqual(seen[ids[0]], {'entries': {'count': 100, 'firstMs': ANCHOR - 99 * 300_000, 'lastMs': ANCHOR},
                                        'devicestatus': {'count': 51, 'firstMs': ANCHOR - 49 * 300_000, 'lastMs': ANCHOR + 2_000},
                                        'treatments': {'count': 2, 'firstMs': ANCHOR - 4 * 300_000, 'lastMs': ANCHOR - 3 * 300_000},
                                        'profile': {'count': 2}})
        self.assertEqual(seen[ids[1]], {'entries': {'count': 7, 'firstMs': ANCHOR - 6 * 300_000, 'lastMs': ANCHOR},
                                        'devicestatus': {'count': 0}, 'treatments': {'count': 0}, 'profile': {'count': 1}})

    def test_the_statements_use_the_time_indexes_and_never_the_documents(self):
        ids = [tenant['id'] for tenant in TENANTS]
        plans = []

        def explain(query):
            if 'LATERAL' in query:
                plans.append(self.psql('SET enable_seqscan=off;\nEXPLAIN (COSTS OFF) ' + query))
            return self.read(query)
        prepaid_history.witness(explain, prepaid_history.tables(self.read), ids, self.low, ANCHOR + 2_000)
        self.assertEqual(len(plans), 3)
        for plan, index in zip(plans, ('entries_tenant_date', 'devicestatus_tenant_created_at', 'treatments_tenant_created_at')):
            self.assertIn(index, plan)
            self.assertNotIn('Seq Scan on', plan)
        # Control: the view's document is unreadable, and the census that reads it fails where the witness passed.
        with self.assertRaisesRegex(RuntimeError, 'division by zero'):
            self.read('SELECT count(doc->>\'device\') FROM nsdemo_w.devicestatus;')


if __name__ == '__main__':
    unittest.main()
