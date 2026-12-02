"""Stage stop bounds and the stage list of a K case (round 3, lane H3 and H5).

A stop bound is a diagnostic: a stage that has not finished at 2x its measured time (scaled linearly by tenant count)
stops and reports instead of being watched. It is not a gate and it decides no verdict. On a breach the stage writes
`stage-stop.json` (stage, bound, last progress, receipt pointer) and, with hold, the namespace is left in place for
diagnosis; the supervisor's deadline (case_supervisor.py) is the outer bound and still deletes it.

A stage with no measurement has no bound here: its existing default (3600 s or 900 s) stays.
"""
import json
import math
import subprocess
import time
from pathlib import Path

STOP_FILE = 'stage-stop.json'
MARGIN = 2
# stage -> (measured seconds, tenants at the measurement). Quoted from BRIEF-H-harness-velocity-20261128 (10k restore, four
# streams, local; commissioning at concurrency 4; catch-up at 5k; priming of 26,000 sockets at 10k tenants).
MEASURED = {
    'restore': (1328.0, 10000),
    'commissioning': (674.8, 10000),
    'catchup': (246.2, 5000),
    'viewer-priming': (838.9, 10000),
}
# The stages after the restore, in the order a workload takes them; `window` and `drain` end on conditions of their own
# (the case's window, drain-ends-on-condition) and carry no bound.
WORKLOAD_STAGES = ('catchup', 'connection-setup', 'viewer-priming', 'window', 'drain')
BOUNDED = tuple(MEASURED)


class StageStop(RuntimeError):
    def __init__(self, stage, bound):
        super().__init__('K8S_STAGE_STOP_' + stage.upper().replace('-', '_'))
        self.stage, self.bound = stage, bound


def bound(stage, tenants):
    """2x the measured stage time scaled linearly to `tenants`, in whole seconds; None for an unmeasured stage."""
    if stage not in MEASURED:
        return None
    seconds, basis = MEASURED[stage]
    return math.ceil(MARGIN * seconds * tenants / basis)


def bounds(tenants):
    return {stage: bound(stage, tenants) for stage in BOUNDED}


def validate(declared):
    """A declared `stageBounds` mapping: known stages with positive whole seconds."""
    if not (isinstance(declared, dict) and declared and set(declared) <= set(BOUNDED)
            and all(type(v) is int and v > 0 for v in declared.values())):
        raise ValueError('K8S_STAGE_BOUNDS')
    return declared


# attach.py's command labels that are bounded stages.
STAGE_OF_LABEL = {'fresh-copy': 'restore', 'catchup': 'catchup'}


def effective(label, declared):
    """(stage, bound seconds) for an attach command label, or (None, None) when the label is not a bounded stage or the
    case declares no bound for it (the command keeps its own default)."""
    stage = STAGE_OF_LABEL.get(label)
    return (stage, declared[stage]) if stage in (declared or {}) else (None, None)


def stage_list(workload):
    """The stages a case's workload takes after the restore. A storage-latency case primes no viewer sockets, so
    `viewer-priming` is absent from its list (decision run-profiles-by-question)."""
    viewers = workload.get('logicalPollingClients', 0) or (workload.get('viewerSetup') or {}).get('mix')
    stages = []
    for stage in WORKLOAD_STAGES:
        if stage == 'catchup' and workload.get('catchupGate') is None:
            continue
        if stage == 'viewer-priming' and not viewers:
            continue
        stages.append(stage)
    return stages


def write_stop(directory, stage, bound_seconds, elapsed_seconds, progress=None, receipt=None, hold=True, clock=time.time):
    document = {'version': 1, 'stage': stage, 'boundSeconds': bound_seconds, 'elapsedSeconds': round(elapsed_seconds, 3),
                'lastProgress': progress, 'receipt': receipt, 'hold': bool(hold), 'at': int(clock())}
    path = Path(directory) / STOP_FILE
    path.write_text(json.dumps(document, indent=2) + '\n')
    path.chmod(0o600)
    return document


def held(directory):
    """True when a stage stopped at its bound and asked to keep its namespace for diagnosis."""
    path = Path(directory) / STOP_FILE
    try:
        return bool(json.loads(path.read_bytes()).get('hold'))
    except (OSError, ValueError):
        return False


def run_bounded(stage, bound_seconds, argv, directory, *, progress=lambda: None, receipt=None, hold=True, run=subprocess.run, clock=time.monotonic):
    """Run one stage command with its stop bound. A breach writes stage-stop.json and raises StageStop; the caller
    leaves the namespace to the hold (lifecycle.py `finally`) instead of deleting it."""
    began = clock()
    try:
        return run([str(x) for x in argv], timeout=bound_seconds)
    except subprocess.TimeoutExpired:
        write_stop(directory, stage, bound_seconds, clock() - began, progress(), receipt, hold)
        raise StageStop(stage, bound_seconds) from None


