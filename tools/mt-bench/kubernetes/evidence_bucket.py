"""Where a run's evidence goes: the in-cluster store (the default) or a per-campaign external bucket (opt-in).

Default: the runner creates a store namespace with one S3 pod, the controller writes to it at its Service address and
the workstation reaches it through a kubectl port-forward. Its bucket is named after the campaign and is created by
`apply` and deleted by `close`.

External (case file `store.external`; maintainer ruling 2026-12-04, execution log "Ruling, evidence bucket key in the
cluster with per-campaign buckets"): the controller writes straight to an S3 endpoint outside the cluster (DigitalOcean
Spaces; on kind, a MinIO container outside the cluster) into a bucket that belongs to its campaign alone, with a key
limited to that bucket. The workstation, which keeps the account credentials:
  1. at `campaign.py apply`: refuses a bucket or key that already exists, creates the bucket `<bucketPrefix>-<campaign>`
     and a key scoped to it, and writes the key only into the controller's Secret (campaign-store-<campaign>,
     bench-control) - never into a file, the manifest or OUT;
  2. polls and collects with its own account-level S3 key;
  3. at `campaign.py close` (after collection is verified, which close checks as an empty bucket): revokes the key and
     deletes the bucket; census and the runners' absence report a bucket or key that still exists.
If collection has not finished when the run must end (the paid launcher's hard stop, a prepaid run's deadline or stop;
maintainer decision 2026-12-04, Amendment 2), `retain` revokes the key and keeps the bucket with all its evidence: no
evidence is deleted. The bucket is reported as `retainedForCollection` (like a fixture retained for rerun: outside
`remaining`, listed by the close) and a later `campaign.py collect` + `close` with the workstation's account key
retires it. No key outlives the run.
The runner creates no store namespace, no store pod and no port-forward.

    "store": {"external": {"provider": "spaces", "endpoint": "https://sfo3.digitaloceanspaces.com",
                           "region": "sfo3", "addressing": "virtual", "bucketPrefix": "ns-evidence"}}

Workstation environment (never in Git, a case file or OUT):
  NS_EVIDENCE_ADMIN_ACCESS_KEY / NS_EVIDENCE_ADMIN_SECRET_KEY   account-level S3 key: create, read, empty, delete buckets
                                                               (Spaces: a full-access Spaces key; MinIO: the root user)
  spaces: doctl's own authentication (`doctl spaces keys create/list/delete`; NS_EVIDENCE_DOCTL overrides the binary)
  minio:  NS_EVIDENCE_MC (the `mc` command as words, e.g. a `docker run ... minio-client --config-dir ...`) and
          NS_EVIDENCE_MC_ALIAS (its admin alias). MinIO is the kind stand-in only.
A plain-http endpoint is accepted only on a kind target, to a private or loopback address.
"""
import ipaddress
import json
import os
import re
import secrets
import shlex
import subprocess
import urllib.parse

FIELDS = frozenset({'provider', 'endpoint', 'region', 'addressing', 'bucketPrefix'})
PROVIDERS = ('spaces', 'minio')
BUCKET = re.compile(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]')
PREFIX = re.compile(r'[a-z0-9][a-z0-9-]{0,30}[a-z0-9]')
REGION = re.compile(r'[a-z0-9-]{1,32}')
KEY_ENV = ('NS_EVIDENCE_ACCESS_KEY', 'NS_EVIDENCE_SECRET_KEY')
ADMIN_ENV = ('NS_EVIDENCE_ADMIN_ACCESS_KEY', 'NS_EVIDENCE_ADMIN_SECRET_KEY')
PASS_ENV = ADMIN_ENV + ('NS_EVIDENCE_DOCTL', 'NS_EVIDENCE_MC', 'NS_EVIDENCE_MC_ALIAS')


class Refused(ValueError):
    pass


def _need(ok, code):
    if not ok:
        raise Refused(code)


