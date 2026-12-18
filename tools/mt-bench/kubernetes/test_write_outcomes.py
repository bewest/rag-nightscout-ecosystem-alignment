"""Document identity through a real PostgreSQL readback and normal final scoring.

The readback classes are opt-in: set M7_WRITER_SQL_PG_CONTAINER to a disposable PostgreSQL container (psql as
postgres). Each test creates and drops its own database, holding synthetic rows in the one schema's shape."""
import json
import os
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

import kube_adapter as k
import write_outcomes as outcomes
import accepted_inputs
import test_writer_sql as writer

A = writer.TENANT
B = '22222222-2222-4222-8222-222222222222'
RUN = 'identity-test'
CONTAINER = os.environ.get('M7_WRITER_SQL_PG_CONTAINER')
# Tenant keys, and each tenant's label keys (storage_labels): A's run marker, event types and probe device; B's device.
KEY = {A: 1, B: 2}
LABELS = [(A, 1, 'enteredBy', RUN), (A, 2, 'eventType', 'Temp Basal'), (A, 3, 'eventType', 'Correction Bolus'),
          (A, 4, 'device', RUN + '-probe'), (B, 1, 'device', RUN)]


class Database:
    """One database of a disposable PostgreSQL container, dropped at cleanup."""
    def __init__(self, test):
        self.name = 'wo_' + uuid.uuid4().hex[:12]
        self.psql('postgres', f'CREATE DATABASE {self.name};')
        test.addCleanup(self.psql, 'postgres', f'DROP DATABASE IF EXISTS {self.name} WITH (FORCE);')

    def psql(self, database, text):
        return subprocess.run(['docker', 'exec', '-i', CONTAINER, 'psql', '-X', '-q', '-At', '-v', 'ON_ERROR_STOP=1', '-U',
                               'postgres', '-d', database], input=text, capture_output=True, text=True, check=True,
                              timeout=30).stdout

    def run_sql(self, text):
        return self.psql(self.name, text)

    def copy(self, query):
        return [json.loads(line) for line in self.run_sql(query + ';').splitlines() if line.startswith('{')]


