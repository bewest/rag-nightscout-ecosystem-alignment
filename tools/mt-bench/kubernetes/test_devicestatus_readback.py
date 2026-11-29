"""Device-status readback on the tenant-day layout, through a real PostgreSQL built from the core catalogues.

Needs NS_PG_DOCKER (a disposable PostgreSQL 16 container, trust auth) and NS_CORE_TREE (a cgm-remote-monitor tree
with migrations/candidates). Each test uses its own database, dropped afterwards."""
import json
import os
import subprocess
import unittest
import uuid
from pathlib import Path

import kube_adapter as k
import write_outcomes as outcomes

CONTAINER = os.environ.get('NS_PG_DOCKER')
CORE = os.environ.get('NS_CORE_TREE')
A = '11111111-1111-4111-8111-111111111111'
B = '22222222-2222-4222-8222-222222222222'
RUN = 'readback-run'
SINCE = 1795860000000 - 3600000   # 2026-11-28T09:00:00Z


def catalogue_sql(core):
    out = ['CREATE SCHEMA nsdemo_storagekeys; CREATE SCHEMA nsdemo_devicestatus;']
    for name, ns in (('postgres-lean-storage-keys-v1.json', 'nsdemo_storagekeys'),
                     ('postgres-devicestatus-socket-order-v1.json', 'nsdemo_devicestatus')):
        out.append('SET search_path=' + ns + ';')
        for migration in json.loads((Path(core) / 'migrations/candidates' / name).read_text())['migrations']:
            for statement in migration['up']:
                statement = statement.replace('"nightscout_migration_namespace"', '"' + ns + '"')
                out.append(statement.replace('"nightscout_storage_keys_namespace"', '"nsdemo_storagekeys"').rstrip().rstrip(';') + ';')
    out.append('RESET search_path;')
    return '\n'.join(out)


@unittest.skipUnless(CONTAINER and CORE, 'requires NS_PG_DOCKER and NS_CORE_TREE')
class TenantDayReadback(unittest.TestCase):
    def psql(self, text, database=None, read_only=False):
        data = ('BEGIN READ ONLY;\n' + text + '\nROLLBACK;\n') if read_only else text
        run = subprocess.run(['docker', 'exec', '-i', CONTAINER, 'psql', '-X', '-qAt', '-F', '\t', '-v', 'ON_ERROR_STOP=1',
                              '-U', 'postgres', '-d', database or self.db], input=data.encode(), capture_output=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr.decode())
        return run.stdout.decode()

    def setUp(self):
        self.db = 'rb_' + uuid.uuid4().hex[:12]
        self.psql('CREATE DATABASE ' + self.db + ';', 'postgres')
        self.addCleanup(lambda: self.psql('DROP DATABASE ' + self.db + ';', 'postgres'))
        self.psql(catalogue_sql(CORE))
        self.psql("""CREATE SCHEMA nsdemo_entries; CREATE TABLE nsdemo_entries.entries(tenant_id uuid, doc jsonb, "date" bigint);
          CREATE SCHEMA nsdemo_treatments; CREATE TABLE nsdemo_treatments.treatments(tenant_id uuid, doc jsonb, created_at text COLLATE "C");
          CREATE SCHEMA nsdemo_profile; CREATE TABLE nsdemo_profile.profile(tenant_id uuid, doc jsonb);""")
        # Written as the application writes: tenant bound, through the view and its trigger.
        for tenant, docs in ((A, [('a1', RUN)]), (B, [('a2', RUN), ('a3', 'other')])):
            values = ','.join("('" + json.dumps({'_id': 'a' * 22 + oid, 'created_at': '2026-11-28T10:00:00.000Z', 'device': device,
                                                  'srvModified': 5}) + "')" for oid, device in docs)
            self.psql("BEGIN; SELECT set_config('app.current_tenant_id','" + tenant + "',true);"
                      'INSERT INTO nsdemo_devicestatus.devicestatus(doc) VALUES ' + values + '; COMMIT;')

    def read(self, query):
        return self.psql(query, read_only=True)

    def counts(self, since, keys):
        return sorted(self.read(k.stored_query(RUN, since, keys)).splitlines())

    def test_the_view_hides_the_tenant_from_a_cross_tenant_reader(self):
        # Red control: the pre-fix reader (the view's tenant_id) finds no device status in a since-read and one
        # NULL tenant in a whole-table read.
        self.assertEqual(self.counts(SINCE, None), [])
        self.assertEqual(self.counts(None, None), ['\tdevicestatus\t2'])

    def test_rows_joined_to_storage_keys_count_each_tenant(self):
        keys = k.devicestatus_layout(self.read, SINCE)
        self.assertEqual(keys, 'nsdemo_storagekeys.storage_tenant_keys')
        expected = [A + '\tdevicestatus\t1', B + '\tdevicestatus\t1']
        self.assertEqual(self.counts(SINCE, keys), expected)
        self.assertEqual(self.counts(None, k.devicestatus_layout(self.read)), expected)
        self.assertEqual(self.counts(SINCE + 2 * 3600000, keys), [])   # after the writes: the range read is bounded

    def test_write_outcome_inputs_carry_each_tenant(self):
        keys = k.devicestatus_layout(self.read, SINCE)
        rows = self.read('SELECT tenant_id, domain, marker FROM (' + outcomes.sql_inputs(SINCE, keys).replace('@run@', RUN) + ') x ORDER BY 1;')
        self.assertEqual(rows.splitlines(), [A + '\tdevicestatus\t' + RUN, B + '\tdevicestatus\t' + RUN])
        old = self.read('SELECT count(*) FROM (' + outcomes.sql_inputs(SINCE).replace('@run@', RUN) + ') x;')
        self.assertEqual(old.strip(), '0')

    def test_a_sealed_day_the_read_could_reach_is_unmeasured(self):
        self.psql("INSERT INTO nsdemo_devicestatus.devicestatus_days(tenant, day, body, ids, count) "
                  "VALUES (1, '2026-11-20', '\\x00', ARRAY['\\xaa'::bytea], 1);")
        self.assertEqual(k.devicestatus_layout(self.read, SINCE), 'nsdemo_storagekeys.storage_tenant_keys')
        with self.assertRaises(k.Refused) as whole:
            k.devicestatus_layout(self.read)
        self.assertEqual((str(whole.exception), whole.exception.verdict), ('K8S_DEVICESTATUS_SEALED_DAY_IN_READ', 'UNMEASURED'))
        self.psql("INSERT INTO nsdemo_devicestatus.devicestatus_days(tenant, day, body, ids, count) "
                  "VALUES (2, '2026-11-28', '\\x00', ARRAY['\\xab'::bytea], 1);")
        with self.assertRaisesRegex(k.Refused, 'K8S_DEVICESTATUS_SEALED_DAY_IN_READ'):
            k.devicestatus_layout(self.read, SINCE)

    def test_the_document_layout_reads_tenant_id_from_its_table(self):
        self.psql('DROP SCHEMA nsdemo_devicestatus CASCADE; CREATE SCHEMA nsdemo_devicestatus;'
                  'CREATE TABLE nsdemo_devicestatus.devicestatus(tenant_id uuid, doc jsonb, created_at text COLLATE "C");'
                  "INSERT INTO nsdemo_devicestatus.devicestatus VALUES ('" + A + "', '{\"device\":\"" + RUN +
                  "\"}', '2026-11-28T10:00:00.000Z');")
        self.assertIsNone(k.devicestatus_layout(self.read, SINCE))
        self.assertEqual(self.counts(SINCE, None), [A + '\tdevicestatus\t1'])


if __name__ == '__main__':
    unittest.main()