def validate(spec, target_kind):
    """Refuse an external-store spec that is malformed, carries a credential, sends a key over plain http to anything
    but a kind target, or uses the MinIO stand-in outside kind."""
    _need(isinstance(spec, dict) and set(spec) == FIELDS, 'EXTERNAL_STORE_FIELDS')
    _need(spec['provider'] in PROVIDERS, 'EXTERNAL_STORE_PROVIDER')
    _need(spec['provider'] == 'spaces' or target_kind == 'kind', 'EXTERNAL_STORE_MINIO_ONLY_ON_KIND')
    parsed = urllib.parse.urlsplit(spec['endpoint']) if isinstance(spec['endpoint'], str) else None
    _need(parsed and parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username
          and parsed.path in ('', '/') and not parsed.query, 'EXTERNAL_STORE_ENDPOINT')
    _need(parsed.scheme == 'https' or target_kind == 'kind', 'EXTERNAL_STORE_NEEDS_HTTPS')
    _need(isinstance(spec['bucketPrefix'], str) and PREFIX.fullmatch(spec['bucketPrefix']), 'EXTERNAL_STORE_BUCKET_PREFIX')
    _need(isinstance(spec['region'], str) and REGION.fullmatch(spec['region']), 'EXTERNAL_STORE_REGION')
    _need(spec['addressing'] in ('path', 'virtual'), 'EXTERNAL_STORE_ADDRESSING')
    if parsed.scheme == 'http':
        try:
            address = ipaddress.ip_address(parsed.hostname)
        except ValueError:
            address = None
        _need(address is not None and (address.is_private or address.is_loopback), 'EXTERNAL_STORE_HTTP_NOT_LOCAL')
    return spec


def of_case(case):
    """The case's external-store spec, or None for the in-cluster store."""
    return (case.get('store') or {}).get('external')


def bucket_name(spec, campaign):
    name = '%s-%s' % (spec['bucketPrefix'], campaign)
    _need(BUCKET.fullmatch(name), 'EXTERNAL_STORE_BUCKET_NAME')
    return name


def manifest_store(spec, campaign):
    """The manifest's `store` block: the campaign's own bucket. `external: true` selects the mode everywhere."""
    return {'endpoint': spec['endpoint'].rstrip('/'), 'bucket': bucket_name(spec, campaign), 'region': spec['region'],
            'addressing': spec['addressing'], 'provider': spec['provider'], 'external': True}


def is_external(m):
    """True when a manifest (or an admission's store block) names an external bucket."""
    return bool((m.get('store') or {}).get('external'))


def workstation_env(store, environ=None):
    """NS_EVIDENCE_* for the workstation's campaign.py calls: endpoint, bucket, region and addressing from the manifest;
    the workstation's own account-level S3 key as the store key (status, collect, close); the provisioner's settings
    passed through so `apply` and `close` can create and remove the campaign's bucket and key."""
    environ = os.environ if environ is None else environ
    missing = [k for k in ADMIN_ENV if not environ.get(k)]
    _need(not missing, 'EXTERNAL_STORE_ADMIN_KEY_ABSENT:' + ','.join(missing))
    if store['provider'] == 'minio':
        _need(environ.get('NS_EVIDENCE_MC') and environ.get('NS_EVIDENCE_MC_ALIAS'), 'EXTERNAL_STORE_MINIO_ADMIN_ABSENT')
    return {'NS_EVIDENCE_ENDPOINT': store['endpoint'], 'NS_EVIDENCE_BUCKET': store['bucket'],
            'NS_EVIDENCE_REGION': store['region'], 'NS_EVIDENCE_ADDRESSING': store['addressing'],
            'NS_EVIDENCE_ACCESS_KEY': environ['NS_EVIDENCE_ADMIN_ACCESS_KEY'],
            'NS_EVIDENCE_SECRET_KEY': environ['NS_EVIDENCE_ADMIN_SECRET_KEY'],
            **{k: environ[k] for k in PASS_ENV if environ.get(k)}}


def admin_store(store, environ, opener=None):
    import evidence_store
    return evidence_store.Store(store['endpoint'], store['bucket'], environ['NS_EVIDENCE_ADMIN_ACCESS_KEY'],
                                environ['NS_EVIDENCE_ADMIN_SECRET_KEY'], store['region'], store['addressing'],
                                timeout=30, opener=opener)


