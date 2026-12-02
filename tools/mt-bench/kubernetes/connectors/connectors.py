"""vcpool connector workload: which tenants get a connector, and the objects that serve and score it.

A profile selects `population.connectorShare` (0..1). round(share x provisionedTenants) tenants,
taken from the END of the primer roster, get a tenant-side Nightscout connector that pulls from the
in-cluster synthetic upstream (upstream.cjs). They must lie outside the ordinary roster: the
nightscout-connect output reads its gap as the tenant's newest stored row
(nightscout-connect lib/outputs/nightscout.js gap_for), so an uploader writing the same collections
into a connector tenant moves the gap past upstream rows and they are never copied.

Objects (all in the run namespace, synthetic data only):
  Secret ns-upstream-sites      {"<site>": "<token>"}: the upstream's per-site source tokens
  Deployment/Service nightscout-upstream (port 1337) and a NetworkPolicy admitting vcpool (and operator)
  Secret ns-connector-entry     input.json for the binding's connector-entry Job (deploy vcpool.libsonnet)
  Secret ns-connector-score + Deployment connector-score  the in-cluster poller (score.cjs poll)
The scripts ride a ConfigMap built from this directory; the app image provides node.
"""
import hashlib
import json
import math
import secrets as token_source
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tenant_sets  # noqa: E402
SCRIPTS = ('upstream.cjs', 'score.cjs')
SOURCE_ID = 'nightscout'
COLLECTIONS = ['entries', 'treatments', 'devicestatus']
UPSTREAM = 'nightscout-upstream'
PORT = 1337
LABEL = 'app.kubernetes.io/component'
SITE = __import__('re').compile('[a-z]([a-z0-9-]{0,30}[a-z0-9])?')   # a site name that is also a Service name (upstream.cjs: 1-32)


def need(value, code):
    if not value:
        raise ValueError('K8S_CONNECTORS_' + code)


def count(provisioned, share):
    need(isinstance(share, (int, float)) and not isinstance(share, bool) and 0 <= share <= 1, 'CONNECTOR_SHARE')
    return int(math.floor(share * provisioned + 0.5))


def follower_ranges(population):
    """The follower ranges of `population.sets` (tenant_sets.py), or None when the profile has no sets."""
    if 'sets' not in population:
        return None
    return tenant_sets.validate(population['sets'], population['provisionedTenants'])['follower']


def validate(population):
    """Profile check: the connector tenants are outside the ordinary (uploader) roster. With `population.sets` the
    follower group is exactly that set (disjoint from served, checked here); without it, the roster tail."""
    share = population.get('connectorShare', 0)
    n, ordinary = population['provisionedTenants'], population['ordinaryRosterTenants']
    sets = None
    try:
        sets = tenant_sets.validate(population['sets'], n) if 'sets' in population else None
    except ValueError as error:
        raise ValueError('K8S_CONNECTORS_' + str(error)[len('K8S_'):]) from error
    k = count(n, share)
    if sets is not None:
        need(ordinary <= tenant_sets.size(sets['served']), 'SETS_SERVED_ORDINARY')   # a point may serve a prefix of the served set
        need(tenant_sets.size(sets['follower']) == k, 'SETS_FOLLOWER_SHARE')
    need(n - ordinary >= k, 'CONNECTOR_TENANTS_RECEIVE_ORDINARY_WRITES')
    need(population.get('connectorTiming', 'aid-v1') in TIMINGS, 'CONNECTOR_TIMING')
    return k


