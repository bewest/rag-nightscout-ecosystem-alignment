"""A migrating cohort loading history inside the nominal window (C5(4); ruled 2026-12-01, execution log "Correction and
ruling, cohort load path": M1 option (a) and M2).

The cohort is new tenant ids with harness-generated synthetic roots (M2: the fixture and its import tail are unchanged).
Each tenant is a migrating site of the synthetic upstream (connectors/upstream.cjs, object form, `historyDays` of looping
history) behind a Service of its own name, so the legacy move can enroll its bare origin. The product path runs it:

  Secret ns-migration-cohort   <id>: the tenant's root secret, <id>.json: its legacy environment ({}). Admin mounts it
                               (optional) as NS_MIGRATION_CREDENTIALS_DIR and NS_MIGRATION_SETTINGS_DIR (deploy
                               nightscout.libsonnet); created at load start, beside the upstream's sites.
  ConfigMap/Job cohort-move    an operator Pod (app.kubernetes.io/component=operator, admitted by admin-from-operator) on
                               the app image, started `startAfterSeconds` after the load begins. It runs the image's own
                               /opt/app/deploy/multitenant/move.js: enroll every tenant (retried while admin's optional
                               Secret volume is still empty: enroll records nothing on a refusal), then one cohort load
                               (never retried: the source moves with time), then GET /v1/migration/status?cohort=. The
                               loader is admin's child and writes as the migration login (deploy load-as-migration.js);
                               this Pod holds no database credential.

Evidence (load directory): cohort-plan.json (ids, hosts, sites; no secret), cohort-move.json (the Job's terminal state and
its one result line: enroll attempts, load start and end on the Pod's clock, the status rows). k_receipt importThroughput
reduces them. A Job that never reports is UNMEASURED there, never a pass. Synthetic data only.
"""
import hashlib
import json
import re
import secrets as token_source
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = 'cohort-move'
SECRET = 'ns-migration-cohort'
ACTOR = 'cohort-move'                  # adapter.py LAB_ACTORS class
LABEL = 'app.kubernetes.io/component'
ADMIN = 'http://admin:1342'
UPSTREAM_PORT = 1337                   # connectors.PORT
FIELDS = {'tenants', 'historyDays', 'startAfterSeconds', 'deadlineSeconds', 'sourceShape'}
# Deep history (BRIEF-DEEP-COHORT 2026-12-03): migrated sites carry up to 6 years (capacity question map row 11).
MAX_HISTORY_DAYS = 2200
# The upstream's record shape for the cohort's sites (connectors/upstream.cjs SHAPES): upstream-v1 is the connector lab's
# looping generator; lcoh-v1 is L-COH's Loop-shaped legacy source (entries 300 s, devicestatus 230 s with 72 predicted
# values, treatments 580 s; about 813 records a day).
SHAPES = ('upstream-v1', 'lcoh-v1')
DEFAULT_DEADLINE = 1800
ENROLL_ATTEMPTS, ENROLL_PAUSE_MS = 12, 30000
RUNNER = 'cohort-runner.cjs'


def need(ok, code):
    if not ok:
        raise ValueError('K8S_COHORT_' + code)


def validate(spec, load_seconds=None):
    """The case field `cohortMove`: {tenants 1-50, historyDays 1-2200 (one depth for every site, or a list with one depth
    per site), startAfterSeconds >= 0 inside the load, deadlineSeconds (default 1800), sourceShape (default upstream-v1)}."""
    need(isinstance(spec, dict) and {'tenants', 'historyDays', 'startAfterSeconds'} <= set(spec) <= FIELDS
         and all(type(spec[k]) is int for k in spec if k not in ('historyDays', 'sourceShape')), 'FIELDS')
    depths = spec['historyDays'] if isinstance(spec['historyDays'], list) else [spec['historyDays']]
    need(all(type(d) is int for d in depths) and spec.get('sourceShape', SHAPES[0]) in SHAPES, 'FIELDS')
    need(1 <= spec['tenants'] <= 50 and all(1 <= d <= MAX_HISTORY_DAYS for d in depths) and spec['startAfterSeconds'] >= 0, 'RANGE')
    need(not isinstance(spec['historyDays'], list) or len(depths) == spec['tenants'], 'DEPTHS')
    need(60 <= spec.get('deadlineSeconds', DEFAULT_DEADLINE) <= 14400, 'DEADLINE')
    if load_seconds is not None:
        need(spec['startAfterSeconds'] < load_seconds, 'START_OUTSIDE_THE_LOAD')
    return dict(spec, deadlineSeconds=spec.get('deadlineSeconds', DEFAULT_DEADLINE))


