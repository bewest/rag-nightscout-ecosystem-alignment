"""Capacity admission records a bound LOADED restore receipt before evaluator catch-up."""

import argparse
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


module = importlib.util.spec_from_file_location(
    'fixture_files_run', Path(__file__).with_name('fixture-files') / 'run.py')
fixture = importlib.util.module_from_spec(module)
module.loader.exec_module(fixture)


class FixtureFilesRestoreReceipts(unittest.TestCase):
    def run_fixture(self, directory, *, catchup=None, postgres_changed=False, job_failed=False, manifest=None, pinned=None, anchor=None):
        args = argparse.Namespace(context='capacity-test', consumer='evaluator-test-completed',
                                  image='registry.example.test/builder@sha256:' + 'a' * 64,
                                  load_timeout=600, catchup_timeout=catchup, cpu='500m', memory='512Mi',
                                  uuid_handling=True, streams=4, evidence_key=None, output=directory/'receipt.json',
                                  anchor=anchor, manifest_sha256=pinned)
        source = {key: char * 40 for key, char in zip(('core', 'deploy', 'harness'), 'bcd')}
        namespace, rid = 'ns-synth-fixture', 'fixture-test'
        inputs = {
            'inventory': {'namespace': namespace, 'runId': rid, 'profile': 'existing-capacity',
                          'prefix': 'testing', 'sourceCommit': source['core'],
                          'imageDeployCommit': source['deploy'], 'postgresDataChecksums': {'enabled': True}},
            'roster': [{'id': f'00000000-0000-4000-8000-{i:012d}', 'host': f'{i}.test'} for i in range(2)],
            'spec': {}, 'source': source,
        }
        for key, document in inputs.items():
            path = directory / f'{key}.json'
            path.write_text(json.dumps(document))
            setattr(args, key, path)

        owned = {'uid': 'namespace-uid', 'labels': {fixture.OWNER: rid}}
        created = {'uid': 'job-uid'}
        postgres_reads = iter(['postgres-uid', 'other' if postgres_changed else 'postgres-uid', 'postgres-uid'])

        retired = []

        def call(kube, command, value=None, timeout=30):
            if command[0] == 'delete':
                retired.append(command[1])
                return ''
            if command[0] == 'create':
                return json.dumps({'metadata': created}) if value['kind'] == 'Job' else ''
            if command[0] == 'logs':
                return json.dumps({'status': 'LOADED', 'source': source, 'streams': 4,
                                   'tenants': 2, 'dataChecksums': 'on',
                                   'fixture': {'manifestSha256': manifest or 'e' * 64}})
            responses = {
                'namespace': {'metadata': owned},
                'statefulset': {'metadata': owned, 'spec': {'template': {
                    'metadata': {'labels': {'store': 'postgres'}},
                    'spec': {'containers': [{'env': [{'name': 'POSTGRES_INITDB_ARGS', 'value': '--data-checksums'}]}]}}}},
                'service': {'metadata': owned, 'spec': {'selector': {'store': 'postgres'},
                                                        'type': 'ClusterIP', 'ports': [{'port': 5432}]}},
                'job': {'metadata': created, 'status': {'conditions': [{'type': 'Failed' if job_failed else 'Complete', 'status': 'True'}]}},
                'pods': {'items': [{'metadata': {'uid': 'builder-uid',
                                                 'ownerReferences': [{'uid': 'job-uid', 'controller': True}]},
                                    'spec': {'containers': [{'image': args.image}]},
                                    'status': {'containerStatuses': [{'imageID': args.image,
                                                                         'state': {'terminated': {'exitCode': 0}}}]}}]},
            }
            if command[1] == 'pod':
                return json.dumps({'metadata': {'uid': next(postgres_reads)}})
            if command[1] == 'pods' and 'job' in retired:
                return json.dumps({'items': []})
            return json.dumps(responses[command[1]])

        with patch.object(fixture, 'invoke', side_effect=call), patch.object(
                fixture, 'catch_up', return_value={'samples': [{'tenants': 2}]}) as wait:
            record = fixture.run(args)
        self.assertEqual(wait.call_count, int(catchup is not None))
        self.assertEqual(record, json.loads(args.output.read_bytes()))
        return record

    def test_load_succeeds_without_waiting_for_evaluator(self):
        with TemporaryDirectory() as directory:
            loaded = self.run_fixture(Path(directory))
        self.assertEqual(loaded['status'], 'LOADED')
        self.assertEqual(loaded['namespaceUid'], 'namespace-uid')
        self.assertEqual(loaded['postgresPodUid'], 'postgres-uid')
        self.assertEqual(loaded['jobUid'], 'job-uid')
        self.assertEqual(loaded['builderPodUid'], 'builder-uid')
        self.assertIs(loaded['jobRetired'], True)

    def test_a_failed_builder_job_keeps_its_exit_reason_before_anything_deletes_it(self):
        with TemporaryDirectory() as directory, patch('exit_capture.capture', return_value=[]) as keep:
            with self.assertRaises(RuntimeError):
                self.run_fixture(Path(directory), job_failed=True)
        (kube, evidence), kwargs = keep.call_args
        self.assertEqual((kwargs, evidence.name), ({'job': fixture.NAME}, 'receipt.json.exits'))

    def test_a_loaded_builder_keeps_no_exit_capture(self):
        with TemporaryDirectory() as directory, patch('exit_capture.capture') as keep:
            self.run_fixture(Path(directory))
        keep.assert_not_called()

    def test_existing_explicit_catchup_keeps_its_verified_receipt(self):
        with TemporaryDirectory() as directory:
            self.assertEqual(self.run_fixture(Path(directory), catchup=300)['status'], 'VERIFIED')

    def test_a_receipt_without_the_pinned_manifest_is_not_loaded(self):
        with TemporaryDirectory() as directory:
            self.assertEqual(self.run_fixture(Path(directory), pinned='e' * 64)['status'], 'LOADED')
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, 'BULK_FIXTURE_LOAD_RECEIPT'):
                self.run_fixture(Path(directory), pinned='f' * 64)
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, 'BULK_FIXTURE_LOAD_RECEIPT'):
                self.run_fixture(Path(directory), manifest='not-a-digest')

    def test_off_kind_only_the_anchor_catchup_alarms_derive_is_fresh(self):
        import time
        step = 300000
        now = time.time() * 1000
        derived = (int(now) - 60 * 60000 - 1) // step * step      # catchup_alarms.restore_anchor_ms at warnMins 60
        with TemporaryDirectory() as directory:
            self.assertEqual(self.run_fixture(Path(directory), anchor=derived)['status'], 'LOADED')
        for stale in (derived - step, int(now) // step * step + step):
            with TemporaryDirectory() as directory:
                with self.assertRaisesRegex(ValueError, 'BULK_FIXTURE_ANCHOR_MUST_BE_FRESH'):
                    self.run_fixture(Path(directory), anchor=stale)

    def test_replaced_postgres_pod_cannot_get_a_loaded_receipt(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'BULK_FIXTURE_BINDING_CHANGED'):
                self.run_fixture(Path(directory), postgres_changed=True)
            self.assertFalse((Path(directory)/'receipt.json').exists())