def policy(bucket):
    """The one-bucket policy (MinIO): list and locate the bucket, get/put/delete its objects. Nothing else."""
    return {'Version': '2012-10-17', 'Statement': [
        {'Effect': 'Allow', 'Action': ['s3:GetBucketLocation', 's3:ListBucket'], 'Resource': ['arn:aws:s3:::' + bucket]},
        {'Effect': 'Allow', 'Action': ['s3:GetObject', 's3:PutObject', 's3:DeleteObject'],
         'Resource': ['arn:aws:s3:::%s/*' % bucket]}]}


def _run(argv, data=None):
    done = subprocess.run(argv, input=data, capture_output=True, text=True, timeout=120)
    return done.returncode, done.stdout, done.stderr


class SpacesKeys:
    """DigitalOcean Spaces limited access keys through doctl (API v2 /v2/spaces/keys; `--grants
    'bucket=B;permission=readwrite'`), named after the bucket so revocation and absence need no stored key id. Read from
    doctl 2.13 help and DigitalOcean's docs; not exercised live."""

    def __init__(self, environ, run=_run):
        self.doctl = shlex.split(environ.get('NS_EVIDENCE_DOCTL') or '/snap/bin/doctl')
        self.run = run

    def _listed(self, bucket):
        code, out, err = self.run(self.doctl + ['spaces', 'keys', 'list', '-o', 'json'])
        _need(code == 0, 'EXTERNAL_KEY_LIST_FAILED')
        return [k for k in json.loads(out or '[]') if k.get('name') == bucket]

    def create(self, bucket):
        code, out, err = self.run(self.doctl + ['spaces', 'keys', 'create', bucket, '--grants',
                                                'bucket=%s;permission=readwrite' % bucket, '-o', 'json'])
        _need(code == 0, 'EXTERNAL_KEY_CREATE_FAILED')
        row = json.loads(out)
        row = row[0] if isinstance(row, list) else row
        _need(row.get('grants') == [{'bucket': bucket, 'permission': 'readwrite'}], 'EXTERNAL_KEY_NOT_ONE_BUCKET')
        return {'NS_EVIDENCE_ACCESS_KEY': row['access_key'], 'NS_EVIDENCE_SECRET_KEY': row['secret_key']}

    def exists(self, bucket):
        return bool(self._listed(bucket))

    def revoke(self, bucket):
        for row in self._listed(bucket):
            code, out, err = self.run(self.doctl + ['spaces', 'keys', 'delete', row['access_key'], '--force'])
            _need(code == 0, 'EXTERNAL_KEY_REVOKE_FAILED')


class MinioKeys:
    """The kind stand-in: a MinIO user and policy, both named after the bucket, through `mc admin`."""

    def __init__(self, environ, run=_run):
        self.mc, self.alias, self.run = shlex.split(environ['NS_EVIDENCE_MC']), environ['NS_EVIDENCE_MC_ALIAS'], run

    def create(self, bucket):
        secret = secrets.token_hex(24)
        for argv, data in ((['admin', 'policy', 'create', self.alias, bucket, '/dev/stdin'], json.dumps(policy(bucket))),
                           (['admin', 'user', 'add', self.alias, bucket, secret], None),
                           (['admin', 'policy', 'attach', self.alias, bucket, '--user', bucket], None)):
            code, out, err = self.run(self.mc + argv, data)
            _need(code == 0, 'EXTERNAL_KEY_CREATE_FAILED:' + argv[1] + ' ' + argv[2])
        return {'NS_EVIDENCE_ACCESS_KEY': bucket, 'NS_EVIDENCE_SECRET_KEY': secret}

    def exists(self, bucket):
        user = self.run(self.mc + ['admin', 'user', 'info', self.alias, bucket])[0] == 0
        rule = self.run(self.mc + ['admin', 'policy', 'info', self.alias, bucket])[0] == 0
        return user or rule

    def revoke(self, bucket):
        self.run(self.mc + ['admin', 'user', 'remove', self.alias, bucket])
        self.run(self.mc + ['admin', 'policy', 'remove', self.alias, bucket])
        _need(not self.exists(bucket), 'EXTERNAL_KEY_REVOKE_FAILED')


