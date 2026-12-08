"""The writer-driven observer's own SQL on PostgreSQL, against synthetic rows in the one schema's shape.

Opt-in: set M7_WRITER_SQL_PG_CONTAINER to a disposable PostgreSQL container
(psql as postgres) whose default database has no `nightscout` schema. Every case runs in one transaction that
rolls back.
"""
import hashlib
import json
import os
import subprocess
import unittest

import accepted_inputs as inputs
import assessor

CONTAINER = os.environ.get('M7_WRITER_SQL_PG_CONTAINER')
TENANT = '11111111-1111-4111-8111-111111111111'
RUN = 'synthetic-sql'
CONFIG = {'kind': 'evaluator-work-v2', 'consumer': 'evaluator-syn-completed', 'writerDriven': True}
DIGEST = hashlib.sha256(json.dumps(['evaluator-work-v2', 'evaluator-syn', *inputs.LIFECYCLE_CODEC],
                                   separators=(',', ':')).encode()).hexdigest()
HEX = 'a' * 64
MARK = "SELECT '--step--';"


def schema():
    # The columns the observer reads, named as core migrations/postgres creates them.
    return """CREATE SCHEMA nightscout;
CREATE TABLE nightscout.storage_tenant_keys (tenant_id uuid, tenant_key integer);
CREATE TABLE nightscout.storage_labels (tenant_id uuid, label_key integer, kind text, value text);
CREATE TABLE nightscout.entries_rows (tenant integer, device integer, date double precision, srv_modified bigint);
CREATE TABLE nightscout.treatments_rows (tenant integer, entered_by integer, created_ms bigint, srv_modified bigint);
CREATE TABLE nightscout.devicestatus_rows (tenant integer, device text, created_at text, "srvModified" bigint);
CREATE TABLE nightscout.tenant_write_clock (tenant_id uuid, last_stamp bigint);
CREATE TABLE nightscout.tenant_lifecycle_windows (tenant_id uuid, generation bigint, phase text);
CREATE TABLE nightscout.tenant_consumer_checkpoint (tenant_id uuid, consumer text, checkpoint bigint,
  work_observed bigint[], work_completed bigint[], work_version int, contract_digest text, work_enabled boolean,
  projection jsonb, output_revision bigint, output_identity text, output_digest text, output_restore_generation bigint);
"""


def completed_row(*, checkpoint, observed, completed, restore, result_generation, digest=DIGEST, round3_body=False,
                  input_checkpoint=None):
    # Round 4 (contract C2(2), core typed-checkpoint.js): the stored output is the computed results, with no
    # browser frame and no window rows. round3_body: the frame-carrying body without the computed alarm results.
    # input_checkpoint: a retained body (unchanged computed results) from an earlier cycle; the row's checkpoint moves on.
    body = checkpoint if input_checkpoint is None else input_checkpoint
    result = {'checkpoint': body, 'progress': 'level-window', 'generation': str(result_generation), 'properties': {}}
    output = {'tenant': TENANT, 'inputCheckpoint': body, 'checkpoint': body,
              'result': result, **({'frame': {}} if round3_body else {})}
    if not round3_body:
        result.update(emitted=[], requested=[])
    projection = json.dumps([{'kind': 'evaluator-work-v2', 'output': output}])
    return (f"INSERT INTO nightscout.tenant_consumer_checkpoint VALUES ('{TENANT}','{CONFIG['consumer']}',{checkpoint},"
            f"ARRAY[{observed},1,1,1,NULL,1],ARRAY[{completed},1,1,1,NULL,1],2,'{digest}',true,'{projection}',1,"
            f"'{HEX}','{HEX}',{restore});")


def run_case(generation, row_sql, *, sql_edit=None):
    """Baseline at `generation`, then one write at stamp 101 and the given -completed row."""
    baseline, sql = inputs.writer_queries(CONFIG, RUN)
    if sql_edit:
        sql = sql_edit(sql)
    script = '\n'.join([
        'BEGIN;', schema(),
        f"INSERT INTO nightscout.tenant_write_clock VALUES ('{TENANT}',100);",
        f"INSERT INTO nightscout.tenant_lifecycle_windows VALUES ('{TENANT}',{generation},'active');",
        f"INSERT INTO nightscout.storage_tenant_keys VALUES ('{TENANT}',1);",
        f"INSERT INTO nightscout.storage_labels VALUES ('{TENANT}',1,'device','{RUN}');",
        MARK, baseline,
        "INSERT INTO nightscout.entries_rows VALUES (1,1,7,101);",
        "UPDATE nightscout.tenant_write_clock SET last_stamp=101;",
        row_sql, MARK, sql, 'ROLLBACK;'])
    out = subprocess.run(['docker', 'exec', '-i', CONTAINER, 'psql', '-X', '-q', '-At', '-v', 'ON_ERROR_STOP=1',
                          '-U', 'postgres'], input=script, capture_output=True, text=True, check=True).stdout
    blocks = out.split('--step--')
    value = inputs.WriterCoverage(RUN, [TENANT], 0)
    value.prime(json.loads(blocks[1].strip()))
    value.capture([json.loads(line) for line in blocks[2].splitlines() if line.strip()], 1, 2)
    ack = {(TENANT, 'entries', RUN, '7'): 1}
    return assessor.assess(value.events(ack, 200), [TENANT])['components']['clinical']['classifications']


@unittest.skipUnless(CONTAINER, 'set M7_WRITER_SQL_PG_CONTAINER to a disposable PostgreSQL container')
class WriterSQL(unittest.TestCase):
    def test_covered_when_completed_clock_reaches_the_observed_floor_at_the_tenant_generation(self):
        self.assertEqual(run_case(1, completed_row(checkpoint=101, observed=910, completed=910, restore=1,
                                                   result_generation=1)), {'ON_TIME': 1})

    def test_an_output_without_the_computed_results_is_not_covered(self):
        # Red control for the round-4 output check: a frame and no computed alarm results proves nothing.
        self.assertEqual(run_case(1, completed_row(checkpoint=101, observed=910, completed=910, restore=1,
                                                   result_generation=1, round3_body=True)), {'UNMEASURED': 1})

    def test_completed_clock_below_the_floor_is_not_covered(self):
        self.assertEqual(run_case(1, completed_row(checkpoint=101, observed=910, completed=909, restore=1,
                                                   result_generation=1)), {'UNMEASURED': 1})

    def test_output_from_a_stale_restore_generation_is_not_covered(self):
        self.assertEqual(run_case(2, completed_row(checkpoint=101, observed=910, completed=910, restore=1,
                                                   result_generation=2)), {'UNMEASURED': 1})

    def test_a_row_under_another_contract_is_not_covered(self):
        three = hashlib.sha256(json.dumps(['evaluator-work-v2', 'evaluator-syn'],
                                          separators=(',', ':')).encode()).hexdigest()
        self.assertEqual(run_case(1, completed_row(checkpoint=101, observed=910, completed=910, restore=1,
                                                   result_generation=1, digest=three)), {'UNMEASURED': 1})


if __name__ == '__main__':
    unittest.main()
