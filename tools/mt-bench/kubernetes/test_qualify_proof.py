"""The paid launcher's prepaid proof check accepts a full-count LOADED receipt in either storage layout, and only
with the receipt that layout's binding produces.

Run: /usr/bin/python3 -B -m unittest test_qualify_proof
"""
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
validate = runpy.run_path(str(HERE / 'paid-launcher/qualify-proof.py'))['validate']
# Lane C's retained document-layout proof on this workstation (not in Git). Used read-only when present.
PREPAID = Path(os.environ.get('PREPAID_PROOF_DIR',
                              '/mnt/data/nightscout-workspace/artifacts/bulk-fixture-20261125/prepaid/full10k-retry'))
TENANTS = 10000
COUNTS = {'entries': 5886720, 'devicestatus': 8002160, 'treatments': 3744779, 'profile': 11736}
SPEC = {'mode': 'synthetic-history-looping-2d-v2', 'seed': 20261121}
SOURCE = {'core': 'a' * 40, 'deploy': 'b' * 40, 'harness': 'c' * 40}
H = '0' * 64


def receipt(layout):
    streams = 1 if layout == 'lean' else 4
    collections = {}
    for name, count in COUNTS.items():
        split = [TENANTS // streams] * streams
        docs = [count // streams] * streams
        docs[0] += count - sum(docs)
        indexes = ([name + '_tenant_time', 'storage_tenant_keys_pkey'] if layout == 'lean' and name in ('entries', 'treatments')
                   else [name + '_tenant_modified'])
        collections[name] = {'documents': count, 'copySeconds': 100.0, 'indexSeconds': 10.0, 'rebuiltIndexes': 2,
                             'indexes': indexes, 'witnesses': TENANTS, 'sha256': H, 'contentSha256': H,
                             'shards': [{'tenants': t, 'documents': d, 'copySeconds': 100.0} for t, d in zip(split, docs)]}
    value = {'version': 1, 'status': 'LOADED', 'streams': streams, 'history': dict(SPEC, anchorUnixMs=1000),
             'tenants': TENANTS, 'seededTenants': TENANTS, 'source': SOURCE, 'postgres': '16', 'dataChecksums': 'on',
             'catalogue': {k: H for k in ('entries', 'devicestatus', 'treatments', 'profile', 'clock', 'control',
                                          'eval_checkpoint')},
             'collections': collections, 'documents': sum(COUNTS.values()),
             'isolation': {'login': 'api', 'unboundRows': 0, 'scopes': 2, 'foreignRows': 0, 'populatedControl': True},
             'pendingAtMs': 2000, 'loadSeconds': 500.0, 'jobSeconds': 510.0, 'namespace': 'ns-synth-proof',
             'runId': 'proof', 'namespaceUid': 'n-uid', 'postgresPodUid': 'pg-uid', 'jobUid': 'job-uid',
             'builderPodUid': 'b-uid', 'jobStartedAt': 't0', 'jobCompletedAt': 't1', 'image': 'img@sha256:' + H,
             'observedImageId': 'img@sha256:' + H}
    if layout == 'lean':
        value.update(storageKeysNamespace='nsdemo_storagekeys', walLevel='minimal', copyFreeze=True)
    return value


def binding(layout):
    inputs = {'namespace': 'ns-synth-proof', 'runId': 'proof', 'tenantCount': TENANTS,
              'sourceCommit': SOURCE['core'], 'imageDeployCommit': SOURCE['deploy'],
              'postgresSettings': {'max_wal_size': '12GB'}}
    inventory = {'namespace': 'ns-synth-proof', 'runId': 'proof', 'sourceCommit': SOURCE['core'],
                 'imageDeployCommit': SOURCE['deploy']}
    if layout == 'lean':
        inputs['storageKeysNamespace'] = inventory['storageKeysNamespace'] = 'nsdemo_storagekeys'
        inputs['postgresSettings'].update(wal_level='minimal', max_wal_senders='0')
    return inputs, inventory


class QualifyProof(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / 'expected-counts.json').write_text(json.dumps(
            {'full10k': {'collections': COUNTS, 'documents': sum(COUNTS.values())}}))

    def folder(self, layout, *, edit=None, bind=None, name=None):
        folder = self.root / (name or layout)
        folder.mkdir()
        value = receipt(layout)
        inputs, inventory = binding(bind or layout)
        if edit:
            edit(value, inputs, inventory)
        files = {'loaded-receipt.json': value, 'inputs.json': inputs, 'inventory.json': inventory,
                 'source.json': SOURCE, 'spec.json': SPEC,
                 'absence.json': {'namespace': 'ns-synth-proof', 'runId': 'proof', 'absent': True},
                 'loaded-capture-binding.json': {k: value[k] for k in ('namespace', 'runId', 'namespaceUid',
                                                                      'postgresPodUid', 'jobUid', 'jobStartedAt')}}
        for name, data in files.items():
            (folder / name).write_text(json.dumps(data))
        return folder

    def refused(self, folder, code):
        with self.assertRaises(ValueError) as caught:
            validate(folder)
        self.assertEqual(str(caught.exception), code)

    def test_document_and_lean_full_count_receipts_are_accepted_with_their_layout(self):
        for layout in ('document', 'lean'):
            evidence, _, _ = validate(self.folder(layout))
            self.assertEqual((evidence['storageLayout'], evidence['fixtureStatus']), (layout, 'LOADED'))

    def test_the_tenant_count_is_the_proofs_own_not_a_constant(self):
        global TENANTS
        saved = TENANTS
        TENANTS = 3000
        self.addCleanup(globals().__setitem__, 'TENANTS', saved)
        (self.root / 'expected-counts.json').write_text(json.dumps(
            {'full3k': {'collections': COUNTS, 'documents': sum(COUNTS.values())}}))
        evidence, attested, _ = validate(self.folder('document', name='k3'))
        self.assertEqual((evidence['fixtureStatus'], attested['tenants']), ('LOADED', 3000))
        # A receipt whose seeded count differs from its binding's is still refused.
        self.refused(self.folder('document', name='k3bad', edit=lambda r, i, v: r.update(seededTenants=2999)),
                     'PREPAID_FIXTURE_TENANT_COUNT')

    def test_a_receipt_from_the_other_layout_is_refused(self):
        self.refused(self.folder('lean', bind='document'), 'PREPAID_FIXTURE_LAYOUT_RECEIPT')
        self.refused(self.folder('document', bind='lean'), 'PREPAID_FIXTURE_LEAN_LOAD')

    def test_each_lean_load_property_is_required(self):
        cases = {
            'wal': lambda r, i, v: r.update(walLevel='replica'),
            'freeze': lambda r, i, v: r.pop('copyFreeze'),
            'keys': lambda r, i, v: r.update(storageKeysNamespace='other_keys'),
            'streams': lambda r, i, v: r.update(streams=4),
        }
        for label, edit in cases.items():
            with self.subTest(label):
                self.refused(self.folder('lean', edit=edit, name=label), 'PREPAID_FIXTURE_LEAN_LOAD')

    def test_a_lean_binding_needs_minimal_wal_and_agreeing_namespaces(self):
        self.refused(self.folder('lean', edit=lambda r, i, v: i['postgresSettings'].update(wal_level='replica')),
                     'PREPAID_FIXTURE_LEAN_BINDING')
        self.refused(self.folder('lean', edit=lambda r, i, v: v.pop('storageKeysNamespace'), name='inventory'),
                     'PREPAID_FIXTURE_LAYOUT_BINDING')

    def test_a_lean_index_witness_must_use_the_lean_heap_index(self):
        def edit(r, i, v):
            r['collections']['treatments']['indexes'] = ['storage_tenant_keys_pkey']
        self.refused(self.folder('lean', edit=edit), 'PREPAID_FIXTURE_LEAN_INDEX:treatments')

    def test_the_shared_checks_still_apply_to_a_lean_receipt(self):
        self.refused(self.folder('lean', edit=lambda r, i, v: r['collections']['entries'].update(witnesses=9999)),
                     'PREPAID_FIXTURE_INDEX_WITNESS:entries')
        self.refused(self.folder('lean', edit=lambda r, i, v: r.update(dataChecksums='off'), name='checksums'),
                     'PREPAID_FIXTURE_CHECKSUMS')

    @unittest.skipUnless((PREPAID / 'loaded-receipt.json').is_file(), 'retained document proof not on this host')
    def test_the_retained_document_proof_still_qualifies(self):
        evidence, _, _ = validate(PREPAID)
        self.assertEqual((evidence['storageLayout'], evidence['fixtureStatus']), ('document', 'LOADED'))


if __name__ == '__main__':
    unittest.main()
