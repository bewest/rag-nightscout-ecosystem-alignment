"""Write the builder receipt a case file's pins.builder.receipt names, for one built fixture directory and its image.

usage: receipt.py <fixture dir> --image <repository@sha256:...> --tool <tool image reference> --out <receipt.json>
                  [--where TEXT]

Reads only the built directory and the local image: `sha256sum -c SHA256SUMS` in the directory, MANIFEST.json (key,
source, sets, documents, build timings), `docker image inspect` of the image (its id and that the reference is one of
its repository digests), and the image's own /fixture/MANIFEST.json digest, which must equal the directory's. Nothing
is rebuilt or pushed. The receipt carries what case_file.build_manifest reads (reference, imageId, source, storageLayout,
tenants, catalogue) and the key's generator spec, which the case checks against its history (CASE_FIXTURE_HISTORY_SPEC)
before a restore would refuse it (restore.cjs FIXTURE_FILES_SPEC)."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

DIGEST_REFERENCE = re.compile(r'[^\s@]+@sha256:[0-9a-f]{64}')


class Refused(RuntimeError):
    pass


def need(ok, code):
    if not ok:
        raise Refused(code)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def docker(*argv):
    run = subprocess.run(['docker', *argv], capture_output=True, text=True)
    need(run.returncode == 0, 'FIXTURE_RECEIPT_DOCKER:' + ' '.join(argv[:2]))
    return run.stdout


def image_identity(reference, manifest_sha256):
    """The local image's id; the reference must be one of its repository digests and carry this directory."""
    need(DIGEST_REFERENCE.fullmatch(reference), 'FIXTURE_RECEIPT_IMAGE_REFERENCE')
    info = json.loads(docker('image', 'inspect', '--format', '{{json .}}', reference))
    need(reference in (info.get('RepoDigests') or []), 'FIXTURE_RECEIPT_IMAGE_DIGEST')
    inside = docker('run', '--rm', '--network', 'none', '--entrypoint', 'sha256sum', reference, '/fixture/MANIFEST.json')
    need(inside.split()[0] == manifest_sha256, 'FIXTURE_RECEIPT_IMAGE_CONTENT')
    return info['Id']


def receipt(directory, *, image, tool, where=None, image_id=None):
    d = Path(directory)
    sums = subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], cwd=d, capture_output=True, text=True)
    need(sums.returncode == 0, 'FIXTURE_RECEIPT_CHECKSUM')
    manifest_sha256 = sha256(d / 'MANIFEST.json')
    manifest = json.loads((d / 'MANIFEST.json').read_bytes())
    key = manifest['key']
    need(manifest.get('version') == 1 and re.fullmatch('[0-9a-f]{64}', str(manifest.get('keySha256'))), 'FIXTURE_RECEIPT_MANIFEST')
    need(set(manifest['source']) >= {'core', 'deploy', 'harness'}, 'FIXTURE_RECEIPT_SOURCE')
    generator = key['generator']
    if image_id is None:
        image_id = image_identity(image, manifest_sha256)
    out = {
        'reference': image, 'imageId': image_id,
        'source': {k: manifest['source'][k] for k in ('core', 'deploy', 'harness')},
        # The one schema's entries and treatments are the lean layout (case_file.py still names it in the case).
        'storageLayout': 'lean',
        'tenants': key['tenants'],
        'manifestSha256': manifest_sha256, 'keySha256': manifest['keySha256'],
        'kind': 'fixture-files',
        'catalogue': key['catalogue'],
        'generator': generator,
        **({'sets': manifest['sets']} if manifest.get('sets') else {}),
        'toolImage': tool,
        'encoder': key['encoder'],
        'sha256sumsSha256': sha256(d / 'SHA256SUMS'),
        'build': {'where': where or 'fixture-files/build-local.sh', 'builtAt': manifest.get('builtAt'),
                  'shards': manifest.get('shards'), 'postgres': manifest.get('postgres'),
                  'buildSeconds': manifest.get('buildSeconds'), 'documents': manifest.get('documents'),
                  'files': len(manifest['files']),
                  'deep': {'tenants': generator.get('deepHistoryTenants', 0), 'days': generator.get('deepHistoryDays'),
                           'templateClone': generator.get('deepTemplateClone', 0)},
                  'writtenBy': 'fixture-files/receipt.py'},
    }
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('directory')
    p.add_argument('--image', required=True)
    p.add_argument('--tool', required=True)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--where')
    a = p.parse_args(argv)
    try:
        need(not a.out.exists(), 'FIXTURE_RECEIPT_EXISTS')
        value = receipt(a.directory, image=a.image, tool=a.tool, where=a.where)
    except Refused as error:
        print(error, file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(value, indent=1) + '\n')
    print(json.dumps({'receipt': str(a.out), 'keySha256': value['keySha256'], 'manifestSha256': value['manifestSha256'],
                      'imageId': value['imageId']}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