def tenant_id(run_id, site):
    """A deterministic random-form UUID per run and site (core accepts any lower-case UUID)."""
    return str(uuid.UUID(bytes=hashlib.sha256(('cohort:' + run_id + ':' + site).encode()).digest()[:16], version=4))


def plan(run_id, spec, now_ms, token=lambda: token_source.token_hex(24)):
    """The cohort: public rows (tenant, hostname, site, origin) and, private, each site's root secret and history start."""
    spec = validate(spec)
    rows, roots = [], {}
    for i in range(spec['tenants']):
        site = 'cohort-%d' % i
        origin = 'http://%s:%d' % (site, UPSTREAM_PORT)
        row = {'tenant': tenant_id(run_id, site), 'site': site, 'hostname': site + '.test', 'legacyUpstream': origin, 'source': origin}
        depth = spec['historyDays'][i] if isinstance(spec['historyDays'], list) else spec['historyDays']
        row['historyDays'] = depth
        rows.append(row)
        roots[row['tenant']] = token()
    label = 'cohort-' + re.sub('[^A-Za-z0-9_.-]', '-', run_id)[:40]
    starts = {r['tenant']: now_ms - r['historyDays'] * 86400000 for r in rows}
    return {'cohort': label, 'tenants': rows, 'historyStartMs': min(starts.values()), 'historyStartMsBySite': starts, 'spec': spec,
            'roots': roots}


def public(p):
    """What may be written to the load directory: no root secret."""
    return {'version': 1, 'cohort': p['cohort'], 'historyStartMs': p['historyStartMs'], 'spec': p['spec'],
            'tenants': [dict(r, historyStartMs=p['historyStartMsBySite'][r['tenant']]) for r in p['tenants']]}


def move_plan(p):
    """move.js's cohort.json (deploy bindings/compose/multitenant/move.js): no secret."""
    return {'cohort': p['cohort'], 'tenants': [{k: r[k] for k in ('tenant', 'hostname', 'legacyUpstream', 'source')} for r in p['tenants']]}


def upstream_sites(p):
    """connectors/stage.py start(cohort_sites=): {site: {secret, historyStartMs[, shape]}} (object form: a migrating site)."""
    shape = p['spec'].get('sourceShape', SHAPES[0])
    return {r['site']: dict({'secret': p['roots'][r['tenant']], 'historyStartMs': p['historyStartMsBySite'][r['tenant']]},
                            **({'shape': shape} if shape != SHAPES[0] else {})) for r in p['tenants']}


def secret_manifest(p, namespace, labels):
    """Admin's cohort Secret: <id> the root secret, <id>.json the legacy environment (empty)."""
    data = {}
    for r in p['tenants']:
        data[r['tenant']] = p['roots'][r['tenant']]
        data[r['tenant'] + '.json'] = '{}'
    return {'apiVersion': 'v1', 'kind': 'Secret', 'type': 'Opaque', 'metadata': {'name': SECRET, 'namespace': namespace, 'labels': dict(labels)},
            'stringData': data}


