"""The builder receipt is written from the built directory, in the shape case_file.build_manifest reads."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


module = importlib.util.spec_from_file_location('fixture_receipt', Path(__file__).with_name('fixture-files') / 'receipt.py')
receipt = importlib.util.module_from_spec(module)
module.loader.exec_module(receipt)

GENERATOR = {'mode': 'synthetic-history-looping-2d-v2', 'seed': 1, 'deepHistoryTenants': 100, 'deepHistoryDays': 365,
             'deepTemplateClone': 1, 'unseededTailTenants': 10}
IMAGE = 'registry.example.test/fixture@sha256:' + 'f' * 64


def built(d):
    (d / 'entries.000.csv.zst').write_bytes(b'rows')
    manifest = {'version': 1, 'keySha256': 'a' * 64, 'source': {'core': 'c' * 40, 'deploy': 'd' * 40, 'harness': 'e' * 40},
                'key': {'generator': GENERATOR, 'tenants': 3000, 'encoder': '01ac5ed31df8101a',
                        'layout': {'prefix': 'nsdemo', 'storageKeysNamespace': 'nsdemo_storagekeys'},
                        'catalogue': {'entries': 'b' * 64}},
                'sets': {'served': [[0, 2690]], 'follower': [[2690, 2990]], 'import': [[2990, 3000]]},
                'documents': {'entries': 1}, 'files': [{'name': 'entries.000.csv.zst'}], 'shards': 1}
    (d / 'MANIFEST.json').write_text(json.dumps(manifest))
    subprocess.run('sha256sum entries.000.csv.zst MANIFEST.json > SHA256SUMS', shell=True, cwd=d, check=True)


class FixtureReceipt(unittest.TestCase):
    def test_receipt_carries_what_the_case_reads_and_the_generator(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            built(d)
            r = receipt.receipt(d, image=IMAGE, tool='tool@sha256:' + '1' * 64, image_id='sha256:' + '2' * 64)
            self.assertEqual((r['reference'], r['imageId'], r['tenants'], r['storageLayout']),
                             (IMAGE, 'sha256:' + '2' * 64, 3000, 'lean'))
            self.assertEqual(r['manifestSha256'], hashlib.sha256((d / 'MANIFEST.json').read_bytes()).hexdigest())
            self.assertEqual((r['generator'], r['catalogue'], r['source']['harness']), (GENERATOR, {'entries': 'b' * 64}, 'e' * 40))
            # A changed file after the build is refused, never receipted.
            (d / 'entries.000.csv.zst').write_bytes(b'other')
            with self.assertRaisesRegex(receipt.Refused, 'FIXTURE_RECEIPT_CHECKSUM'):
                receipt.receipt(d, image=IMAGE, tool='t', image_id='sha256:' + '2' * 64)

    def test_an_image_reference_without_a_digest_is_refused(self):
        with self.assertRaisesRegex(receipt.Refused, 'FIXTURE_RECEIPT_IMAGE_REFERENCE'):
            receipt.image_identity('registry.example.test/fixture:latest', 'a' * 64)


if __name__ == '__main__':
    unittest.main()
