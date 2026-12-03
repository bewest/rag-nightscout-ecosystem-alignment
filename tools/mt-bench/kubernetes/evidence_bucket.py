"""Where a run's evidence goes: the in-cluster store (the default) or an external bucket (opt-in).

Default: the runner creates a store namespace with one S3 pod, the controller writes to it at its Service address and
the workstation reaches it through a kubectl port-forward. Its bucket is named after the campaign and is created by
`apply` and deleted by `close`.

External (case file `store.external`): the controller writes straight to an S3 endpoint outside the cluster (a
managed bucket; on kind, a MinIO container outside the cluster) with a key limited to that one bucket. The runner
creates no store namespace, no store pod and no port-forward; the workstation polls and collects from the same
endpoint. The bucket is shared by campaigns and owned by the operator: a campaign never creates or deletes it and
touches only its own prefix `<campaign>/`.

    "store": {"external": {"endpoint": "https://sfo3.digitaloceanspaces.com", "bucket": "ns-evidence",
                           "region": "sfo3", "addressing": "virtual"}}

The key is never in a case file, a manifest or an output directory. The workstation reads it from its environment
(NS_EVIDENCE_ACCESS_KEY, NS_EVIDENCE_SECRET_KEY); `campaign.py apply` puts it in the controller's Secret
(campaign-store-<campaign>, bench-control), which only the controller Job mounts. A plain-http endpoint is accepted only
on a kind target (the local stand-in).
"""
import ipaddress
import os
import re
import urllib.parse

FIELDS = frozenset({'endpoint', 'bucket', 'region', 'addressing'})
# S3 bucket names (lower case, digits, dots and hyphens, 3-63) without dots, so virtual addressing keeps a valid host.
BUCKET = re.compile(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]')
REGION = re.compile(r'[a-z0-9-]{1,32}')
KEY_ENV = ('NS_EVIDENCE_ACCESS_KEY', 'NS_EVIDENCE_SECRET_KEY')


class Refused(ValueError):
    pass


def _need(ok, code):
    if not ok:
        raise Refused(code)


def validate(spec, target_kind):
    """Refuse an external-store spec that is malformed, carries a credential, or sends a key over plain http to
    anything but a kind target."""
    _need(isinstance(spec, dict) and set(spec) == FIELDS, 'EXTERNAL_STORE_FIELDS')
    parsed = urllib.parse.urlsplit(spec['endpoint']) if isinstance(spec['endpoint'], str) else None
    _need(parsed and parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username
          and parsed.path in ('', '/') and not parsed.query, 'EXTERNAL_STORE_ENDPOINT')
    _need(parsed.scheme == 'https' or target_kind == 'kind', 'EXTERNAL_STORE_NEEDS_HTTPS')
    _need(isinstance(spec['bucket'], str) and BUCKET.fullmatch(spec['bucket']), 'EXTERNAL_STORE_BUCKET')
    _need(isinstance(spec['region'], str) and REGION.fullmatch(spec['region']), 'EXTERNAL_STORE_REGION')
    _need(spec['addressing'] in ('path', 'virtual'), 'EXTERNAL_STORE_ADDRESSING')
    if parsed.scheme == 'http':
        # kind only: a loopback, private or link-local address (the stand-in beside the workstation), never a public host.
        try:
            address = ipaddress.ip_address(parsed.hostname)
        except ValueError:
            address = None
        _need(address is not None and (address.is_private or address.is_loopback), 'EXTERNAL_STORE_HTTP_NOT_LOCAL')
    return spec


def of_case(case):
    """The case's external-store spec, or None for the in-cluster store."""
    return (case.get('store') or {}).get('external')


def manifest_store(spec):
    """The manifest's `store` block for an external bucket. `external: true` is what campaign.py, the prepaid runner and
    the paid launcher read to select the mode."""
    return {'endpoint': spec['endpoint'].rstrip('/'), 'bucket': spec['bucket'], 'region': spec['region'],
            'addressing': spec['addressing'], 'external': True}


def is_external(m):
    """True when a manifest (or an admission's store block) names an external bucket."""
    return bool((m.get('store') or {}).get('external'))


def workstation_env(store, environ=None):
    """NS_EVIDENCE_* for the workstation's campaign.py calls against an external bucket: endpoint, bucket, region and
    addressing from the manifest's store block; the bucket-scoped key from the workstation's own environment."""
    environ = os.environ if environ is None else environ
    missing = [k for k in KEY_ENV if not environ.get(k)]
    _need(not missing, 'EXTERNAL_STORE_KEY_ABSENT:' + ','.join(missing))
    return {'NS_EVIDENCE_ENDPOINT': store['endpoint'], 'NS_EVIDENCE_BUCKET': store['bucket'],
            'NS_EVIDENCE_REGION': store['region'], 'NS_EVIDENCE_ADDRESSING': store['addressing'],
            **{k: environ[k] for k in KEY_ENV}}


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
