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

    def test_invalid_lineage_and_half_window_fail(self):
        spec = c.derive(PARENT, DIGEST, 'a'*64, 4)
        for child in [dict(spec, anchorUnixMs=ANCHOR), dict(spec, anchorUnixMs=ANCHOR+25*c.HOUR),
                      dict(spec, continuation={**spec['continuation'], 'parentLogicalSha256': 'wrong'}),
                      dict(spec, unseededTailTenants=1)]:
            with self.assertRaises(ValueError):
                h.validate(child)
        now = lambda: (ANCHOR+5*c.HOUR)/1000
        with self.assertRaisesRegex(ValueError, 'OUTSIDE_CLINICAL_WINDOW'):
            h.restored(spec, (ANCHOR+29*c.HOUR)/1000, 0, now=now)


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
        self.sql_cmd('\n'.join(f'CREATE SCHEMA nsdemo_{domain}; CREATE TABLE {qualified} (tenant_id uuid, doc jsonb);'
                               for domain, qualified in self.tables.items()))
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
            payload = json.dumps(docs).replace("'", "''")
            self.sql_cmd(f"INSERT INTO {self.tables[domain]} SELECT '{self.tid}', x FROM jsonb_array_elements('{payload}'::jsonb) x;")

    def test_product_post_contract_and_stored_attestation(self):
        calls = []
        lost_rows = []
        def post(port, tenant, docs, until, *, path, host):
            self.assertEqual((host, port, tenant), ('127.0.0.1', 18481, self.roster[0]))
            domain = path.rsplit('/', 1)[1]
            calls.append(domain)
            self.insert(domain, docs)

        def read_with_one_lost_parent_row(query):
            output = self.read(query)
            if not lost_rows and 'WITH result AS MATERIALIZED' in query:
                lines = output.splitlines()
                index = next(i for i, line in enumerate(lines) if line.startswith(self.tid + '\t0\t'))
                lost_rows.append(lines.pop(index))
                return '\n'.join(lines)
            return output

        def run(spec=None, verify=False):
            return h.run(spec or self.spec, self.roster, 'http://127.0.0.1:18481', read_with_one_lost_parent_row,
                         None, 2400, verify_only=verify, post_batch=post, now=lambda: (ANCHOR+5*c.HOUR)/1000)

        # A different parent cannot receive even the first write.
        wrong = dict(self.spec, continuation={**self.spec['continuation'], 'parentLogicalSha256':'f'*64})
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_PARENT_CHANGED'):
            run(wrong)
        self.assertEqual(calls, [])
        receipt = run()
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
        # Corrupt one real appended public value. The parent's own digest still matches.
        self.sql_cmd(f"""UPDATE {self.tables['entries']} SET doc=jsonb_set(doc,'{{sgv}}','11'::jsonb)
            WHERE (doc->>'date')::bigint=(SELECT max((doc->>'date')::bigint) FROM {self.tables['entries']});""")
        with self.assertRaisesRegex(ValueError, 'CONTINUATION_APPEND_MISMATCH'):
            run(verify=True)