def select(roster, population, order=None):
    """The connector tenants: the last k roster rows, each with its site name. With order 'host' the roster
    is taken in host order first, as the looping driver's ordinary prefix is (workload_runtime.ordinary_roster),
    so the group stays outside that prefix."""
    k = validate(population)
    need(len(roster) == population['provisionedTenants'], 'ROSTER')
    need(order in (None, 'roster', 'host'), 'CONNECTOR_ORDER')
    follower = follower_ranges(population)
    if follower is not None:
        # sets.follower: ordinals over the roster in host order, never the roster tail.
        by_host = sorted(roster, key=lambda row: row['host'])
        return [dict(by_host[i], site='s%d' % n) for n, i in enumerate(tenant_sets.ordinals(follower))] if k else []
    rows = sorted(roster, key=lambda row: row['host']) if order == 'host' else list(roster)
    return [dict(row, site='s%d' % i) for i, row in enumerate(rows[len(rows) - k:])] if k else []


def sites(selected, token=lambda: token_source.token_hex(16)):
    return {row['site']: token() for row in selected}


def entry_input(selected, site_tokens, upstream=UPSTREAM):
    return {'version': 1, 'sourceId': SOURCE_ID, 'collections': COLLECTIONS,
            'tenants': [{'id': r['id'], 'endpoint': 'http://%s:%d/s/%s' % (upstream, PORT, r['site']),
                         'sourceCredential': site_tokens[r['site']]} for r in selected]}


def score_input(selected, history_start_ms, api_origin='http://api:1337'):
    return {'apiOrigin': api_origin, 'historyStartMs': history_start_ms,
            'tenants': [{'site': r['site'], 'id': r['id'], 'host': r['host'], 'token': r['dataToken']} for r in selected]}


def scripts_digest():
    h = hashlib.sha256()
    for name in SCRIPTS:
        h.update(name.encode() + b'\0' + (HERE / name).read_bytes())
    return h.hexdigest()


TIMINGS = ('aid-v1', 'stress-20-40')  # upstream.cjs TIMINGS; aid-v1 is the default


def timing_of(c):
    value = (c.get('connectors') or {}).get('timing', 'aid-v1')
    need(value in TIMINGS, 'CONNECTOR_TIMING')
    return value


