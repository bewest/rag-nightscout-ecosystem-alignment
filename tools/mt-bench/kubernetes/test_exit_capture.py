"""Offline: the builder Job and the primer record why a Pod ended (logs --previous, lastState.terminated, final state)
through a fake kubectl executable; nothing here touches a cluster."""
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

import test_adapter  # noqa: F401 - puts the shared modules (contract) on the path
import exit_capture
import fixture

FAKE = '''#!/usr/bin/env python3
import json, sys
args = [a for a in sys.argv[5:] if not a.startswith('--request-timeout')]
root = %r
with open(root + '/calls.log', 'a') as log:
    log.write(json.dumps(args) + '\\n')
table = json.load(open(root + '/responses.json'))
key = ' '.join(args)
for prefix, reply in table.items():
    if key.startswith(prefix):
        if reply.get('fail'):
            sys.stderr.write(reply['fail'])
            sys.exit(1)
        sys.stdout.write(reply['out'] if isinstance(reply['out'], str) else json.dumps(reply['out']))
        sys.exit(0)
sys.stderr.write('fake kubectl: no response for ' + key)
sys.exit(1)
'''
TERMINATED = {'exitCode': 137, 'reason': 'OOMKilled', 'signal': 9, 'startedAt': '2026-11-26T06:50:00Z',
              'finishedAt': '2026-11-26T06:52:00Z'}


def pod(name, uid, status):
    return {'metadata': {'name': name, 'uid': uid}, 'spec': {}, 'status': {'containerStatuses': [dict(name='c', **status)]}}


class Fake:
    def __init__(self, responses):
        self.dir = tempfile.TemporaryDirectory()
        root = Path(self.dir.name)
        (root/'responses.json').write_text(json.dumps(responses))
        binary = root/'kubectl'
        binary.write_text(FAKE % str(root))
        binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
        self.argv = [str(binary), '--context', 'ctx', '-n', 'ns']
        self.root = root

    def calls(self):
        log = self.root/'calls.log'
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


class CaptureTests(unittest.TestCase):
    def capture(self, responses, **kwargs):
        fake = Fake(responses)
        self.addCleanup(fake.dir.cleanup)
        out = Path(tempfile.mkdtemp())/'evidence'
        rows = exit_capture.capture(fake.argv, out, **kwargs)
        return fake, out, rows

    def test_a_job_pod_that_died_once_keeps_its_terminated_state_and_log(self):
        died = pod('builder-x', 'u1', {'restartCount': 0, 'state': {'terminated': TERMINATED}})
        fake, out, rows = self.capture({'get pods -l job-name=bulk': {'out': {'items': [died]}},
                                        'logs builder-x': {'out': 'out of memory\n'}}, job='bulk')
        row, = rows
        self.assertEqual((row['terminated']['exitCode'], row['terminated']['reason'], row['final']), (137, 'OOMKilled', True))
        self.assertEqual((out/'exits'/row['logFile']).read_text(), 'out of memory\n')
        self.assertEqual(json.loads((out/'exits'/'exits.json').read_text()), rows)
        self.assertFalse(any('--previous' in call for call in fake.calls()))

    def test_a_restarted_container_keeps_previous_logs_and_last_state(self):
        restarted = pod('primer-x', 'u2', {'restartCount': 1, 'lastState': {'terminated': TERMINATED},
                                           'state': {'running': {}}})
        fake, out, rows = self.capture({'get pods -l job-name=primer': {'out': {'items': [restarted]}},
                                        'logs primer-x': {'out': 'fatal: exit\n'}}, job='primer')
        row, = rows
        self.assertEqual(row['lastTerminated']['reason'], 'OOMKilled')
        self.assertEqual((out/'exits'/row['logFile']).read_text(), 'fatal: exit\n')
        self.assertTrue(any('--previous' in call for call in fake.calls() if call[0] == 'logs'))

    def test_a_clean_exit_and_a_running_pod_record_nothing(self):
        done = pod('ok', 'u3', {'restartCount': 0, 'state': {'terminated': dict(TERMINATED, exitCode=0, reason='Completed')}})
        up = pod('up', 'u4', {'restartCount': 0, 'state': {'running': {}}})
        _, out, rows = self.capture({'get pods -l job-name=bulk': {'out': {'items': [done, up]}}}, job='bulk')
        self.assertEqual(rows, [])
        self.assertFalse((out/'exits').exists())

    def test_an_unreadable_log_still_records_the_exit_reason(self):
        died = pod('builder-x', 'u1', {'restartCount': 0, 'state': {'terminated': TERMINATED}})
        _, out, rows = self.capture({'get pods -l job-name=bulk': {'out': {'items': [died]}},
                                     'logs builder-x': {'fail': 'container log not available'}}, job='bulk')
        row, = rows
        self.assertEqual(row['terminated']['reason'], 'OOMKilled')
        self.assertIn('logError', row)
        self.assertNotIn('logFile', row)

    def test_a_failed_pod_listing_is_recorded_and_does_not_raise(self):
        _, out, rows = self.capture({'get pods': {'fail': 'forbidden'}}, job='bulk')
        self.assertEqual(rows, [])
        self.assertEqual(json.loads((out/'exit-capture-errors.json').read_text())[0]['error'], 'CalledProcessError')

    def test_a_second_capture_with_the_same_state_adds_nothing(self):
        died = pod('builder-x', 'u1', {'restartCount': 0, 'state': {'terminated': TERMINATED}})
        fake = Fake({'get pods -l job-name=bulk': {'out': {'items': [died]}}, 'logs builder-x': {'out': 'x'}})
        self.addCleanup(fake.dir.cleanup)
        out, state = Path(tempfile.mkdtemp())/'e', {}
        exit_capture.capture(fake.argv, out, job='bulk', state=state)
        self.assertEqual(len(exit_capture.capture(fake.argv, out, job='bulk', state=state)), 1)


