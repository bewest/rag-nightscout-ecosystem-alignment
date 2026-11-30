"""Document identity through a real PostgreSQL readback and normal final scoring."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

import kube_adapter as k
import write_outcomes as outcomes
import accepted_inputs
import test_writer_sql as writer
from test_accepted_input_sql import AcceptedInputSql

A = writer.TENANT
B = '22222222-2222-4222-8222-222222222222'
RUN = 'identity-test'


@unittest.skipUnless(os.environ.get('C1_PG_BINDIR'), 'requires PostgreSQL single-user backend')
class Identity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root/'load'
        self.out.mkdir()
        self.pg = AcceptedInputSql()
        self.pg.setUp()
        self.addCleanup(self.pg.doCleanups)
        self.config = {**writer.CONFIG, 'entries':'nsdemo_entries','writerDriven':{
            'lifecycle':'lifecycle','treatments':'nsdemo_treatments','devicestatus':'nsdemo_devicestatus'}, 'checkpoint':'checkpoint'}
        self.pg.run_sql(f"""
        CREATE SCHEMA syn_clock;
        CREATE TABLE syn_clock.tenant_write_clock(tenant_id uuid, last_stamp bigint);
        CREATE SCHEMA nsdemo_profile;
        CREATE TABLE nsdemo_profile.profile(tenant_id uuid,doc jsonb);
        ALTER TABLE nsdemo_entries.entries ADD COLUMN date bigint GENERATED ALWAYS AS ((doc->>'date')::bigint) STORED;
        ALTER TABLE nsdemo_treatments.treatments ADD COLUMN created_at text GENERATED ALWAYS AS (doc->>'created_at') STORED;
        ALTER TABLE nsdemo_devicestatus.devicestatus ADD COLUMN created_at text GENERATED ALWAYS AS (doc->>'created_at') STORED;
        INSERT INTO syn_clock.tenant_write_clock VALUES ('{A}',100),('{B}',100);
        INSERT INTO lifecycle.tenant_lifecycle_windows VALUES ('{A}',1,'active'),('{B}',1,'active');
        """)
        self.before, self.end = accepted_inputs.writer_queries(self.config,RUN,inputs=outcomes.sql_inputs(0))
        self.capture('write-baseline.json',self.before)
        digest = hashlib.sha256(json.dumps(['evaluator-work-v2','checkpoint','evaluator-syn',*accepted_inputs.LIFECYCLE_CODEC],
                                           separators=(',',':')).encode()).hexdigest()
        row = writer.completed_row(checkpoint=105,observed=910,completed=910,restore=1,result_generation=1,digest=digest)
        cols = 'tenant_id,consumer,checkpoint,work_observed,work_completed,work_version,contract_digest,work_enabled,projection,output_revision,output_identity,output_digest,output_restore_generation'
        row = row.replace('syn_checkpoint.tenant_consumer_checkpoint VALUES', f'checkpoint.tenant_consumer_checkpoint({cols}) VALUES')
        self.pg.run_sql(row + row.replace(A,B) + "UPDATE syn_clock.tenant_write_clock SET last_stamp=105;")
        tx = [{'created_at':'2026-11-24T00:00:00.000Z','eventType':detail,'enteredBy':RUN,'srvModified':stamp}
              for detail,stamp in [('Temp Basal',101),('Correction Bolus',102)]]
        for doc in tx:
            self.insert(A,'treatments',doc)
        self.insert(A,'entries',{'date':2,'device':RUN+'-probe','srvModified':103})
        self.insert(B,'entries',{'date':3,'device':RUN,'srvModified':104})
        self.capture('write-readback.jsonl',self.end)
        (self.out/'runid').write_text(RUN)
        k.write(self.root/'run.json',{'pins':{},'workload':{'logicalPollingClients':2}})
        k.write(self.out/'before.json',{'namespace':{'uid':'owned'}})
        ms=outcomes.key_ms('treatments',tx[0]['created_at'])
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

    def insert(self,tenant,domain,doc):
        self.pg.run_sql(f"INSERT INTO nsdemo_{domain}.{domain}(tenant_id,doc) VALUES ('{tenant}','{json.dumps(doc)}');")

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
        self.assertIn('viewer-observation-censored',score()['unknowns'])
        self.pg.run_sql(f"DELETE FROM nsdemo_entries.entries WHERE tenant_id='{A}';")
        self.capture('write-readback.jsonl',self.end)
        self.assertIn('acknowledged-document-absent',score()['failures'])
        self.pg.run_sql("UPDATE checkpoint.tenant_consumer_checkpoint SET output_restore_generation=2;")
        self.capture('write-readback.jsonl',self.end)
        self.assertIn('durable-coverage-unmeasured',score()['unknowns'])
        print('fresh synthetic reducer control:',json.dumps(good,separators=(',',':')))

    def test_a_retained_body_is_covered_by_the_work_ledger_and_an_unevaluated_write_is_not(self):
        # Round 4 (C2(2)): unchanged computed results keep the older body (its inputCheckpoint) while the completed
        # cycle advances the row's checkpoint and clock; the ledger covers every write up to that checkpoint.
        body = lambda n: (f"projection=jsonb_set(jsonb_set(jsonb_set(projection,'{{0,output,inputCheckpoint}}','{n}'),"
                          f"'{{0,output,checkpoint}}','{n}'),'{{0,output,result,checkpoint}}','{n}')")
        self.pg.run_sql(f"UPDATE checkpoint.tenant_consumer_checkpoint SET {body(100)};")
        self.capture('write-readback.jsonl',self.end)
        retained = outcomes.score(self.out)
        self.assertEqual((retained['verdict'], retained['documentCounts']['durable']), ('PASS', {'COVERED':4}), retained)
        # Red: the completed cycle read only to 102, so the writes stamped 103 and 104 were never evaluated.
        self.pg.run_sql(f"UPDATE checkpoint.tenant_consumer_checkpoint SET checkpoint=102,{body(102)};")
        self.capture('write-readback.jsonl',self.end)
        stale = outcomes.score(self.out)
        self.assertNotEqual(stale['verdict'], 'PASS', stale)
        self.assertNotEqual(stale['documentCounts']['durable'], {'COVERED':4}, stale)
        print('retained-body control:', json.dumps({'retained': retained['documentCounts']['durable'],
                                                    'unevaluated': stale['documentCounts']['durable'],
                                                    'verdict': stale['verdict'], 'failures': stale.get('failures')}))


if __name__ == '__main__':
    unittest.main()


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
            config = {**writer.CONFIG, 'writerDriven': {'lifecycle': 'lifecycle', 'treatments': 'nsdemo_treatments',
                                                        'devicestatus': 'nsdemo_devicestatus'}}
            c = {'completion': config, 'pins': {}}
            with mock.patch.object(k, 'active_baseline', return_value={'namespace': {'uid': 'u'}}), \
                 mock.patch.object(k, 'selected_pod', return_value=('pod', 'postgres')), \
                 mock.patch.object(k, 'devicestatus_layout', return_value=None), \
                 mock.patch.object(k, 'table_read_seconds', return_value=60), \
                 mock.patch.object(k, 'postgres_read', side_effect=read):
                outcomes.snapshot(None, out, c, {}, None, RUN, since=0)
            self.assertEqual(len(calls), 4)   # 64 + 64 + 22 baseline tenants, then every other tenant
            self.assertTrue(all(q.count('ANY(') == 4 for q in calls))
            self.assertEqual(len((out/'write-readback.jsonl').read_text().splitlines()), 4)
            self.assertFalse((out/'write-readback.collecting').exists())