def manifests(namespace, image, history_start_ms, run_labels=None, timing='aid-v1', cohort_sites=()):
    """Upstream, its policy and the scorer. Secrets are created separately (kubectl create secret).

    `cohort_sites` (cohort_move.py): migrating sites the legacy move enrolls by origin. Each gets a Service of its own name
    on the upstream Pod (upstream.cjs resolves a root-path request by its Host header), and the policy admits admin, whose
    loader and enroll read them (core lib/legacy-move, the loader runs as admin's child)."""
    need(all(isinstance(n, str) and SITE.fullmatch(n) and n not in (UPSTREAM, 'connector-score') for n in cohort_sites)
         and len(set(cohort_sites)) == len(cohort_sites), 'CONNECTOR_COHORT_SITES')
    labels = dict(run_labels or {})
    meta = lambda name, component: {'name': name, 'namespace': namespace, 'labels': dict(labels, **{LABEL: component})}
    hardened = {'runAsUser': 1000, 'runAsGroup': 1000, 'runAsNonRoot': True, 'readOnlyRootFilesystem': True,
                'allowPrivilegeEscalation': False, 'capabilities': {'drop': ['ALL']}}
    scripts = {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': meta('connector-scripts', 'upstream'),
               'data': {name: (HERE / name).read_text() for name in SCRIPTS}}

    def pod(component, args, env, secret, mount):
        return {'metadata': {'labels': dict(labels, **{LABEL: component})}, 'spec': {
            'automountServiceAccountToken': False, 'enableServiceLinks': False,
            # fsGroup: the mounted Secret (0440, root-owned files) is readable by the non-root user.
            'securityContext': {'fsGroup': 1000, 'fsGroupChangePolicy': 'OnRootMismatch', 'seccompProfile': {'type': 'RuntimeDefault'}},
            'containers': [{'name': component, 'image': image, 'imagePullPolicy': 'IfNotPresent', 'command': ['node', *args],
                            'env': env, 'securityContext': hardened,
                            'resources': {'requests': {'cpu': '20m', 'memory': '64Mi'}},
                            'volumeMounts': [{'name': 'scripts', 'mountPath': '/opt/connectors', 'readOnly': True},
                                             {'name': 'input', 'mountPath': mount, 'readOnly': True}]}],
            'volumes': [{'name': 'scripts', 'configMap': {'name': 'connector-scripts'}},
                        {'name': 'input', 'secret': {'secretName': secret, 'defaultMode': 0o440}}]}}

    up_pod = pod('upstream', ['/opt/connectors/upstream.cjs', 'serve'],
                 [{'name': 'UPSTREAM_SITES_FILE', 'value': '/run/upstream/sites.json'},
                  {'name': 'UPSTREAM_HISTORY_START_MS', 'value': str(history_start_ms)}, {'name': 'PORT', 'value': str(PORT)},
                  {'name': 'UPSTREAM_TIMING', 'value': timing}],
                 'ns-upstream-sites', '/run/upstream')
    up_pod['spec']['containers'][0]['ports'] = [{'name': 'http', 'containerPort': PORT}]
    up_pod['spec']['containers'][0]['readinessProbe'] = {'httpGet': {'path': '/healthz', 'port': 'http'}, 'periodSeconds': 2}
    score_pod = pod('operator', ['/opt/connectors/score.cjs', 'poll'], [{'name': 'SCORE_INPUT_FILE', 'value': '/run/score/input.json'}],
                    'ns-connector-score', '/run/score')
    # The scorer reads tenants through the api's public port, which admits operator Pods.
    score_pod['metadata']['labels']['nightscout.org/operator-task'] = 'connector-score'
    # The namespace census admits these two Deployments as lab actors by this label and their names
    # (adapter.py LAB_ACTORS); any other unrendered controller is refused.
    actor = lambda m: dict(m, labels=dict(m['labels'], **{'nightscout.org/lab-actor': 'vcpool-connector'}))
    deployment = lambda name, component, template: {
        'apiVersion': 'apps/v1', 'kind': 'Deployment', 'metadata': actor(meta(name, component)),
        'spec': {'replicas': 1, 'strategy': {'type': 'Recreate'},
                 'selector': {'matchLabels': {LABEL: component, **({'nightscout.org/operator-task': 'connector-score'} if name == 'connector-score' else {})}},
                 'template': template}}
    return [scripts,
            deployment(UPSTREAM, 'upstream', up_pod),
            {'apiVersion': 'v1', 'kind': 'Service', 'metadata': meta(UPSTREAM, 'upstream'),
             'spec': {'selector': {LABEL: 'upstream'}, 'ports': [{'name': 'http', 'port': PORT, 'targetPort': 'http'}]}},
            {'apiVersion': 'networking.k8s.io/v1', 'kind': 'NetworkPolicy', 'metadata': meta('upstream-from-vcpool', 'network'),
             'spec': {'podSelector': {'matchLabels': {LABEL: 'upstream'}}, 'policyTypes': ['Ingress'],
                      'ingress': [{'from': [{'podSelector': {'matchLabels': {LABEL: c}}}
                                            for c in ('vcpool', 'operator', *(('admin',) if cohort_sites else ()))],
                                   'ports': [{'protocol': 'TCP', 'port': PORT}]}]}},
            deployment('connector-score', 'operator', score_pod),
            *[{'apiVersion': 'v1', 'kind': 'Service', 'metadata': meta(name, 'upstream'),
               'spec': {'selector': {LABEL: 'upstream'}, 'ports': [{'name': 'http', 'port': PORT, 'targetPort': 'http'}]}}
              for name in cohort_sites]]


if __name__ == '__main__':
    import sys
    print(json.dumps({'scriptsSha256': scripts_digest(), 'count': count(int(sys.argv[1]), float(sys.argv[2]))} if len(sys.argv) == 3
                     else {'scriptsSha256': scripts_digest()}))