@unittest.skipUnless(CONTAINER, 'set M7_WRITER_SQL_PG_CONTAINER to a disposable PostgreSQL container')
class Identity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root/'load'
        self.out.mkdir()
        self.pg = Database(self)
        self.config = dict(writer.CONFIG)
        self.pg.run_sql(writer.schema() + f"""
        ALTER TABLE nightscout.treatments_rows ADD COLUMN event_type integer;
        CREATE TABLE nightscout.profile(tenant_id uuid, doc jsonb);
        INSERT INTO nightscout.storage_tenant_keys VALUES ('{A}',{KEY[A]}),('{B}',{KEY[B]});
        INSERT INTO nightscout.storage_labels VALUES {','.join("('%s',%d,'%s','%s')" % row for row in LABELS)};
        INSERT INTO nightscout.tenant_write_clock VALUES ('{A}',100),('{B}',100);
        INSERT INTO nightscout.tenant_lifecycle_windows VALUES ('{A}',1,'active'),('{B}',1,'active');
        """)
        self.before, self.end = accepted_inputs.writer_queries(self.config,RUN,inputs=outcomes.sql_inputs(0))
        self.capture('write-baseline.json',self.before)
        row = writer.completed_row(checkpoint=105,observed=910,completed=910,restore=1,result_generation=1)
        self.pg.run_sql(row + row.replace(A,B) + "UPDATE nightscout.tenant_write_clock SET last_stamp=105;")
        tx = [{'created_at':'2026-11-24T00:00:00.000Z','eventType':detail} for detail in ('Temp Basal','Correction Bolus')]
        ms=outcomes.key_ms('treatments',tx[0]['created_at'])
        # A: two same-time treatments (stamps 101, 102) and a probe reading (103); B: one reading (104).
        self.pg.run_sql(f"""
        INSERT INTO nightscout.treatments_rows(tenant,entered_by,event_type,created_ms,srv_modified)
          VALUES ({KEY[A]},1,2,{ms},101),({KEY[A]},1,3,{ms},102);
        INSERT INTO nightscout.entries_rows(tenant,device,date,srv_modified) VALUES ({KEY[A]},4,2,103),({KEY[B]},1,3,104);
        """)
        self.capture('write-readback.jsonl',self.end)
        (self.out/'runid').write_text(RUN)
        k.write(self.root/'run.json',{'pins':{},'workload':{'logicalPollingClients':2}})
        k.write(self.out/'before.json',{'namespace':{'uid':'owned'}})
        batch=[[str(ms),d['eventType']] for d in tx]
        events = [dict(event='m7-input-accepted',tenant=A,domain='treatments',key=str(ms),documents=batch,acceptedAtMs=1000),
                  dict(event='m7-input-uncertain',tenant=B,domain='entries',key='3',documents=[['3','']],responseAtMs=1000)]
        self.write_lines('k6.log',[{'msg':json.dumps({**e,'run':RUN,'requestToAcceptanceMs':5})} for e in events])
        self.write_lines('probe-writes.jsonl',[dict(tenant=A,domain='probe',key='2',run=RUN,outcome=s,startedAtMs=995,responseAtMs=1000 if s=='accepted' else None)
                                                for s in ('pending','accepted')])
        k.write(self.out/'probe-accounting.json',dict(admissionsClosed=True,byTenant={A:dict(accepted=1)}))
        k.write(self.out/'k6-summary.json',{'metrics':{key:{'count':v} for key,v in dict(
            writes_ok=1,writes_uncertain=1,writes_refused=0,writes_ok_documents=2,writes_uncertain_documents=1).items()}})
        k.write(self.out/'probe.json',{'viewerBindings':[{'tenant':A,'socket':i} for i in range(2)]})
        self.frames = [dict(event='viewer-frame',run=RUN,version=2,tenant=A,socket=i,atMs=140000,keys={},
                            documents={'probe':[[2,'']],'treatments':[[ms,d['eventType']] for d in tx]}) for i in range(2)]
        self.write_lines('viewer-frames.jsonl',self.frames)
        k.write(self.root/'access.json',dict(verdict='PASS',records=[]))

    def capture(self,name,sql):
        rows = self.pg.copy(sql.strip().removesuffix(';'))
        self.write_lines(name,rows)
        path = self.out/name
        k.write(self.out/(name+'.receipt.json'),dict(run=RUN,pins={},namespaceUid='owned',sha256=k.digest(path)))

    def write_lines(self,name,rows):
        (self.out/name).write_text(''.join(json.dumps(r)+'\n' for r in rows))

    def test_batched_readback_returns_the_same_tenant_rows(self):
        # The readback runs as short per-batch transactions (no long snapshot); the union of the batches is the
        # single read's tenant rows.
        query = lambda **batch: accepted_inputs.writer_queries(self.config, RUN, inputs=outcomes.sql_inputs(0, **batch))[1]
        whole = [r for r in self.pg.copy(query().strip().removesuffix(';')) if r['tenant']]
        parts = []
        for batch in (dict(tenants=[A]), dict(tenants=[B]), dict(exclude=[A, B])):
            parts += [r for r in self.pg.copy(query(**batch).strip().removesuffix(';')) if r['tenant']]
        key = lambda r: r['tenant']
        self.assertEqual(len(whole), 2)
        self.assertEqual(sorted(parts, key=key), sorted(whole, key=key))
        self.assertEqual([r['tenant'] for r in self.pg.copy(query(exclude=[A]).strip().removesuffix(';')) if r['tenant']], [B])

    def test_fenced_coalesced_output_and_controlled_losses(self):
        def score(): return outcomes.score(self.out)
        good = score()
        self.assertEqual(good['verdict'],'PASS',good)
        self.assertEqual(good['documentCounts']['durable'],{'COVERED':4})
        self.assertEqual(good['documentCounts']['slots'],{'expected':6,'delivered':6})
        self.assertEqual(good['documentCounts']['viewer']['UNVIEWED'],1)
        # A frame containing one of two same-time treatments cannot cover its sibling.
        self.frames[1]['documents']['treatments'].pop()
        self.write_lines('viewer-frames.jsonl',self.frames)
        self.assertIn('expected-viewer-delivery-missing',score()['failures'])
        self.frames[1]['atMs']=120997  # 120 s since send; still short of 120 s since the server response.
        self.write_lines('viewer-frames.jsonl',self.frames)
        self.assertNotIn('expected-viewer-delivery-missing',score()['failures'])
        # Slot 0 received the write: slot 1's ended observation is reported, not an unknown (DAY2-RESCORE).
        self.assertEqual((score()['verdict'],score()['viewerCensored']),('PASS',{'deliveredElsewhere':1,'slots':[1]}))
        self.frames[0]['documents']['treatments'].pop()
        self.frames[0]['atMs']=120997  # no slot received it: the write's delivery is unmeasured
        self.write_lines('viewer-frames.jsonl',self.frames)
        self.assertIn('viewer-observation-censored',score()['unknowns'])
        self.pg.run_sql(f"DELETE FROM nightscout.entries_rows WHERE tenant={KEY[A]};")
        self.capture('write-readback.jsonl',self.end)
        self.assertIn('acknowledged-document-absent',score()['failures'])
        self.pg.run_sql("UPDATE nightscout.tenant_consumer_checkpoint SET output_restore_generation=2;")
        self.capture('write-readback.jsonl',self.end)
        self.assertIn('durable-coverage-unmeasured',score()['unknowns'])
        print('fresh synthetic reducer control:',json.dumps(good,separators=(',',':')))

    def test_a_retained_body_is_covered_by_the_work_ledger_and_an_unevaluated_write_is_not(self):
        # Round 4 (C2(2)): unchanged computed results keep the older body (its inputCheckpoint) while the completed
        # cycle advances the row's checkpoint and clock; the ledger covers every write up to that checkpoint.
        body = lambda n: (f"projection=jsonb_set(jsonb_set(jsonb_set(projection,'{{0,output,inputCheckpoint}}','{n}'),"
                          f"'{{0,output,checkpoint}}','{n}'),'{{0,output,result,checkpoint}}','{n}')")
        self.pg.run_sql(f"UPDATE nightscout.tenant_consumer_checkpoint SET {body(100)};")
        self.capture('write-readback.jsonl',self.end)
        retained = outcomes.score(self.out)
        self.assertEqual((retained['verdict'], retained['documentCounts']['durable']), ('PASS', {'COVERED':4}), retained)
        # Red: the completed cycle read only to 102, so the writes stamped 103 and 104 were never evaluated.
        self.pg.run_sql(f"UPDATE nightscout.tenant_consumer_checkpoint SET checkpoint=102,{body(102)};")
        self.capture('write-readback.jsonl',self.end)
        stale = outcomes.score(self.out)
        self.assertNotEqual(stale['verdict'], 'PASS', stale)
        self.assertNotEqual(stale['documentCounts']['durable'], {'COVERED':4}, stale)
        print('retained-body control:', json.dumps({'retained': retained['documentCounts']['durable'],
                                                    'unevaluated': stale['documentCounts']['durable'],
                                                    'verdict': stale['verdict'], 'failures': stale.get('failures')}))