class ReaderTests(unittest.TestCase):
    JOB = {'metadata': {'name': 'primer'}, 'spec': {'activeDeadlineSeconds': 600, 'template': {'metadata': {'labels': {}},
           'spec': {'containers': [{'name': 'primer', 'image': 'i', 'imagePullPolicy': 'IfNotPresent', 'securityContext': {},
                                    'resources': {}}], 'volumes': [{'name': 'client-state', 'emptyDir': {}}]}}}}
    INVENTORY = {'namespace': 'ns', 'results': {'primer': {'file': 'tenants.json'}}, 'storage': {'claims': {}}}

    def test_a_reader_pod_that_terminates_keeps_the_exit_reason_before_it_is_deleted(self):
        reader_pod = {'metadata': {'name': 'fixture-reader-x', 'uid': 'r1'}, 'spec': {},
                      'status': {'phase': 'Failed', 'containerStatuses': [dict(name='reader', restartCount=0,
                                                                                state={'terminated': TERMINATED})]}}
        fake = Fake({'get pod fixture-reader-x': {'out': reader_pod}, 'get pods -l job-name=primer': {'out': {'items': []}},
                     'logs fixture-reader-x': {'out': 'reader log\n'}, 'delete pod': {'out': ''}})
        self.addCleanup(fake.dir.cleanup)
        directory = Path(tempfile.mkdtemp())/'fixture'
        with self.assertRaisesRegex(RuntimeError, 'K8S_FIXTURE_POD_TERMINATED'):
            fixture.read_roster(fake.argv, self.JOB, self.INVENTORY, directory, 0, 1e12, 'pod',
                                {'name': 'fixture-reader-x', 'uid': 'r1', 'node': 'n1'})
        rows = json.loads((directory/'exits'/'exits.json').read_text())
        self.assertEqual((rows[0]['pod'], rows[0]['terminated']['reason']), ('fixture-reader-x', 'OOMKilled'))
        calls = fake.calls()
        first_log = next(i for i, c in enumerate(calls) if c[0] == 'logs')
        delete = next(i for i, c in enumerate(calls) if c[0] == 'delete')
        self.assertLess(first_log, delete, 'the reason is read before the reader Pod is deleted')


if __name__ == '__main__':
    unittest.main()
