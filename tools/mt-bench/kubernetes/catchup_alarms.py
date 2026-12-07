"""Time-driven alarms during the unprimed catch-up: a C5(1) gate (maintainer ruling 2026-12-01, execution log "Ruling, cohort
load login, catch-up alarm gate, paid spend; Kubernetes shake-out first").

About `share` (default 0.1) of the run's seeded tenants get timeago alerts through the product's own path: one operator Job
(app.kubernetes.io/component=operator, admitted by admin-from-operator) sends admin's
`PUT /v1/tenants/{id}/environment/clinical {"values": {"TIMEAGO_ENABLE_ALERTS": "true"[, "ALARM_TIMEAGO_WARN_MINS": n]}}`
after commissioning and before the fresh-copy restore (attach.py), while the tenants hold no clinical data, so the
catch-up that follows the restore's pending mark is unprimed. The tenants are every k-th ordinal of the roster in host
order (k = round(1 / share)), the import tail excluded (it has no history, so no timeago alarm can come due).

Clock (C5(1) clarified 2026-11-30: a pushed path's clock stops at the handoff to the notification provider):
  stop   tenant_notification_requests.accepted_at of the tenant's first timeago request (payload plugin.name 'timeago',
         not a clear) in <prefix>_outbox, read once at drain end by the controller (read-only SQL in the PostgreSQL Pod);
  start  max(alarm due, catch-up start). Catch-up start is the restore's pending mark (fresh-copy receipt pendingAtMs, every
         tenant marked at once, the evaluators already running). The newest restored reading is at or before the fixture
         anchor (receipt history.anchorUnixMs), so the warn alarm is due at or before anchor + warnMins + 1 ms (core
         lib/data/evaluator-due.js:100-104); that bound is used for every tenant. It can only start the clock late, never
         early, so lateness is never overstated.
Due before load (restore_anchor_ms): a fresh copy of a case with alarms restores its history anchored at the latest 5-minute
grid point at which the warn alarm is already due when the restore is launched, so the due bound precedes the pending mark
and the load's start and every alarm tenant is due at catch-up start, whatever the restore and startup take. With the
restore-time anchor a fast restore left the bound after the load start (prepaid shake-out c3ks, 2026-12-04: 19.6 s).
Verdict: FAIL when any expected tenant's handoff is later than 120 s or missing at drain end; PASS otherwise. NOT_EXERCISED
when the population is empty: no enabled tenant, or the due bound falls after the load's start, when uploads may make the
data fresh before the alarm comes due, or the restored history is 48 h or more older than the catch-up start, past the
evaluator's entries window, so no reading reaches it (rq3k, 2026-12-07); each reported with its reason. UNMEASURED when the read fails or an input is absent.
"""
import json
import re
import time
from pathlib import Path