if __name__ == '__main__':
    unittest.main()


class DarkViewerSocket(unittest.TestCase):
    """bm10kd2 (DAY2-RESCORE): one of a tenant's viewer sockets stops receiving frames mid-run (a refused namespace
    handshake ends the stock client's reconnects) while another socket of the tenant keeps receiving them. The write's
    delivery is measured on the other socket; the dark slot is reported (viewerCensored), not a reason to void the
    write outcome. A write no slot of its tenant received stays UNMEASURED. No PostgreSQL: the readback is given."""
    ENDED = 1_796_423_520_376   # the in-cluster load process end (window.json), as in bm10kd2

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)/'load'
        self.out.mkdir()
        (self.out/'runid').write_text(RUN)
        k.write(self.out.parent/'run.json', {'pins': {}, 'workload': {'logicalPollingClients': 2}})
        k.write(self.out/'window.json', {'driverTransport': 'in-cluster-k6-service', 'loadProcessEndedAt': self.ENDED/1000})
        at = self.ENDED - 600_000
        self.key = str(at - 45_000)
        event = dict(event='m7-input-accepted', run=RUN, tenant=A, domain='entries', key=self.key,
                     documents=[[self.key, '']], responseAtMs=at, requestToAcceptanceMs=30)
        (self.out/'k6.log').write_text(json.dumps({'msg': json.dumps(event)}) + '\n')
        k.write(self.out/'probe-accounting.json', {'admissionsClosed': True, 'byTenant': {}})
        k.write(self.out/'k6-summary.json', {'metrics': {name: {'count': n} for name, n in dict(
            writes_ok=1, writes_uncertain=0, writes_refused=0, writes_ok_documents=1, writes_uncertain_documents=0).items()}})
        k.write(self.out/'probe.json', {'viewerBindings': [{'tenant': A, 'socket': i} for i in range(2)]})
        self.ident = (A, 'entries', outcomes.key_ms('entries', self.key), '')
        # Slot 1's last frame was 30 min before the write; slot 0 received the write.
        self.frames = [dict(run=RUN, version=2, tenant=A, socket=1, atMs=at - 1_800_000, keys={'entries': []}),
                       dict(run=RUN, version=2, tenant=A, socket=0, atMs=at + 200, keys={'entries': [self.ident[2]]})]

    def score(self):
        from unittest import mock
        (self.out/'viewer-frames.jsonl').write_text(''.join(json.dumps(f) + '\n' for f in self.frames))
        def readback(load, run, sink):
            sink(self.ident, (105, 'COVERED', 1))
            return True
        with mock.patch.object(outcomes, 'readback', side_effect=readback):
            return outcomes.score(self.out)

    def test_a_dark_socket_is_reported_when_another_viewer_received_the_write(self):
        result = self.score()
        self.assertEqual(result['documentCounts']['viewer'], {'CENSORED': 1})
        self.assertEqual((result['verdict'], result['unknowns']), ('PASS', []), result)
        self.assertEqual(result['viewerCensored'], {'deliveredElsewhere': 1, 'slots': [1]})

    def test_a_write_no_viewer_received_stays_unmeasured(self):
        self.frames[1]['keys'] = {'entries': []}   # slot 0 received a frame without the write
        result = self.score()
        self.assertEqual(result['documentCounts']['viewer'], {'CENSORED': 1})
        self.assertEqual((result['verdict'], result['unknowns']), ('UNMEASURED', ['viewer-observation-censored']), result)