def cleanup_unless_held(directory, cleanup):
    """The lifecycle's owned cleanup, skipped (and recorded) when a stage stopped at its bound with hold. Returns the
    cleanup's result, or None when the namespace was kept."""
    if held(directory):
        (Path(directory) / 'held.json').write_text(json.dumps({'held': True, 'reason': 'stage-stop', 'releasedBy': 'supervisor deadline or stale heartbeat'}) + '\n')
        return None
    return cleanup()


# The three call sites (attach.py, lifecycle.py, execute.py) are scripts; their bound logic lives here so it is tested.

def stop_if_bound(stage, stop, remaining, directory, began, progress, receipt, clock=time.monotonic, kubectl=None):
    """After a command timed out: when the timeout was this stage's own bound (not the work deadline), record the stop
    (and, given `kubectl`, the namespace's waiting Pods, `pending_pods`) and raise StageStop; otherwise return and let the
    caller re-raise the timeout."""
    if stage is not None and stop is not None and remaining == stop:
        write_stop(directory, stage, stop, clock() - began, progress, receipt)
        if kubectl:
            pending_pods(kubectl, directory)
        raise StageStop(stage, stop)


PENDING_FILE = 'stage-stop-pods.json'


def pending_pods(kubectl, directory, run=subprocess.run):
    """Why the stage's work did not run: every Pod of the namespace not Running or Succeeded, with its owner, conditions
    (an unschedulable Pod's `PodScheduled` False carries the scheduler's reason, e.g. `Insufficient cpu`), container
    waiting states and the events naming it. `kubectl` is the namespaced kubectl argv. A failed read is recorded, never
    raised: the stop stays the stop."""
    document = {'version': 1, 'pods': [], 'errors': []}

    def get(*args):
        try:
            result = run([str(x) for x in (*kubectl, 'get', *args, '-o', 'json')], capture_output=True, timeout=20)
            if result.returncode:
                document['errors'].append({'get': args[0], 'exit': result.returncode})
                return []
            return json.loads(result.stdout).get('items') or []
        except (subprocess.SubprocessError, OSError, ValueError) as error:
            document['errors'].append({'get': args[0], 'error': type(error).__name__})
            return []
    events = {}
    for event in get('events'):
        involved = event.get('involvedObject') or {}
        if involved.get('kind') == 'Pod':
            events.setdefault(involved.get('name'), []).append(
                {k: event.get(k) for k in ('type', 'reason', 'message', 'count', 'lastTimestamp')})
    for pod in get('pods'):
        status = pod.get('status') or {}
        if status.get('phase') in ('Running', 'Succeeded'):
            continue
        meta = pod.get('metadata') or {}
        document['pods'].append({
            'name': meta.get('name'), 'phase': status.get('phase'),
            'owner': [[o.get('kind'), o.get('name')] for o in meta.get('ownerReferences') or []],
            'nodeSelector': (pod.get('spec') or {}).get('nodeSelector'),
            'conditions': [{k: c.get(k) for k in ('type', 'status', 'reason', 'message')} for c in status.get('conditions') or []],
            'waiting': [{'container': c.get('name'), **((c.get('state') or {}).get('waiting') or {})}
                        for c in status.get('initContainerStatuses', []) + status.get('containerStatuses', [])
                        if (c.get('state') or {}).get('waiting')],
            'events': events.get(meta.get('name'), [])})
    path = Path(directory) / PENDING_FILE
    path.write_text(json.dumps(document, indent=2) + '\n')
    path.chmod(0o600)
    return document


def wait_commissioning(wait_job, declared, default_seconds, directory, clock=time.monotonic):
    """The provision Job wait under the commissioning bound. `wait_job(name, seconds)` raises RuntimeError
    K8S_JOB_DEADLINE_PROVISION at its own deadline."""
    bound_seconds = (declared or {}).get('commissioning')
    seconds = min(default_seconds, bound_seconds) if bound_seconds else default_seconds
    began = clock()
    try:
        wait_job('provision', seconds)
    except RuntimeError as stalled:
        if bound_seconds and bound_seconds < default_seconds and str(stalled) == 'K8S_JOB_DEADLINE_PROVISION':
            write_stop(directory, 'commissioning', bound_seconds, clock() - began, None, 'job/provision')
            raise StageStop('commissioning', bound_seconds) from None
        raise


def priming_breached(environ, began, running, receipt, clock=time.monotonic):
    """The viewer-priming wait (execute.py): after the bound, with the probe still running, record the stop and raise."""
    bound_seconds = int(environ.get('NS_STAGE_BOUND_VIEWER_PRIMING', '0') or 0)
    if bound_seconds and running and clock() - began > bound_seconds:
        write_stop(environ['NS_STAGE_STOP_DIR'], 'viewer-priming', bound_seconds, clock() - began, 'first frames not complete', receipt)
        raise StageStop('viewer-priming', bound_seconds)
