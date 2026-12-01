"""The paid launcher's prepaid proof check accepts a full-count LOADED receipt in either storage layout, and only
with the receipt that layout's binding produces.

Run: /usr/bin/python3 -B -m unittest test_qualify_proof
"""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
PROOF = runpy.run_path(str(HERE / 'paid-launcher/qualify-proof.py'))
validate, bind_files = PROOF['validate'], PROOF['bind_files']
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


TOOL = 'registry.example/tool@sha256:' + '1' * 64
FIXTURE_IMAGE = 'registry.example/fixture@sha256:' + '2' * 64
CATALOGUE = {k: H for k in ('entries', 'devicestatus', 'treatments', 'profile', 'clock', 'control', 'eval_checkpoint',
                            'storageKeys')}


def files_folder(root, *, tenants=10, seeded=8, streams=4, edit=None, manifest_edit=None):
    """A restore-local.sh output folder for a synthetic fixture: restore.cjs's LOADED receipt, the fixture's MANIFEST,
    the tool image and the request. An unseeded tail (tenants - seeded) is the case's import set."""
    folder = root / 'files'
    folder.mkdir()
    manifest = {'version': 1, 'keySha256': '3' * 64, 'seededTenants': seeded, 'source': SOURCE,
                'documents': dict(COUNTS),
                'key': {'generator': SPEC, 'tenants': tenants, 'catalogue': CATALOGUE,
                        'layout': {'prefix': 'nsdemo', 'storageKeysNamespace': 'nsdemo_storagekeys'}}}
    if manifest_edit:
        manifest_edit(manifest)
    data = json.dumps(manifest).encode()
    collections = {name: {'documents': count, 'files': streams, 'copySeconds': 1.0, 'rebuiltIndexes': 2,
                          'indexSeconds': 0.5, 'indexes': [name + '_tenant_time'], 'witnesses': tenants,
                          'sha256': H, 'contentSha256': H} for name, count in COUNTS.items()}
    collections['devicestatus']['seal'] = {'mode': 'staged', 'hot': 1000, 'sealedDocuments': COUNTS['devicestatus'] - 1000}
    value = {'version': 1, 'status': 'LOADED', 'streams': streams, 'history': dict(SPEC, anchorUnixMs=1000),
             'tenants': tenants, 'seededTenants': seeded, 'source': SOURCE, 'postgres': '16', 'dataChecksums': 'on',
             'walLevel': 'minimal', 'catalogue': CATALOGUE, 'collections': collections,
             'storageKeysNamespace': 'nsdemo_storagekeys', 'documents': sum(COUNTS.values()),
             'fixture': {'keySha256': '3' * 64, 'manifestSha256': hashlib.sha256(data).hexdigest()},
             'isolation': {'login': 'api', 'unboundRows': 0, 'scopes': 2, 'foreignRows': 0, 'populatedControl': True},
             'pendingAtMs': 2000, 'loadSeconds': 500.0}
    if edit:
        edit(value)
    (folder / 'MANIFEST.json').write_bytes(data)
    (folder / 'receipt.json').write_text(json.dumps(value))
    (folder / 'request.json').write_text(json.dumps({'runId': 'local'}))
    (folder / 'tool-image').write_text(TOOL + '\n')
    return folder


class FixtureFilesProof(unittest.TestCase):
    """The paid launcher accepts the fixture-files restore receipt (restore.cjs LOADED) with counts from the restored
    fixture's MANIFEST, and binds it to the case's builder receipt, streams, pins and history."""
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def refused(self, folder, code):
        with self.assertRaises(ValueError) as caught:
            validate(folder)
        self.assertEqual(str(caught.exception), code)

    def test_a_restore_local_receipt_with_an_unseeded_tail_is_accepted(self):
        evidence, receipt, cleanup = validate(files_folder(self.root))
        self.assertEqual((evidence['kind'], evidence['storageLayout'], evidence['case'], evidence['streams']),
                         ('fixture-files', 'lean', 'local', 4))
        self.assertEqual((receipt['tenants'], receipt['seededTenants'], cleanup['namespace']), (10, 8, None))

    def test_counts_come_from_the_manifest_the_receipt_restored(self):
        def fewer(value):
            value['collections']['entries']['documents'] -= 1
            value['documents'] -= 1
        self.refused(files_folder(self.root, edit=fewer), 'FIXTURE_PROOF_DOCUMENT_COUNT')

    def test_another_manifest_is_refused(self):
        self.refused(files_folder(self.root, edit=lambda v: v['fixture'].update(manifestSha256='4' * 64)),
                     'FIXTURE_PROOF_MANIFEST')

    def test_a_kept_database_container_is_not_a_cleaned_proof(self):
        folder = files_folder(self.root)
        (folder / 'container').write_text('fixture-restore-1\n')
        self.refused(folder, 'PREPAID_FIXTURE_CLEANUP')

    def test_the_proof_binds_to_the_case_builder_streams_catalogue_and_history(self):
        folder = files_folder(self.root)
        evidence, receipt, _ = validate(folder)
        builder = {'manifestSha256': receipt['fixture']['manifestSha256'], 'keySha256': '3' * 64, 'toolImage': TOOL,
                   'reference': FIXTURE_IMAGE, 'catalogue': dict(receipt['catalogue'])}
        options = {'image': FIXTURE_IMAGE, 'streams': 4}
        history = dict(SPEC, anchorUnixMs=5)
        bind_files(evidence, receipt, builder, options, history)
        # Not keyed by commits (brittle-check-removal): a restore at other core and deploy commits binds.
        bind_files(evidence, dict(receipt, source=dict(receipt['source'], core='7' * 40, deploy='8' * 40)), builder, options, history)
        for label, args in {
                'manifest': (dict(builder, manifestSha256='5' * 64), options, history),
                'image': (dict(builder, toolImage='other@sha256:' + '6' * 64), options, history),
                'streams': (builder, dict(options, streams=1), history),
                'catalogue': (dict(builder, catalogue=dict(builder['catalogue'], entries='9' * 64)), options, history),
                'history': (builder, options, dict(history, seed=1))}.items():
            with self.subTest(label), self.assertRaisesRegex(ValueError, 'PREPAID_FIXTURE_CANDIDATE_MISMATCH:' + label):
                bind_files(evidence, receipt, *args)

if __name__ == '__main__':
    unittest.main()