def keys_for(store, environ, run=_run):
    return SpacesKeys(environ, run) if store.get('provider') == 'spaces' else MinioKeys(environ, run)


def provision(store, environ, keys=None, s3=None):
    """Before apply: the campaign's bucket and key must not exist (an existing or shared bucket is refused); create the
    bucket, then the key scoped to it. Returns the key, for the controller's Secret only."""
    keys = keys or keys_for(store, environ)
    s3 = s3 or admin_store(store, environ)
    _need(not s3.bucket_exists(), 'EXTERNAL_BUCKET_EXISTS')
    _need(not keys.exists(store['bucket']), 'EXTERNAL_KEY_EXISTS')
    s3.create_bucket()
    return keys.create(store['bucket'])


def remove(store, environ, keys=None, s3=None):
    """Revoke the key and delete the bucket, which must be empty (collection verified). Never deletes an object: raises
    EXTERNAL_BUCKET_NOT_EMPTY, after revoking the key, when the bucket still holds evidence."""
    keys = keys or keys_for(store, environ)
    s3 = s3 or admin_store(store, environ)
    done = {'keyRevoked': False, 'bucketDeleted': False}
    if keys.exists(store['bucket']):
        keys.revoke(store['bucket'])
        done['keyRevoked'] = True
    if s3.bucket_exists():
        left = s3.list('')
        _need(not left, 'EXTERNAL_BUCKET_NOT_EMPTY:%d' % len(left))
        s3.delete_bucket()
        done['bucketDeleted'] = True
    return done


def retain(store, environ, keys=None, s3=None):
    """The run ends before its evidence is collected: revoke the key, keep the bucket and every object in it. An empty
    bucket has nothing to keep and is deleted. Returns what was done and, when a bucket is kept, `retainedForCollection`."""
    keys = keys or keys_for(store, environ)
    s3 = s3 or admin_store(store, environ)
    done = {'keyRevoked': False, 'bucketDeleted': False}
    if keys.exists(store['bucket']):
        keys.revoke(store['bucket'])
        done['keyRevoked'] = True
    _need(not keys.exists(store['bucket']), 'EXTERNAL_KEY_REVOKE_FAILED')
    if s3.bucket_exists():
        left = s3.list('')
        if left:
            done['retainedForCollection'] = retained_record(store, left)
        else:
            s3.delete_bucket()
            done['bucketDeleted'] = True
    return done


def retained_record(store, objects):
    return {'bucket': store['bucket'], 'endpoint': store['endpoint'], 'objects': len(objects),
            'bytes': sum(o['bytes'] for o in objects),
            'retire': 'campaign.py collect, then campaign.py close, with the workstation account key'}


def remaining(store, environ, keys=None, s3=None):
    """['bucket/<b>', 'key/<b>'] for whichever of the campaign's bucket and key still exists."""
    keys = keys or keys_for(store, environ)
    s3 = s3 or admin_store(store, environ)
    return (['bucket/' + store['bucket']] if s3.bucket_exists() else []) + (
        ['key/' + store['bucket']] if keys.exists(store['bucket']) else [])


def accounted(store, environ, keys=None, s3=None):
    """For a close after the run has ended: (remaining, retainedForCollection). A key that still exists, or an empty
    bucket, is remaining; a bucket that still holds evidence, with its key gone, is retained for collection."""
    keys = keys or keys_for(store, environ)
    s3 = s3 or admin_store(store, environ)
    left, kept = [], None
    key = keys.exists(store['bucket'])
    if key:
        left.append('key/' + store['bucket'])
    if s3.bucket_exists():
        objects = s3.list('')
        if objects and not key:
            kept = retained_record(store, objects)
        else:
            left.insert(0, 'bucket/' + store['bucket'])
    return left, kept


class Direct:
    """The store "tunnel" of an external bucket: there is none. Same calls as rehearse.Forward, all no-ops, so the
    paid launcher's attend/collect/rescue path needs no second branch."""
    process = None

    def launch(self, reason='initial'):
        return self

    def start(self, reason='initial'):
        return self

    def keep(self):
        return self

    def ensure(self):
        return self

    def hold(self, give_up=None):
        return self

    def alive(self):
        return True

    def stop(self):
        return None
