"""Wait for the evaluators to catch up before viewer priming and load (lane nominal-ladder, 2026-11-23).

A restore of a fixture anchored hours earlier makes every tenant due at once; the nominal design requires roles ready
and caught up before load. Campaign lanel-c2-02 primed 13,000 viewers during a 32-evaluator catch-up wave (app nodes at
76-88 % CPU) and stalled (M7_VIEWER_SETUP_STALLED). This gate reads the evaluators' durable `-completed` work rows
(read-only SQL, one statement per sample) and returns once, for a sustained window:

  overdue   active tenants whose next due cycle (work_due_at) is more than `overdueGraceSeconds` in the past
  pending   active tenants carrying a writer pending mark (work_pending_at)
  over120s  the summed durable lag counter of completions later than 120 s (lag_over_120s)

overdue and pending stay at or below `toleranceTenants`, and over120s does not grow. The time from the gate's start to
the caught-up sample is reported as warm-up, scored apart. Settings (workload.catchupGate):
{windowSeconds 30, pollSeconds 30, deadlineSeconds 3600, overdueGraceSeconds 60, toleranceTenants 0}.

The confirmation window is 30 s (decision catchup-gate-short-confirmation, 2026-11-25; it was 300 s). The replay of
the frozen 3k sampler cleared at 153.3 s with 30 s against 428.7 s with 300 s. A shorter wait hides nothing because
admission is not the end of the observation: `Sampler` keeps reading the same snapshot (plus the oldest pending age)
through load and drain, and `recurrence` reports any backlog that returns after admission. That report is a field,
never a stop; every accepted write keeps its own clinical clock (deadline from acceptance), unchanged here.
"""
import json
import re
import threading
import time

DEFAULTS = {'windowSeconds': 30, 'pollSeconds': 30, 'deadlineSeconds': 3600, 'overdueGraceSeconds': 60,
            'toleranceTenants': 0}
NAME = re.compile('[a-z][a-z0-9_]{0,62}')
MISSED_SAMPLES = 3


class NotCaughtUp(RuntimeError):
    pass


def settings(value):
    if value is None:
        return None
    if value is True:
        value = {}
    if not (isinstance(value, dict) and set(value) <= set(DEFAULTS)
            and all(type(v) is int and v >= 0 for v in value.values())):
        raise ValueError('K8S_CATCHUP_GATE_SETTINGS')
    s = dict(DEFAULTS, **value)
    if not (s['pollSeconds'] >= 1 and s['windowSeconds'] >= s['pollSeconds'] and s['deadlineSeconds'] > s['windowSeconds']):
        raise ValueError('K8S_CATCHUP_GATE_SETTINGS')
    return s


def query(completion, grace_seconds):
    """One snapshot of the active tenants' evaluator work rows."""
    writer = completion.get('writerDriven') or {}
    consumer = completion.get('consumer')
    names = (completion.get('checkpoint'), writer.get('lifecycle'))
    if not (all(isinstance(n, str) and NAME.fullmatch(n) for n in names) and isinstance(consumer, str)
            and re.fullmatch('evaluator-[A-Za-z0-9_-]{1,100}-completed', consumer) and type(grace_seconds) is int):
        raise ValueError('K8S_CATCHUP_GATE_BINDING')
    checkpoint, lifecycle = names
    return f"""WITH now_ms AS (SELECT floor(extract(epoch FROM clock_timestamp()) * 1000)::bigint AS t),
rows AS (SELECT o.work_due_at, o.work_pending_at, o.lag_over_120s, o.lag_count
   FROM "{lifecycle}".tenant_lifecycle_windows l
   JOIN "{checkpoint}".tenant_consumer_checkpoint o ON o.tenant_id = l.tenant_id AND o.consumer = '{consumer}'
  WHERE l.phase = 'active' AND o.work_enabled)
SELECT json_build_object('readAtMs', (SELECT t FROM now_ms)::text, 'tenants', count(*),
  'overdue', count(*) FILTER (WHERE work_due_at < (SELECT t FROM now_ms) - {grace_seconds * 1000}),
  'pending', count(*) FILTER (WHERE work_pending_at IS NOT NULL),
  'oldestPendingAgeMs', coalesce((SELECT t FROM now_ms) - min(work_pending_at), 0)::text,
  'over120s', coalesce(sum(lag_over_120s), 0)::text, 'lagCount', coalesce(sum(lag_count), 0)::text)::text FROM rows;"""


def decode(raw):
    doc = json.loads(raw)
    out = {k: int(doc[k]) for k in ('readAtMs', 'tenants', 'overdue', 'pending', 'over120s', 'lagCount')}
    if 'oldestPendingAgeMs' in doc:
        out['oldestPendingAgeMs'] = int(doc['oldestPendingAgeMs'])
    if out['tenants'] < 1:
        raise ValueError('K8S_CATCHUP_GATE_NO_TENANTS')
    return out