def manifests(p, namespace, image, labels, placement=None):
    """The runner's ConfigMap and the operator Job (run-labelled, a lab actor)."""
    meta = lambda name: {'name': name, 'namespace': namespace, 'labels': dict(labels, **{LABEL: 'operator', 'nightscout.org/lab-actor': ACTOR})}
    hardened = {'runAsUser': 1000, 'runAsGroup': 1000, 'runAsNonRoot': True, 'readOnlyRootFilesystem': True,
                'allowPrivilegeEscalation': False, 'capabilities': {'drop': ['ALL']}}
    spec = {'automountServiceAccountToken': False, 'enableServiceLinks': False, 'restartPolicy': 'Never',
            'securityContext': {'seccompProfile': {'type': 'RuntimeDefault'}},
            'containers': [{'name': 'move', 'image': image, 'imagePullPolicy': 'IfNotPresent',
                            'command': ['node', '/opt/cohort/' + RUNNER],
                            'env': [{'name': 'NS_MOVE_ADMIN_URL', 'value': ADMIN}, {'name': 'COHORT_PLAN', 'value': '/opt/cohort/plan.json'},
                                    {'name': 'COHORT_ENROLL_ATTEMPTS', 'value': str(ENROLL_ATTEMPTS)},
                                    # The one cohort load request stays open for the whole load (move.js httpPost, 1 h default).
                                    {'name': 'COHORT_LOAD_TIMEOUT_MS', 'value': str(p['spec']['deadlineSeconds'] * 1000)},
                                    {'name': 'COHORT_ENROLL_PAUSE_MS', 'value': str(ENROLL_PAUSE_MS)}],
                            'securityContext': hardened, 'resources': {'requests': {'cpu': '20m', 'memory': '96Mi'}},
                            'volumeMounts': [{'name': 'cohort', 'mountPath': '/opt/cohort', 'readOnly': True}]}],
            'volumes': [{'name': 'cohort', 'configMap': {'name': NAME}}]}
    shared = {k: v for k, v in (placement or {}).items() if k in ('nodeSelector', 'affinity', 'tolerations', 'imagePullSecrets') and v}
    spec.update(json.loads(json.dumps(shared)))
    config = {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': meta(NAME),
              'data': {RUNNER: (HERE / RUNNER).read_text(), 'plan.json': json.dumps(move_plan(p))}}
    job = {'apiVersion': 'batch/v1', 'kind': 'Job', 'metadata': meta(NAME),
           'spec': {'backoffLimit': 0, 'activeDeadlineSeconds': p['spec']['deadlineSeconds'],
                    'template': {'metadata': {'labels': dict(labels, **{LABEL: 'operator', 'nightscout.org/lab-actor': ACTOR})}, 'spec': spec}}}
    return [config, job]


def result_line(logs):
    """The runner's one result line (the last stdout line that parses as {version: 1, ...}); None when absent."""
    for line in reversed((logs or '').splitlines()):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and value.get('version') == 1 and 'enrollAttempts' in value:
            return value
    return None