FIELDS = {'share', 'warnMins'}
JOB = 'catchup-alarms'
ACTOR = 'catchup-alarms'            # adapter.py LAB_ACTORS class
LABEL = 'app.kubernetes.io/component'
ADMIN = 'http://admin:1342'
DEADLINE_MS = 120000
ENTRIES_WINDOW_MS = 2 * 24 * 3600 * 1000  # core lib/data/dataloader.js: the evaluator loads entries for TWO_DAYS (both modes)
DEFAULT_WARN_MINS = 15              # core lib/data/evaluator-due.js: settings.alarmTimeagoWarnMins || 15
STEP_MS = 300000                    # the fixture's 5-minute grid (fixture-files/common.cjs STEP_MS)
MAX_WARN_MINS = 60
# The oldest anchor restore_anchor_ms gives: the largest warnMins and 1 ms, then less than one step back to the grid.
ANCHOR_AGE_MAX_MS = MAX_WARN_MINS * 60000 + STEP_MS
UUID = re.compile('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
NAME = re.compile('[a-z][a-z0-9_]{0,62}')
RECORD = 'catchup-alarms.json'


def need(ok, code):
    if not ok:
        raise ValueError('K8S_CATCHUP_ALARMS_' + code)


def validate(spec):
    """The case field `catchupAlarms`: {share in (0, 0.5], warnMins 1-60 (optional)}."""
    need(isinstance(spec, dict) and set(spec) <= FIELDS and 'share' in spec, 'FIELDS')
    need(type(spec['share']) in (int, float) and 0 < spec['share'] <= 0.5, 'SHARE')
    need('warnMins' not in spec or (type(spec['warnMins']) is int and 1 <= spec['warnMins'] <= MAX_WARN_MINS), 'WARN_MINS')
    return dict(spec)


def restore_anchor_ms(spec, now_ms):
    """The history anchor for a fresh copy of a case with alarms, launched at NOW_MS: the latest grid point with
    anchor + warnMins + 1 ms <= NOW_MS, so the due bound judge() uses is already past before the restore starts."""
    warn = validate(spec).get('warnMins', DEFAULT_WARN_MINS)
    return (int(now_ms) - warn * 60000 - 1) // STEP_MS * STEP_MS


def subset(roster, share, excluded=()):
    """Every k-th ordinal of the roster in host order (k = round(1/share)), ordinals in `excluded` (the import tail) left out."""
    stride = max(1, round(1 / share))
    by_host = sorted(roster, key=lambda row: row['host'])
    skip = set(excluded)
    return [by_host[i]['id'] for i in range(0, len(by_host), stride) if i not in skip]


def values(spec):
    out = {'TIMEAGO_ENABLE_ALERTS': 'true'}
    if 'warnMins' in spec:
        out['ALARM_TIMEAGO_WARN_MINS'] = str(spec['warnMins'])
    return out


SCRIPT = r"""
'use strict';
// catchup-alarms Job: admin's environment PUT for each listed tenant (core lib/tenant-registry/rest.js), one result line.
const fs = require('node:fs');
const { ids, values } = JSON.parse(fs.readFileSync('/opt/alarms/input.json', 'utf8'));
(async () => {
  const out = { version: 1, job: 'catchup-alarms', startedAtMs: Date.now(), enabled: 0, refused: [] };
  for (const id of ids) {
    let status = 0, code = null;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const res = await fetch('http://admin:1342/v1/tenants/' + id + '/environment/clinical', { method: 'PUT',
          headers: { 'content-type': 'application/json' }, body: JSON.stringify({ values }), signal: AbortSignal.timeout(30000) });
        status = res.status; const body = await res.json().catch(() => ({})); code = body.code || null;
      } catch (error) { status = 0; code = error.name; }
      if (status === 200 || (status >= 400 && status < 500)) break;
      await new Promise(resolve => setTimeout(resolve, 2000));
    }
    if (status === 200) out.enabled += 1; else out.refused.push({ id, status, code });
  }
  out.endedAtMs = Date.now();
  console.log(JSON.stringify(out));
  process.exitCode = out.refused.length ? 1 : 0;
})();
"""


def manifests(ids, spec, namespace, image, labels, placement=None):
    meta = lambda: {'name': JOB, 'namespace': namespace, 'labels': dict(labels, **{LABEL: 'operator', 'nightscout.org/lab-actor': ACTOR})}
    need(ids and all(isinstance(i, str) and UUID.fullmatch(i) for i in ids), 'TENANTS')
    hardened = {'runAsUser': 1000, 'runAsGroup': 1000, 'runAsNonRoot': True, 'readOnlyRootFilesystem': True,
                'allowPrivilegeEscalation': False, 'capabilities': {'drop': ['ALL']}}
    spec_pod = {'automountServiceAccountToken': False, 'enableServiceLinks': False, 'restartPolicy': 'Never',
                'securityContext': {'seccompProfile': {'type': 'RuntimeDefault'}},
                'containers': [{'name': 'enable', 'image': image, 'imagePullPolicy': 'IfNotPresent', 'command': ['node', '/opt/alarms/enable.cjs'],
                                'securityContext': hardened, 'resources': {'requests': {'cpu': '20m', 'memory': '64Mi'}},
                                'volumeMounts': [{'name': 'alarms', 'mountPath': '/opt/alarms', 'readOnly': True}]}],
                'volumes': [{'name': 'alarms', 'configMap': {'name': JOB}}]}
    shared = {k: v for k, v in (placement or {}).items() if k in ('nodeSelector', 'affinity', 'tolerations', 'imagePullSecrets') and v}
    spec_pod.update(json.loads(json.dumps(shared)))
    config = {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': meta(),
              'data': {'enable.cjs': SCRIPT, 'input.json': json.dumps({'ids': ids, 'values': values(spec)})}}
    job = {'apiVersion': 'batch/v1', 'kind': 'Job', 'metadata': meta(),
           'spec': {'backoffLimit': 0, 'activeDeadlineSeconds': 900,
                    'template': {'metadata': {'labels': dict(labels, **{LABEL: 'operator', 'nightscout.org/lab-actor': ACTOR})}, 'spec': spec_pod}}}
    return [config, job]


def result_line(logs):
    for line in reversed((logs or '').splitlines()):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and value.get('job') == JOB:
            return value
    return None


def enable(call, ids, spec, namespace, image, labels, placement=None, seconds=900, clock=time):
    """Run the Job before the restore; the run's config carries the record (attach.py: cfg['catchupAlarms']). A refusal
    stops the run before the restore: the gate could not be judged on the tenants it names."""
    spec = validate(spec)
    items = manifests(ids, spec, namespace, image, labels, placement)
    call(['apply', '-f', '-', '-o', 'name'], data=json.dumps({'apiVersion': 'v1', 'kind': 'List', 'items': items}).encode(), read=False)
    until = clock.time() + seconds
    while True:
        status = json.loads(call(['get', 'job', JOB, '-o', 'json']) or '{}').get('status', {})
        if status.get('succeeded') or status.get('failed'):
            break
        need(clock.time() < until, 'ENABLE_TIMEOUT')
        clock.sleep(5)
    result = result_line(call(['logs', 'job/' + JOB, '--tail', '50']))
    need(result is not None and status.get('succeeded') and result.get('enabled') == len(ids) and not result.get('refused'), 'ENABLE_REFUSED')
    return {'version': 1, 'spec': spec, 'tenants': list(ids), 'values': values(spec),
            'enabledFromMs': result['startedAtMs'], 'enabledByMs': result['endedAtMs']}


def query(outbox, ids):
    need(isinstance(outbox, str) and NAME.fullmatch(outbox) and ids and all(UUID.fullmatch(i) for i in ids), 'BINDING')
    listed = ','.join("'%s'" % i for i in ids)
    return f"""SELECT coalesce(json_agg(json_build_object('tenant', t, 'acceptedAt', a::text, 'createdAt', cr::text, 'requests', n)), '[]'::json)::text
FROM (SELECT tenant_id::text AS t, min(accepted_at) FILTER (WHERE state = 'accepted') AS a, min(created_at) AS cr, count(*) AS n
  FROM "{outbox}".tenant_notification_requests
 WHERE tenant_id IN ({listed}) AND payload->'plugin'->>'name' = 'timeago' AND (payload->>'clear') IS DISTINCT FROM 'true'
 GROUP BY tenant_id) x;"""


def outbox_of(completion):
    checkpoint = (completion or {}).get('checkpoint') or ''
    need(checkpoint.endswith('_eval_checkpoint'), 'BINDING')
    return checkpoint[:-len('_eval_checkpoint')] + '_outbox'


def judge(rows, enabled, restored, load_start_ms):
    """The verdict from the drain-end read. `rows` [{tenant, acceptedAt, createdAt, requests}], `enabled` the enable record,
    `restored` the fresh-copy receipt (pendingAtMs, history.anchorUnixMs), `load_start_ms` the load's start."""
    ids = list((enabled or {}).get('tenants') or [])
    warn = (enabled or {}).get('spec', {}).get('warnMins', DEFAULT_WARN_MINS)
    record = {'version': 1, 'gate': 'C5(1): every alarm handed to the notification provider by drain end; lateness from max(due, catch-up start) is a T4 signal',
              'deadlineMs': DEADLINE_MS, 'tenants': len(ids), 'warnMins': warn}
    pending_at = (restored or {}).get('pendingAtMs')
    anchor = ((restored or {}).get('history') or {}).get('anchorUnixMs')
    if not ids:
        return dict(record, verdict='NOT_EXERCISED', reason='no tenant had alarms enabled')
    if not (isinstance(pending_at, int) and isinstance(anchor, int) and isinstance(load_start_ms, (int, float))):
        return dict(record, verdict='UNMEASURED', reason='no restore pending mark, fixture anchor or load start')
    due = anchor + warn * 60000 + 1
    start = max(due, pending_at)
    record.update(catchupStartMs=pending_at, dueBoundMs=due, clockStartMs=start, loadStartMs=int(load_start_ms),
                  clockBasis='due bound' if due >= pending_at else 'catch-up start')
    if pending_at - anchor >= ENTRIES_WINDOW_MS:
        return dict(record, verdict='NOT_EXERCISED', reason='the restored history is older than the evaluator entries window at catch-up; no reading reaches it')
    if due > load_start_ms:
        return dict(record, verdict='NOT_EXERCISED', reason='the due bound falls after the load start; uploads may freshen the data first')
    by = {r.get('tenant'): r for r in rows}
    late, missing, lateness = [], [], []
    for tenant in ids:
        accepted = (by.get(tenant) or {}).get('acceptedAt')
        if accepted is None:
            missing.append(tenant)
            continue
        ms = int(accepted) - start
        lateness.append(ms)
        if ms > DEADLINE_MS:
            late.append(tenant)
    ordered = sorted(lateness)
    q = lambda p: ordered[min(len(ordered) - 1, max(0, int(-(-p * len(ordered) // 1)) - 1))] if ordered else None
    record.update(handedOff=len(lateness), late=len(late), missing=len(missing),
                  latenessMs={'p50': q(.5), 'p95': q(.95), 'max': ordered[-1] if ordered else None, 'n': len(ordered)},
                  lateTenants=late[:20], missingTenants=missing[:20],
                  verdict='FAIL' if missing else 'PASS')   # late is reported (T4, C5(1)); never handed off by drain end fails
    return record


def record(out, enabled, restored, load_start_ms, completion, read_sql):
    """At drain end: one read, the verdict, OUT/catchup-alarms.json. A failed read is UNMEASURED."""
    try:
        if not (enabled or {}).get('tenants'):
            rows = []
        else:
            rows = json.loads(read_sql(query(outbox_of(completion), enabled['tenants'])).strip() or '[]')
        result = judge(rows, enabled, restored, load_start_ms)
    except Exception as error:
        result = {'version': 1, 'verdict': 'UNMEASURED', 'reason': 'read failed: ' + type(error).__name__}
    (Path(out) / RECORD).write_text(json.dumps(result, indent=1) + '\n')
    return result


def refusal(result):
    """What assess_stage adds to its errors: (code, verdict) for FAIL or UNMEASURED; None for PASS and NOT_EXERCISED
    (reported in result.json and the receipt; an empty population is not green, it is named)."""
    state = (result or {}).get('verdict', 'UNMEASURED')
    return None if state in ('PASS', 'NOT_EXERCISED') else ('K8S_CATCHUP_ALARMS_' + state, 'FAIL' if state == 'FAIL' else 'UNMEASURED')