def caught_up(samples, s):
    """Index of the first sample that closes a window of `windowSeconds` in which every sample is at baseline and
    over120s did not grow; None if no such window yet."""
    start = None
    for i, x in enumerate(samples):
        quiet = x['overdue'] <= s['toleranceTenants'] and x['pending'] <= s['toleranceTenants']
        if not quiet or (start is not None and x['over120s'] != samples[start]['over120s']):
            start = i if quiet else None
            continue
        if start is None:
            start = i
        if x['readAtMs'] - samples[start]['readAtMs'] >= s['windowSeconds'] * 1000:
            return i
    return None


def wait(fetch, s, clock=time, log=None):
    """Sample until caught up (returns the record) or the deadline (raises NotCaughtUp with the record attached)."""
    began = clock.time()
    samples = []
    missed = lost = 0
    while True:
        try:
            samples.append(decode(fetch()))
            lost = 0
        except Exception:
            # One missed sample is a gap in the series, not the gate's answer. The stability window is still
            # measured between samples that were read; MISSED_SAMPLES in a row end the wait as before.
            missed, lost = missed + 1, lost + 1
            if lost >= MISSED_SAMPLES:
                raise
            if log:
                log({'missedSample': True, 'at': clock.time()})
            clock.sleep(s['pollSeconds'])
            continue
        if log:
            log(samples[-1])
        done = caught_up(samples, s)
        if done is not None:
            return {'verdict': 'CAUGHT_UP', 'settings': s, 'startedAt': began, 'caughtUpAtMs': samples[done]['readAtMs'],
                    'warmupSeconds': round((samples[done]['readAtMs'] - samples[0]['readAtMs']) / 1000, 1),
                    'gateSeconds': round(clock.time() - began, 1), 'missedSamples': missed, 'samples': samples}
        if clock.time() - began >= s['deadlineSeconds']:
            error = NotCaughtUp('K8S_CATCHUP_NOT_REACHED')
            error.record = {'verdict': 'UNMEASURED', 'code': 'K8S_CATCHUP_NOT_REACHED', 'settings': s, 'startedAt': began,
                            'samples': samples}
            raise error
        clock.sleep(s['pollSeconds'])


def backlogged(x, s):
    """A sample with backlog: overdue or pending above tolerance, or a pending mark older than the overdue grace."""
    return (x['overdue'] > s['toleranceTenants'] or x['pending'] > s['toleranceTenants']
            or x.get('oldestPendingAgeMs', 0) > s['overdueGraceSeconds'] * 1000)


def recurrence(samples, s, admitted=None, missed=0):
    """Backlog after admission, as a reported field (never a stop). `admitted` is the gate's caught-up sample (its
    over120s is the baseline); `samples` are read after it. Pending marks are ordinary while writes arrive, so the
    record carries the series' extremes, the samples with backlog by the gate's own test and with the oldest
    pending mark past the per-write clinical deadline (120 s), and the over120s growth since admission."""
    record = {'verdict': 'OBSERVED' if samples else 'UNMEASURED', 'role': 'reported field, not a stop',
              'basis': 'catch-up gate snapshot sampled after admission through load and drain',
              'settings': s, 'samples': len(samples), 'missedSamples': missed}
    if not samples:
        return record
    origin = admitted['readAtMs'] if admitted else samples[0]['readAtMs']
    base = admitted['over120s'] if admitted else samples[0]['over120s']
    ages = [x['oldestPendingAgeMs'] for x in samples if 'oldestPendingAgeMs' in x]
    hits = [x for x in samples if backlogged(x, s)]
    record.update({
        'admittedAtMs': admitted['readAtMs'] if admitted else None,
        'spanSeconds': round((samples[-1]['readAtMs'] - origin) / 1000, 3),
        'maxPending': max(x['pending'] for x in samples), 'maxOverdue': max(x['overdue'] for x in samples),
        'maxOldestPendingAgeSeconds': round(max(ages) / 1000, 3) if ages else 'UNMEASURED',
        'over120sGrowth': samples[-1]['over120s'] - base,
        'backlogSamples': len(hits),
        'pendingPastClinicalDeadlineSamples': sum(1 for a in ages if a > 120000),
        'recurringBacklog': bool(hits),
        'firstBacklogAfterAdmissionSeconds': round((hits[0]['readAtMs'] - origin) / 1000, 3) if hits else None,
    })
    return record


class Sampler:
    """Reads the gate's snapshot every pollSeconds on a daemon thread from admission until `stop()`. A failed read is
    a missed sample; nothing here raises into the stage."""

    def __init__(self, fetch, s, admitted=None, log=None, clock=time):
        self.fetch, self.s, self.admitted, self.log, self.clock = fetch, s, admitted, log, clock
        self.samples, self.missed = [], 0
        self._stop = threading.Event()
        self._thread = None

    def sample(self):
        try:
            x = decode(self.fetch())
        except Exception:
            self.missed += 1
            return None
        self.samples.append(x)
        if self.log:
            try:
                self.log(x)
            except Exception:
                pass
        return x

    def _run(self):
        while not self._stop.wait(self.s['pollSeconds']):
            self.sample()

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True, name='catchup-backlog')
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=self.s['pollSeconds'] + 100)
        self.sample()  # the closing sample at the end of drain
        return recurrence(self.samples, self.s, self.admitted, self.missed)