class ReadbackTransactions(unittest.TestCase):
    """No long snapshot: the readback is one short READ ONLY transaction per tenant batch, appended to one sealed file."""
    def test_snapshot_reads_in_batches(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            tenants = ['%08x-0000-4000-8000-000000000000' % i for i in range(150)]
            k.write(out/'write-baseline.json', {'identity': ['1', 1, 'db'], 'tenants': {t: ['1', '0'] for t in tenants}})
            calls = []
            def read(client, pod, container, query, timeout=None, rows=None):
                calls.append(query)
                rows.run(['sh', '-c', 'echo \'{"tenant":null}\''])
            c = {'completion': dict(writer.CONFIG), 'pins': {}}
            with mock.patch.object(k, 'active_baseline', return_value={'namespace': {'uid': 'u'}}), \
                 mock.patch.object(k, 'selected_pod', return_value=('pod', 'postgres')), \
                 mock.patch.object(k, 'devicestatus_sealed', return_value=None), \
                 mock.patch.object(k, 'table_read_seconds', return_value=60), \
                 mock.patch.object(k, 'postgres_read', side_effect=read):
                outcomes.snapshot(None, out, c, {}, None, RUN, since=0)
            self.assertEqual(len(calls), 4)   # 64 + 64 + 22 baseline tenants, then every other tenant
            self.assertTrue(all(q.count('ANY(') == 4 for q in calls))
            self.assertEqual(len((out/'write-readback.jsonl').read_text().splitlines()), 4)
            self.assertFalse((out/'write-readback.collecting').exists())
