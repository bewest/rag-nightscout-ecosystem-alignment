"""One case packet in the evidence store: progressive upload, a sha256 seal, and local verification.

Layout under the store: `<campaign>/cases/<case>/attempt-<n>/files/<relative path>` for the packet, and
`<campaign>/cases/<case>/attempt-<n>/SEAL.json` written last. A seal lists every file with its sha256 and size; an
attempt without a seal is still being written (or its controller died before sealing it, see campaign.py resume).

`verify(directory, seal)` is the only judge of a fetched packet: a file missing, altered, or present but unlisted is a
failure. collect deletes nothing it has not verified this way.
"""
import hashlib
import json
import os
from pathlib import Path
import time

SEAL = 'SEAL.json'
FILES = 'files/'
# Never uploaded: private material and live-process scratch. A packet holds evidence, not credentials.
EXCLUDE_SUFFIXES = ('.private.json', '.private.jsonl', '.lock')
EXCLUDE_NAMES = {'kubeconfig', '.window', '.restart'}


class SealError(ValueError):
    def __init__(self, code, files=()):
        super().__init__(code)
        self.code, self.files = code, sorted(files)


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def included(rel):
    name = rel.rsplit('/', 1)[-1]
    return name not in EXCLUDE_NAMES and not name.endswith(EXCLUDE_SUFFIXES)


def walk(directory):
    """{relative path: (sha256, bytes)} for every regular, non-excluded file; symlinks are not evidence."""
    directory = Path(directory)
    out = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink() or not path.is_file():
            continue
        rel = path.relative_to(directory).as_posix()
        if included(rel):
            try:
                out[rel] = (digest(path), path.stat().st_size)
            except FileNotFoundError:
                continue   # renamed or removed while the case runs (a writer's temporary file)
    return out


class Bounded:
    """The first `size` bytes of an open binary file, read in blocks from its start."""
    def __init__(self, stream, size):
        self.stream, self.left = stream, size
        stream.seek(0)

    def read(self, n=-1):
        n = self.left if n is None or n < 0 else min(n, self.left)
        data = self.stream.read(n) if n else b''
        self.left -= len(data)
        return data

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)

    def readable(self):
        return True


class FileBody:
    """An upload body that stays on disk: the first `size` bytes of an open file, with their sha256. The evidence store
    sends it in blocks (evidence_store.Store); a store that wants bytes reads it whole with bytes(body)."""
    def __init__(self, stream, size, sha256):
        self.stream, self.size, self.sha256 = stream, size, sha256

    def __len__(self):
        return self.size

    def __bytes__(self):
        return Bounded(self.stream, self.size).read()

    def reader(self):
        return Bounded(self.stream, self.size)


def file_body(stream):
    """FileBody of an open file as it is now: its size, and the sha256 of exactly those bytes, read from this handle."""
    size = os.fstat(stream.fileno()).st_size
    return FileBody(stream, size, hashlib.file_digest(Bounded(stream, size), 'sha256').hexdigest())


class Uploader:
    """Uploads new and changed files under `prefix` as they appear (call `sync` periodically), then `seal`."""

    def __init__(self, store, prefix):
        self.store, self.prefix = store, prefix.rstrip('/') + '/'
        self.sent = {}

    def sync(self, directory):
        sent = 0
        for rel, (sha, size) in walk(directory).items():
            if self.sent.get(rel) != sha:
                # The body is sent from disk, never held whole (a 24 h soak's frame ledger is 1.7 GB). It is the file's
                # bytes as read through this handle, and the index records their digest.
                try:
                    stream = open(Path(directory) / rel, 'rb')
                except FileNotFoundError:
                    continue
                with stream:
                    body = file_body(stream)
                    self.store.put(self.prefix + FILES + rel, body)
                self.sent[rel] = body.sha256
                sent += 1
        return sent

    def seal(self, directory, status):
        """Final sync, then the seal object. The seal lists what was hashed locally, so a later local edit
        (or an upload that silently lost a file) shows up at verification. A file uploaded earlier that no longer
        exists locally (a writer's temporary file, renamed into place) is withdrawn from the store and named in the
        seal: otherwise it outlives collect and close refuses the non-empty bucket (kind rehearsal, 2026-11-26)."""
        self.sync(directory)
        files = walk(directory)
        withdrawn = sorted(set(self.sent) - set(files))
        for rel in withdrawn:
            self.store.delete(self.prefix + FILES + rel)
            del self.sent[rel]
        doc = {'version': 1, 'sealedAt': time.time(), 'status': status, 'withdrawn': withdrawn,
               'files': {rel: {'sha256': sha, 'bytes': size} for rel, (sha, size) in files.items()}}
        self.store.put(self.prefix + SEAL, json.dumps(doc, sort_keys=True, indent=1).encode(), 'application/json')
        return doc


def verify(directory, seal):
    """Raise SealError unless `directory` holds exactly the sealed files with their digests."""
    have = walk(directory)
    want = seal.get('files') or {}
    missing = [rel for rel in want if rel not in have]
    if missing:
        raise SealError('PACKET_FILE_MISSING', missing)
    altered = [rel for rel, row in want.items() if have[rel] != (row['sha256'], row['bytes'])]
    if altered:
        raise SealError('PACKET_FILE_ALTERED', altered)
    extra = [rel for rel in have if rel not in want]
    if extra:
        raise SealError('PACKET_FILE_UNSEALED', extra)
    return {'verified': True, 'files': len(want), 'bytes': sum(r['bytes'] for r in want.values())}