class Actor:
    """Starts the Job `startAfterSeconds` after `started` (the load's start, controller clock) on a daemon thread and
    collects it at drain. `call` is the connector stage's kubectl call (argv, data=None, read=True, timeout=None)."""

    def __init__(self, call, p, namespace, image, labels, out, placement=None, clock=time):
        self.call, self.p, self.namespace, self.image, self.labels = call, p, namespace, image, labels
        self.out, self.placement, self.clock = Path(out), placement, clock
        self.applied_at, self.error = None, None
        self._stop = threading.Event()
        self._thread = None

    def _run(self, started):
        delay = started + self.p['spec']['startAfterSeconds'] - self.clock.time()
        if delay > 0 and self._stop.wait(delay):
            return
        try:
            items = manifests(self.p, self.namespace, self.image, self.labels, self.placement)
            self.call(['apply', '-f', '-', '-o', 'name'], data=json.dumps({'apiVersion': 'v1', 'kind': 'List', 'items': items}).encode(), read=False)
            self.applied_at = self.clock.time()
        except Exception as error:   # retained, never a stop: importThroughput then reads UNMEASURED
            self.error = type(error).__name__

    def start(self, started):
        self._thread = threading.Thread(target=self._run, args=(started,), daemon=True, name='cohort-move')
        self._thread.start()
        return self

    def finish(self, until):
        """At drain: wait (bounded by `until`, controller clock) for the Job to end, then record it."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=60)
        record = {'version': 1, 'job': NAME, 'appliedAt': self.applied_at, 'startAfterSeconds': self.p['spec']['startAfterSeconds']}
        if self.applied_at is None:
            record.update(verdict='UNMEASURED', reason=self.error or 'not started before drain')
        else:
            state = None
            while True:
                try:
                    status = json.loads(self.call(['get', 'job', NAME, '-o', 'json']) or '{}').get('status', {})
                    state = 'succeeded' if status.get('succeeded') else 'failed' if status.get('failed') else None
                except Exception:
                    status = {}
                if state or self.clock.time() >= until:
                    break
                self.clock.sleep(10)
            record['jobState'] = state or 'running at drain end'
            record['jobStartTime'], record['jobCompletionTime'] = status.get('startTime'), status.get('completionTime')
            try:
                result = result_line(self.call(['logs', 'job/' + NAME, '--tail', '200']))
            except Exception:
                result = None
            if result is None:
                record.update(verdict='UNMEASURED', reason='no result line from the cohort Job')
            else:
                record.update(verdict='OBSERVED', result=result)
        (self.out / 'cohort-move.json').write_text(json.dumps(record, indent=1) + '\n')
        return record


def start(call, c, out, settings, image, placement, started, now_ms=None):
    """Load start: the cohort Secret for admin and the public plan. Returns (plan, upstream sites) for the connector stage."""
    p = plan(c['runId'], settings, now_ms if now_ms is not None else int(time.time() * 1000))
    labels = {c['ownerLabel']: c['runId']}
    call(['apply', '-f', '-', '-o', 'name'], data=json.dumps(secret_manifest(p, c['namespace'], labels)).encode(), read=False)
    (Path(out) / 'cohort-plan.json').write_text(json.dumps(public(p), indent=1) + '\n')
    return p, upstream_sites(p)


# importThroughput (k_receipt.py): the cohort's own figures and the served frame latency inside vs outside its load.
def percentile(values, q):
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, max(0, int(-(-q * len(values) // 1)) - 1))]


def throughput(load, window=None):
    """`load` is a load directory; `window` the steady window (k_receipt.steady_window, seconds). The receipt signal."""
    load = Path(load)
    try:
        record = json.loads((load / 'cohort-move.json').read_text())
    except (OSError, ValueError):
        return {'verdict': 'UNMEASURED', 'reason': 'no cohort-move.json'}
    result = record.get('result') or {}
    if record.get('verdict') != 'OBSERVED' or not isinstance(result.get('loadStartedAtMs'), int):
        return {'verdict': 'UNMEASURED', 'reason': record.get('reason') or 'the cohort load did not start', 'jobState': record.get('jobState')}
    start, end = result['loadStartedAtMs'], result.get('loadEndedAtMs')
    try:
        plan = json.loads((load / 'cohort-plan.json').read_text())
    except (OSError, ValueError):
        plan = {}
    days = {t.get('tenant'): t.get('historyDays') for t in plan.get('tenants') or [] if isinstance(t, dict)}
    rows = []
    for row in sorted(result.get('tenants') or [], key=lambda r: (r.get('loadAt') is None, r.get('loadAt') or 0)):
        rows.append(row)
    tenants, previous = [], start
    for row in rows:
        at = row.get('loadAt')
        tenants.append({'tenant': row.get('tenant'), 'ok': row.get('loadOk'),
                        # The cohort verb loads one tenant at a time (core controller.js cohort): a tenant's load step is the
                        # gap from the previous receipt (the first from the load request), loader and generation advance.
                        'loadSeconds': round((at - previous) / 1000, 3) if isinstance(at, int) else 'UNMEASURED',
                        'rows': row.get('rows') or 'UNMEASURED'})
        tenants[-1]['historyDays'] = days.get(row.get('tenant'), 'UNMEASURED')
        tenants[-1]['siteDaysPerSecond'] = _rate(tenants[-1]['historyDays'], tenants[-1]['loadSeconds'])
        if isinstance(at, int):
            previous = at
    figures = {'verdict': 'OBSERVED', 'source': 'cohort Job result: move.js enroll and cohort load, GET /v1/migration/status',
               'cohort': result.get('cohort'), 'tenants': tenants, 'loaded': sum(1 for t in tenants if t['ok'] is True),
               'enrollAttempts': result.get('enrollAttempts'), 'loadOk': (result.get('load') or {}).get('ok'),
               'cohortWallSeconds': round((end - result['startedAtMs']) / 1000, 3) if isinstance(end, int) and isinstance(result.get('startedAtMs'), int) else 'UNMEASURED',
               'loadSeconds': round((end - start) / 1000, 3) if isinstance(end, int) else 'UNMEASURED',
               'rowsPerDomain': _sum_rows(tenants), 'clock': 'the cohort Pod\'s clock (load interval) against the probe\'s (frames); NTP skew not corrected'}
    total = sum(t['historyDays'] for t in tenants if isinstance(t['historyDays'], int))
    figures['siteDays'] = total if total else 'UNMEASURED'
    figures['siteDaysPerSecond'] = _rate(figures['siteDays'], figures['loadSeconds'])
    figures['servedFrames'] = served_frames(load, start, end, window)
    figures['statusDuringLoad'] = status_during_load(result.get('statusPolls'))
    return figures


def _rate(days, seconds):
    """Site-days of history moved per second; a signal, never a gate."""
    if isinstance(days, int) and isinstance(seconds, (int, float)) and seconds > 0:
        return round(days / seconds, 4)
    return 'UNMEASURED'


def status_during_load(polls):
    """What an operator watching the move saw (cohort-runner.cjs statusPolls): reads answered while the load request was
    open, their answer time, and the loaded count rising. A reported signal, never a gate; no rows is UNMEASURED."""
    if not isinstance(polls, list) or not polls:
        return {'verdict': 'UNMEASURED', 'reason': 'no status reads during the load'}
    answered = [p for p in polls if isinstance(p, dict) and p.get('code') == 200 and isinstance(p.get('ms'), (int, float))]
    failed = {}
    for p in polls:
        if isinstance(p, dict) and p.get('code') != 200:
            failed[str(p.get('code'))] = failed.get(str(p.get('code')), 0) + 1
    ms = [p['ms'] for p in answered]
    loaded = [p.get('loaded') for p in answered if isinstance(p.get('loaded'), int)]
    return {'verdict': 'OBSERVED', 'reads': len(polls), 'answered': len(answered), 'failed': failed,
            'p50Ms': percentile(ms, .5), 'p95Ms': percentile(ms, .95), 'maxMs': max(ms) if ms else 'UNMEASURED',
            'loadedFirst': loaded[0] if loaded else 'UNMEASURED', 'loadedLast': loaded[-1] if loaded else 'UNMEASURED',
            'readsShowingRunning': sum(1 for p in answered if isinstance(p.get('running'), int) and p['running'] > 0)}


def _sum_rows(tenants):
    out = {}
    for t in tenants:
        if isinstance(t['rows'], dict):
            for domain, n in t['rows'].items():
                if isinstance(n, int):
                    out[domain] = out.get(domain, 0) + n
    return out or 'UNMEASURED'


def served_frames(load, start, end, window):
    """Socket latency of the probe's accepted marks (probe-latency-rows.jsonl) accepted inside the cohort's load interval vs
    outside it within the steady window."""
    path = Path(load) / 'probe-latency-rows.jsonl'
    if not path.is_file() or not isinstance(end, int):
        return {'verdict': 'UNMEASURED', 'reason': 'no probe-latency-rows.jsonl' if not path.is_file() else 'no load end'}
    lo, hi = (window['start'] * 1000, window['end'] * 1000) if window else (float('-inf'), float('inf'))
    inside, outside = [], []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        socket = row.get('sockets') or {}
        at = row.get('acceptedAtMs')
        if socket.get('state') not in ('DELIVERED', 'LATE') or not isinstance(at, (int, float)):
            continue
        if start <= at <= end:
            inside.append(socket['latencyMs'])
        elif lo <= at <= hi:
            outside.append(socket['latencyMs'])
    pick = lambda v: {'n': len(v), 'p95Ms': percentile(v, .95), 'p50Ms': percentile(v, .5)} if v else {'n': 0, 'p95Ms': 'UNMEASURED'}
    return {'verdict': 'OBSERVED' if inside and outside else 'UNMEASURED', 'insideLoad': pick(inside), 'outsideLoad': pick(outside),
            'basis': 'probe marks by acceptance time; outside = the steady window less the load interval'}
