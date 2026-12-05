"""Synthetic generator boundaries, real PostgreSQL readback and independent red controls."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

import history_continuation as c
import populated_history as h
import looping_history_v2 as g

ANCHOR = 1_795_323_600_000
DIGEST = '1234567890abcdef'
PARENT = g.default_spec(ANCHOR, deepHistoryTenants=1, deepHistoryDays=4, phaseSpreadMs=299000)
PG_BIN = os.environ.get('C1_PG_BINDIR')


class ContinuationShape(unittest.TestCase):
    def test_partial_read_retries_only_the_read_and_rejects_repeated_loss(self):
        row = '\t'.join(['1']*10)
        footer = '\t'.join(['complete', '', '2'] + ['']*7)
        complete = '\n'.join((row, row, footer))
        for partial in (row, '\n'.join((row, footer))):
            sql = Mock(side_effect=[partial, complete])
            self.assertEqual(c.read_group_rows(sql, 'SELECT 1', 'entries'), [row, row])
            self.assertEqual(sql.call_args_list[0], sql.call_args_list[1])
            with self.assertRaisesRegex(ValueError, 'INCOMPLETE_READ domain=entries rows=1'):
                c.read_group_rows(lambda _: partial, 'SELECT 1', 'entries')

    def test_changed_parent_diagnostic_keeps_native_checked_fields(self):
        roster = [dict(id='x', host='synthetic.test')]
        before = {'x': dict(entries=576, entriesMd5='1'*32)}
        signed = c.parent_digest(roster, before)
        after = {'x': dict(entries=575, entriesMd5='2'*32)}
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_PARENT_CHANGED') as refused:
            c.verify_parent(roster, after, signed, 'after', before)
        details = json.loads(str(refused.exception).split(' ', 1)[1])
        self.assertEqual(details['changedFields']['entries']['netChange'], -1)
        self.assertEqual(details['changedFields']['entriesMd5']['firstOrdinal'], 0)
        self.assertEqual(details['expectedSha256'], signed)

    def test_original_grid_roles_subcycle_boundaries_and_treatment_identities(self):
        source = c.derive(PARENT, DIGEST, 'a'*64, 4)
        h.validate(source)
        self.assertEqual(c.parent_spec(source), PARENT)
        parent = g.tenant_factory(PARENT, 10)
        extended = g.tenant_factory(c.extended_spec(source), 10)
        kinds = set()
        for i in range(10):
            old, new = parent(i), extended(i)
            kinds.add(old.kind)
            self.assertEqual((old.first, old.kind, old.role), (new.first, new.kind, new.role))
            self.assertEqual(g.entries(old), g.entries(new)[:old.n])
            tail = c.documents(new, 48)
            cut = old.stamp(old.n-1)
            self.assertEqual([e['date'] for e in tail['entries']], [cut + k*g.STEP_MS for k in range(1, 49)])
            window = g.devicestatus(new)
            last_status = g.devicestatus(old)[-1]['created_at']
            wanted = [d for d in window if last_status < d['created_at'] <= h._iso(cut+4*c.HOUR)]
            self.assertEqual(tail['devicestatus'], wanted)
            existing = g.treatments(old)
            selected = [d for d in g.treatments(new) if h._iso(cut) < d['created_at'] <= h._iso(cut+4*c.HOUR)
                        and d['eventType'] != 'Profile Switch']
            self.assertEqual(tail['treatments'], selected)
            for field in ('id','_id','syncIdentifier'):
                ids = {doc[field] for doc in existing if field in doc}
                self.assertFalse(any(doc.get(field) in ids for doc in tail['treatments']))
            self.assertTrue(all(d['eventType'] != 'Profile Switch' for d in tail['treatments']))
        self.assertEqual(kinds, {'loop', 'trio', 'aaps', 'cgm'})

    def test_new_append_is_identical_across_depths_and_old_keys_keep_their_original_recipe(self):
        parent = dict(PARENT, deepHistoryTenants=1, deepHistoryDays=3, cgmOnlyPercent=0)
        shallow = c.derive(parent, DIGEST, 'a'*64, 4)
        deep = c.derive(dict(parent, deepHistoryDays=90), DIGEST, 'b'*64, 4)
        self.assertEqual(c.append_generator(shallow, 1)(0), c.append_generator(deep, 1)(0))
        legacy = dict(deep, continuation={k:v for k,v in deep['continuation'].items() if k != 'appendRecipe'})
        old_tail = c.documents(g.tenant_factory(c.extended_spec(legacy), 1)(0), 48)
        self.assertEqual(c.append_generator(legacy, 1)(0), old_tail)
        self.assertNotEqual(old_tail['entries'], c.append_generator(deep, 1)(0)['entries'])
        bad = dict(deep, continuation=dict(deep['continuation'], appendRecipe='unrecognized'))
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_LINEAGE'):
            h.validate(bad)

    def test_invalid_lineage_and_half_window_fail(self):
        spec = c.derive(PARENT, DIGEST, 'a'*64, 4)
        for child in [dict(spec, anchorUnixMs=ANCHOR), dict(spec, anchorUnixMs=ANCHOR+25*c.HOUR),
                      dict(spec, continuation={**spec['continuation'], 'parentLogicalSha256': 'wrong'}),
                      dict(spec, unseededTailTenants=1)]:
            with self.assertRaises(ValueError):
                h.validate(child)
        # History age at load entry is reported, never refused (maintainer ruling 2026-12-05).
        self.assertEqual(h.restored(spec, (ANCHOR+29*c.HOUR)/1000, 0, now=lambda: (ANCHOR+5*c.HOUR)/1000)
                         ['eligibilityThroughUnixMs'], ANCHOR+29*c.HOUR)
        self.assertEqual(h.restored(spec, 0, 0, now=lambda: (spec['anchorUnixMs']+30*c.HOUR)/1000)['anchorAgeMs'], 30*c.HOUR)
        with self.assertRaisesRegex(ValueError, 'ANCHOR_IN_FUTURE'):
            h.restored(spec, 0, 0, now=lambda: (spec['anchorUnixMs']-1)/1000)


@unittest.skipUnless(PG_BIN, 'C1_PG_BINDIR with postgres and initdb required')
class StoredContinuation(unittest.TestCase):
    """Single-user PostgreSQL with a private data directory, no service or network."""
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.database = Path(self.scratch.name)/'db'
        self.bin = Path(PG_BIN)
        subprocess.run([self.bin/'initdb', '-D', self.database, '--no-sync', '--no-locale',
                        '--encoding=UTF8'], check=True, capture_output=True, timeout=20)
        self.tables = {domain: 'nsdemo_'+domain+'.'+domain for domain in (*c.DOMAINS, 'profile')}
        # The stored time columns and their (tenant_id, time) indexes, as core's v1 migrations declare them.
        time = {'entries': '''"date" bigint GENERATED ALWAYS AS ((doc->>'date')::bigint) STORED''',
                'devicestatus': '''created_at text COLLATE "C" GENERATED ALWAYS AS (doc->>'created_at') STORED''',
                'treatments': '''created_at text COLLATE "C" GENERATED ALWAYS AS (doc->>'created_at') STORED'''}
        for domain, qualified in self.tables.items():
            column = time.get(domain)
            self.sql_cmd(f'CREATE SCHEMA nsdemo_{domain};')
            self.sql_cmd(f'CREATE TABLE {qualified} (tenant_id uuid, doc jsonb' + (', ' + column if column else '') + ');')
            if column:
                self.sql_cmd(f'CREATE INDEX ON {qualified} (tenant_id, ' + column.split(' ')[0] + ');')
        self.tid = '00000000-0000-4000-8000-000000000001'
        self.roster = [dict(id=self.tid, host='synthetic.example.test', token='local-test')]
        p = g.default_spec(ANCHOR, deepHistoryTenants=0, deepHistoryDays=4, cgmOnlyPercent=0, phaseSpreadMs=299000)
        tenant = g.tenant_factory(p, 1)(0)
        for path, docs in g.seed_requests(tenant):
            self.insert(path.rsplit('/', 1)[1], docs)
        raw = tenant.expected()
        self.spec = c.derive(p, DIGEST, c.parent_digest(self.roster, {self.tid: raw}), 4)

    def sql_cmd(self, sql):
        result = subprocess.run([self.bin/'postgres', '--single', '-j', '-D', self.database, 'postgres'],
                                input=sql.strip()+'\n\n', capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr[-2400:])
        self.assertNotRegex(result.stderr, r'(ERROR|FATAL|PANIC):')
        return result.stdout

    def read(self, query):
        raw = self.sql_cmd('COPY ('+query.strip().removesuffix(';')+') TO STDOUT;')
        # The adapter's psql -qAt returns nulls as empty fields and no headers.
        rows = [s.replace('\\N', '') for s in raw.replace('backend> ', '').splitlines()
                if s and (s.startswith(('00000000', 'complete\t')) or s.split('\t', 1)[0] in self.tables)]
        return '\n'.join(rows)

    def insert(self, domain, docs):
        if docs:
            # Reflect the multitenant v1 UUID mapping and Node's JSON serialization.
            docs = [dict(doc) for doc in docs]
            for doc in docs:
                if domain == 'treatments' and '_id' in doc:
                    doc['identifier'] = doc.pop('_id')
            payload = c.jsonb_text(docs).replace("'", "''")
            self.sql_cmd(f"INSERT INTO {self.tables[domain]} SELECT '{self.tid}', x FROM jsonb_array_elements('{payload}'::jsonb) x;")

    def test_product_post_contract_and_stored_attestation(self):
        calls = []
        lost_rows = []
        def post(port, tenant, docs, until, *, path, host):
            self.assertEqual((host, port, tenant), ('127.0.0.1', 18481, self.roster[0]))
            domain = path.rsplit('/', 1)[1]
            calls.append(domain)
            self.insert(domain, docs)

        queries = []
        def read_with_one_lost_parent_row(query):
            queries.append(query)
            output = self.read(query)
            if not lost_rows and 'WITH result AS MATERIALIZED' in query:
                lines = output.splitlines()
                index = next(i for i, line in enumerate(lines) if line.startswith(self.tid + '\t'))
                lost_rows.append(lines.pop(index))
                return '\n'.join(lines)
            return output

        def run(spec=None, verify=False):
            return h.run(spec or self.spec, self.roster, 'http://127.0.0.1:18481', read_with_one_lost_parent_row,
                         None, 2400, verify_only=verify, post_batch=post, now=lambda: (ANCHOR+5*c.HOUR)/1000)

        # A clone without its parent cannot receive even the first write. (A different parent is refused where
        # the capture is bound to the catalog record: fixture_copy.check_history_source.)
        other = dict(id='00000000-0000-4000-8000-000000000002', host='absent.example.test', token='local-test')
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_PARENT_CHANGED'):
            h.run(self.spec, [other], 'http://127.0.0.1:18481', self.read, None, 2400, post_batch=post,
                  now=lambda: (ANCHOR+5*c.HOUR)/1000)
        self.assertEqual(calls, [])
        receipt = run()
        self.assertIn('terminal SGV', receipt['parentReadback'])
        # On this populated table the terminal SGV and the tail both use their index.
        plan = self.sql_cmd("EXPLAIN " + [q for q in queries if 'bounds(id,cut,key)' in q][0].strip().removesuffix(';') + ';')
        self.assertNotIn('Seq Scan on entries', plan)
        self.assertEqual(len(lost_rows), 1)
        self.assertEqual(set(calls), set(c.DOMAINS))
        self.assertEqual(receipt['appendedRows']['entries'], 48)
        self.assertGreaterEqual(receipt['minimumActiveRowsPerTenant'], 288)
        verified = run(verify=True)
        for key in ('logicalSha256', 'appendedStorageSha256', 'appendedLogicalSha256'):
            self.assertEqual(verified[key], receipt[key])
        identity = dict(historyLogicalSha256=receipt['logicalSha256'], continuation=c.attestation(receipt))
        work_end = self.spec['anchorUnixMs'] + 23*c.HOUR
        proof = c.check_attestation(self.spec, identity, 1, work_end)
        self.assertGreaterEqual(proof['minimumActiveRowsThroughWorkEnd'], 288)
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_HALF_WINDOW'):
            c.check_attestation(self.spec, identity, 1, work_end+2*c.HOUR)
        altered = dict(identity, continuation={**identity['continuation'], 'minimumLastEntryMs': work_end})
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_ATTESTATION'):
            c.check_attestation(self.spec, altered, 1, work_end)
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_PARENT_CHANGED'):
            run()
        # Archive import compares the inherited logical data to its signed digest. A removed
        # interior treatment is outside the fast append check, but fails that independent audit.
        c.audit_parent(self.read, self.tables, self.roster, self.spec)
        self.sql_cmd(f"""DELETE FROM {self.tables['treatments']} WHERE ctid IN (SELECT ctid FROM {self.tables['treatments']}
            ORDER BY created_at OFFSET 4 LIMIT 1);""")
        self.assertEqual(run(verify=True)['logicalSha256'], receipt['logicalSha256'])
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_PARENT_CHANGED'):
            c.audit_parent(self.read, self.tables, self.roster, self.spec)
        # Change an authored status field outside the legacy public signature.
        latest = f"(SELECT max(created_at) FROM {self.tables['devicestatus']})"
        self.sql_cmd(f"""UPDATE {self.tables['devicestatus']} SET doc=jsonb_set(doc,'{{uploader,name}}','"altered"'::jsonb)
            WHERE created_at={latest};""")
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_APPEND_MISMATCH.*devicestatus'):
            run(verify=True)
        # With both corruptions present the entries mismatch is reported first.
        self.sql_cmd(f"""UPDATE {self.tables['entries']} SET doc=jsonb_set(doc,'{{sgv}}','11'::jsonb)
            WHERE (doc->>'date')::bigint=(SELECT max((doc->>'date')::bigint) FROM {self.tables['entries']});""")
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_APPEND_MISMATCH.*entries'):
            run(verify=True)
        cut = c.parent_spec(self.spec)['anchorUnixMs'] - c.v1.phase_ms(c.parent_spec(self.spec), 0)
        self.sql_cmd(f"DELETE FROM {self.tables['entries']} WHERE date={cut};")
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_PARENT_CHANGED'):
            run(verify=True)
