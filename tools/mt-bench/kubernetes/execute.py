"""Operator execution of unchanged M7 work/oracles through Kubernetes transport."""
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import threading
from urllib.parse import urlparse
from types import SimpleNamespace
import kube_adapter as k
import workload_runtime
import catchup


def environment(c, d):
    env = {key: value for key, value in os.environ.items() if key not in ('NODE_PATH', 'NODE_OPTIONS', 'LD_PRELOAD', 'LD_LIBRARY_PATH', 'M7_PROBE_LEDGER')}
    env.update(M7_RUN_PURPOSE='discovery', M7_GENERATOR_ROOT=c['driver']['dependencies'],
               M7_COMPLETION_SOURCE=json.dumps(c['completion']), K8S_ADAPTER=str(k.HERE / 'adapter.py'),
               K8S_PYTHON=sys.executable, K8S_RUN_DIRECTORY=str(d))
    env.update(workload_runtime.workload_inputs.probe_ledger_env(c.get('workload', {})))
    return env


def actor(c):
    driver = c['driver']
    k.need(driver['hostId'] == c['observer']['hostId'], 'NATIVE_ACTORS_REQUIRE_SAME_HOST')
    k.need(all(key in driver for key in ('node','nodeSha256','dependencies','coreRepository','packageSha256','lockSha256')),'DRIVER_INPUTS_REQUIRED','UNMEASURED')
    # The driver is the instrument, not the product: its tools and dependency
    # tree are recorded as found, not re-proved against core's Git objects or
    # the captured hashes on every run.
    tools = {}
    for name in ('node', 'k6'):
        if name in driver:
            k.need(Path(driver[name]).is_absolute(), 'DRIVER_TOOL_PATH')
            tools[name + 'Sha256'] = k.digest(driver[name])
    deps = Path(driver['dependencies'])
    tools.update(packageSha256=k.digest(deps / 'package.json'), lockSha256=k.digest(deps / 'package-lock.json'))
    cgroup = Path('/proc/self/cgroup').read_text().strip()
    relative = cgroup.splitlines()[0].split(':', 2)[-1]
    root = Path('/sys/fs/cgroup') / relative.lstrip('/')
    limits = {name: (root / name).read_text().strip() if (root / name).is_file() else 'UNMEASURED' for name in ('cpu.max', 'memory.max', 'memory.swap.max', 'cpu.stat', 'memory.current', 'memory.peak', 'memory.events')}
    scope = finite_scope(c, limits)
    return {'hostId': driver['hostId'], 'sharedHost': True, 'dependencies': str(deps),
            'observedTools': tools, 'matchesCapture': all(driver.get(key) == value for key, value in tools.items()),
            'localCgroup': cgroup, 'resourceReadback': limits, 'requestedResources': driver['resources'],
            'budgetEnforcement': scope}


def native_resource_observation(out, initial):
    """Retain combined driver/observer lifetime peaks before their scope exits."""
    current=Path('/proc/self/cgroup').read_text().strip()
    k.need(current==initial['localCgroup'],'NATIVE_CGROUP_CHANGED')
    root=Path('/sys/fs/cgroup')/current.splitlines()[0].split(':',2)[-1].lstrip('/')
    values={}
    for name in ('cpu.stat','cpu.max','memory.current','memory.peak','memory.events','memory.max','memory.swap.max'):
        try:values[name]=(root/name).read_text().strip()
        except OSError:values[name]='UNMEASURED'
    k.write(Path(out)/'native-resources-final.json',dict(localCgroup=current,readback=values,
        scope=initial.get('localScope','combined native driver/controller/observer cgroup lifetime peak; no split or phase peak inferred')))


def finite_scope(c, limits):
    """Native driver/controller/observer children inherit this finite scope."""
    cpu = limits.get('cpu.max','').split()
    memory = limits.get('memory.max','')
    ceiling_cpu = sum(c[name]['resources']['millicpus'] for name in ('driver','observer'))
    ceiling_memory = sum(c[name]['resources']['memoryBytes'] for name in ('driver','observer'))
    k.need(len(cpu)==2 and all(v.isdigit() and int(v)>0 for v in cpu) and memory.isdigit() and int(memory)>0 and limits.get('memory.swap.max')=='0','FINITE_ACTOR_SCOPE_REQUIRED','UNMEASURED')
    k.need(int(cpu[0])*1000<=ceiling_cpu*int(cpu[1]) and int(memory)<=ceiling_memory,'ACTOR_SCOPE_EXCEEDS_BUDGET')
    return {'scope':'combined native driver and observer, inherited by children','cpuMax':limits['cpu.max'],'memoryMax':int(memory),'swapMax':0,
            'declaredCombined':{'millicpus':ceiling_cpu,'memoryBytes':ceiling_memory}}


def wait_observed(process, seconds, failures):
    """Stop waiting for an owned worker as soon as its parallel observation fails."""
    until = time.monotonic() + seconds
    while True:
        if failures:
            raise failures[0]
        remaining = until - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(process.args, seconds)
        try:
            return process.wait(timeout=min(remaining, .5))
        except subprocess.TimeoutExpired:
            continue


def finite(c, argv, *, env=None, data=None, output=None, error_output=None, seconds=120,
           failures=None, outcome=None, failure_stdout=None):
    """coreutils timeout survives loss of its parent and bounds the native child.

    Only this owned process group is signalled. Cluster cleanup stays HUMAN.
    """
    bound = min(seconds, k.deadline(c))
    argv = ['/usr/bin/timeout', '--signal=TERM', '--kill-after=3s', str(max(.01, bound)) + 's', *map(str, argv)]
    process = subprocess.Popen(argv, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                               stdout=output or subprocess.PIPE, stderr=error_output or output or subprocess.PIPE,
                               env=env, start_new_session=True)
    try:
        if failures is None:
            out, err = process.communicate(input=data, timeout=bound + 5)
        else:
            # Stream both descriptors directly into retained files while polling for failures.
            k.need(output is not None and data is None, 'WORKER_CAPTURE_REQUIRED')
            wait_observed(process, bound + 5, failures)
            out, err = None, None
        if process.returncode != 0:
            code = (err or b'').decode(errors='replace').strip()
            if failure_stdout is not None:
                failure_stdout(code, out or b'')
            if k.re.fullmatch(r'(K8S|M7)_[A-Z_]+', code):
                raise k.Refused(code, 'UNMEASURED' if 'UNMEASURED' in code else 'FAIL')
            raise k.Refused('K8S_NATIVE_PROCESS_FAILED', 'UNMEASURED')
        k.deadline(c)
        return out
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
        if outcome is not None:
            k.write(outcome, {'returncode': process.returncode, 'boundSeconds': bound,
                             'scope': 'owned native process group; no mutation replay'})


def native_k6(c, out, script, *, env, seconds, failures=None, shard=None, options=(), trace_bytes=None):
    suffix = '' if shard is None else f'-{shard}'
    eventlog = out / ('k6.log' if shard is None else f'k6-shard-{shard}.log')
    native = out / f'k6-native{suffix}.log'
    summary = out / f'k6-summary{suffix}.json'
    # k6 buffers the file log backend and can lose it on process-group TERM.
    # Stream the logger to its own descriptor so terminal stdout stays separate.
    argv = [c['driver']['k6'], 'run', '--quiet', '--log-output=stderr',
            '--summary-export', summary, *options, script]
    if trace_bytes is not None:
        argv[:0] = ['/usr/bin/prlimit', f'--fsize={trace_bytes}:{trace_bytes}', '--']
    def private_log_opener(path, flags):
        return os.open(path, flags, 0o600)
    with open(eventlog, 'xb', opener=private_log_opener) as events, open(native, 'xb', opener=private_log_opener) as output:
        finite(c, argv, env=env, output=output, error_output=events, seconds=seconds, failures=failures,
               outcome=out / f'k6-process{suffix}.json')


def configured_load(d, out, c, env, setup, ordinary):
    """Use the local generator, wrapper, roster splitter and accounting natively."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import driver_shards
    import driver_accounting as driver
    m = workload_runtime.driver_manifest(c)
    plans = driver.expected_plans(m)
    cfg = m['cadence']['driverPlan']
    n = len(plans)
    rows = (driver_shards.plan(len(ordinary), m['cadence']['hotFactor'], m['cadence'].get('offeredRps'), n)
            if n > 1 else [dict(index=0, start=0, end=len(ordinary), tenants=len(ordinary),
                               hotFactor=m['cadence']['hotFactor'], offeredRps=m['cadence'].get('offeredRps'))])
    folder = driver_shards.write_rosters(out / 'shards', ordinary, rows)
    if n > 1:
        k.write(out / 'k6-shard-plan.json', {'shards': rows})
    k.write(out / 'driver-plans.json', {'plans': plans, 'transport': 'kubernetes-native',
                                      'manifest': m, 'pooledPercentiles': 'UNMEASURED'})
    errors = []
    def run(row):
        index = row['index']; suffix = '-' + str(index) if n > 1 else ''
        local = dict(env, **driver.configured_environment(m, index),
                     TENANTS_FILE=str(folder / ('tenants-%d.private.json' % index)),
                     HOT_FACTOR=str(row['hotFactor']), SHAPES=','.join(cfg['scenarios']))
        if row['offeredRps'] is not None:
            local['OFFERED_RPS'] = str(row['offeredRps'])
        options = ['--address', '127.0.0.1:0']
        if cfg['observer'] == 'scheduling-v1':
            options += ['--out', 'csv=' + str(out / ('k6-scheduling' + suffix + '.csv.gz'))]
        resultfile = out / ('k6-process' + suffix + '.json')
        try:
            native_k6(c, out, d / driver.SCRIPT, env=local,
                      seconds=c['workload']['loadSeconds'] + setup +
                              max(r['gracefulStopSeconds'] for r in cfg['scenarios'].values()) + 5,
                      shard=index if n > 1 else None, options=options, trace_bytes=cfg['maxTraceBytes'])
        finally:
            rc = k.document(resultfile)['returncode'] if resultfile.exists() else None
            if n > 1:
                (out / ('k6-shard-%d.rc' % index)).write_text(str(rc) + '\n')
    with ThreadPoolExecutor(max_workers=n) as pool:
        for future in as_completed([pool.submit(run, row) for row in rows]):
            try: future.result()
            except Exception as error: errors.append(error)
    if n > 1:
        driver_shards.collect(out, rows)
    try:
        observation = driver.retain(d, m)
    except Exception:
        k.write(out / 'driver-partial.json', driver.partial_configured(d, m))
        if errors: raise errors[0]
        raise
    k.write(out / 'driver-accounting.json', observation)
    if errors: raise errors[0]
    return observation


def ordinary_driver_inputs(c, tenants, out, env):
    """Project the verified roster only at the k6 boundary."""
    ordinary = workload_runtime.ordinary_roster(c, tenants, k.need)
    if 'driverPlan' not in c['workload'] and len(ordinary) < len(tenants):
        path = out / 'ordinary-tenants.private.json'
        k.write(path, ordinary)
        env['TENANTS_FILE'] = str(path)
    return ordinary


def roster(c):
    if 'primerOutput' in c:
        import primer
        d = Path(c['primerOutput']).parent
        primer.require_roster(d, c, k.active_baseline(d))
    tenants = k.document(c['tenantsFile'])
    k.need(isinstance(tenants, list) and len(tenants) == c['tenants'] and len({r['id'] for r in tenants}) == len(tenants), 'TENANT_ROSTER')
    k.evaluator_progress.validate_ids([r['id'] for r in tenants])
    k.need(all(isinstance(r.get('token'), str) and r['token'] and isinstance(r.get('host'), str) and r['host'].endswith('.test') for r in tenants), 'SYNTHETIC_TENANTS_REQUIRED')
    return tenants


def completion(c):
    b = c.get('completion', {}).get('binding', {})
    k.need(b.get('kind') == 'evaluator-work-v2' and b.get('pair') == c['pins']['pair'] and b.get('imageId') == c['pins']['appImageId'] and b.get('instrument') == c['pins']['instrument'], 'COMPLETION_SOURCE_CHANGED')


def progress_refusal(error):
    code = str(error)
    result = {'verdict':getattr(error, 'verdict', 'UNMEASURED'),
              'code':code if code == 'EVALUATOR_SCOPE_UNSAFE' or
                     k.re.fullmatch(r'(?:K8S|M7)_[A-Z0-9_]+', code) else 'K8S_PROGRESS_CAPTURE_FAILED',
              'errorType':type(error).__name__}
    if isinstance(error, k.evaluator_progress.Refused) and getattr(error, 'diagnostic', None):
        # The actual strict reader owns this bounded, allowlisted projection.
        result['diagnostic'] = error.diagnostic
    return result


def progress(d, c, objects, client, *, raw_output=None, until=None):
    with k.observation_deadline(until):
        k.deadline(c)
        ids = [r['id'] for r in roster(c)]
        baseline = k.active_baseline(d)
        before = k.observe(c, objects, client, baseline)
        k.deadline(c)
        # One progress instance per evaluator Pod, named as Compose names its slices.
        pods = k.role_pods(c, before, 'evaluator')
        services = dict(zip(k.evaluator_services(len(pods)), pods))
        selected=c.get('workload',{}).get('evaluatorProgressBudget')
        policy=k.evaluator_progress.capture_policy(selected)
        helper = (k.M7 / 'evaluator-progress.cjs').read_text()
        captures = {}
        for service in services:
            # K=1 keeps the original file names; ordinal i>0 adds its service name.
            raw_path = raw_output if raw_output is None or service == 'evaluator' else \
                raw_output.with_name(raw_output.name.removesuffix('.private.jsonl')+'-'+service+'.private.jsonl')
            captures[service] = ({'captureStatus':'UNAVAILABLE'}, raw_path, raw_path and
                                 raw_path.with_name(raw_path.name.removesuffix('.private.jsonl')+'-response.json'))
        def fetch(role, selected, queries, budget):
            pod, container = services[role]
            response, raw_output, response_path = captures[role]
            prefix = 'const M7_PROGRESS_IDS=' + json.dumps(selected) + ';const M7_PROGRESS_QUERY_BUDGET=' + str(queries) + ';const M7_PROGRESS_BYTE_BUDGET=' + str(budget) + ';\n'
            def retain(raw, returncode, boundary='client-response-sink'):
                fd = os.open(raw_output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(raw)
                identity = before['pods'][pod]
                response.update(observedAt=time.time(), bytes=len(raw), sha256=k.digest(raw_output),
                    namespaceUid=before['namespace']['uid'], podUid=identity['uid'],
                    containerId=identity['containers'][container]['containerID'], pins=c['pins'], capturePolicy=policy,
                    captureStatus='BOUNDED_RETURNED_STDOUT', captureBoundary=boundary,
                    processReturnCode=returncode, transportSucceeded=returncode == 0)
                k.write(response_path, response)
            # ThreadPoolExecutor does not inherit the caller's ContextVars.
            with k.observation_deadline(until):
                k.deadline(c)
                raw = client.call(['exec', '-i', pod, '-c', container, '--', 'node', '-'],
                                  data=(prefix + helper).encode(), read=False, output_limit=budget,
                                  response_sink=retain if raw_output is not None else None)
                if raw_output is not None and response['captureStatus'] == 'UNAVAILABLE':
                    # Inert test transports can return without calling the sink.
                    k.need(isinstance(raw, bytes) and len(raw) <= budget, 'OBSERVATION_BOUND', 'UNMEASURED')
                    retain(raw, 0, boundary='caller-return')
                k.deadline(c)  # A late successful fetch cannot become a pass.
                return raw
        value, primary, post = None, None, None
        try:
            # A static slice answers only for its own tenants: each ordinal is asked for its share.
            value = k.evaluator_progress.round_view(list(services), ids, fetch, demand_driven=True, policy=policy, sliced=True)
        except BaseException as error:
            primary = error
        try:
            # Verify UID/container/source binding even when decoding refused.
            k.observe(c, objects, client, baseline)
            k.deadline(c)
        except BaseException as error:
            post = error
        for response, raw_path, response_path in captures.values():
            if response_path is None:
                continue
            response.update(postObservation='VERIFIED' if post is None else 'REFUSED',
                            responseRetained=raw_path.is_file(), sourceDecode='REFUSED' if
                            isinstance(primary, k.evaluator_progress.Refused) else 'UNMEASURED' if primary else 'PASS')
            if primary is not None: response['sourceRefusal'] = progress_refusal(primary)
            if post is not None: response['postRefusal'] = progress_refusal(post)
            k.write(response_path, response)
        if post is not None:
            if primary is not None: post.source_refusal = progress_refusal(primary)
            raise post
        if primary is not None: raise primary
        if selected is not None:value['capturePolicy']=policy
        return value


def retained_progress(d, out, c, objects, client, name, *, until=None):
    raw = out/(name+'.private.jsonl')
    try:
        value = progress(d, c, objects, client, raw_output=raw, until=until)
    except Exception as error:
        evidence = {**progress_refusal(error), 'responseRetained':raw.is_file(), 'pins':c['pins']}
        if getattr(error, 'source_refusal', None): evidence['sourceRefusal'] = error.source_refusal
        k.write(out/(name+'-failure.json'), evidence)  # a figure, never a stop
        return None
    k.write(out/(name+'.json'), value)
    return value


def sql_bookend(d, out, c, objects, client, name):
    """Writer-driven bookend from the durable -completed rows (progress_sql); a figure, never a stop."""
    import clinical_sql, progress_sql
    raw = out/(name+'.private.jsonl')
    ids = [r['id'] for r in roster(c)]
    baseline = k.active_baseline(d)
    def fetch():
        pod, container = clinical_sql.observe(c, objects, client, baseline, continuity_verdict='UNMEASURED')
        remaining = min(120, k.deadline(c))
        return k.postgres_read(client, pod, container,
                               f'SET LOCAL statement_timeout={max(1, int(remaining * 1000))};\n' + progress_sql.query(c['completion']),
                               timeout=remaining)
    try:
        value = progress_sql.capture(fetch, ids, raw_output=raw)
    except Exception as error:
        k.write(out/(name+'-failure.json'), {**progress_refusal(error), 'source':progress_sql.SOURCE,
                                              'responseRetained':raw.is_file(), 'pins':c['pins']})
        return None
    value['pins'] = c['pins']
    k.write(out/(name+'.json'), value)
    return value


GATE_RECORD = 'catchup-gate.json'


def gate_before_access(d, c, objects, client):
    """The catch-up gate as its own step, before the access witness (attach.py): the witness and everything after it
    run on caught-up roles. Writes D/catchup-gate.json(l); the load stage reuses that record as its warm-up."""
    value = c.get('workload', {}).get('catchupGate')
    if value is None:
        return {'verdict': 'NOT_SELECTED'}
    return wait_for_catchup(d, d, c, objects, client, value, name='catchup-gate', reuse=False)


def wait_for_catchup(d, out, c, objects, client, value, name='catchup', reuse=True):
    """Viewer priming and load wait for the evaluator catch-up after restore (catchup_gate.py); the gate's
    duration is warm-up, recorded apart. Not caught up by the deadline: the stage is UNMEASURED. When the attach
    step already gated before the access witness (D/catchup-gate.json CAUGHT_UP), that record is the warm-up."""
    prior = d / GATE_RECORD
    if reuse and prior.is_file():
        record = json.loads(prior.read_text())
        if record.get('verdict') == 'CAUGHT_UP':
            record = dict(record, gatedBefore='access')
            k.write(out / (name + '.json'), record)
            return record
    import catchup_gate
    s = catchup_gate.settings(value)
    fetch = catchup_fetch(d, c, objects, client, s)
    log = jsonl_log(out / (name + '.jsonl'))
    try:
        record = catchup_gate.wait(fetch, s, log=log)
    except catchup_gate.NotCaughtUp as error:
        k.write(out / (name + '.json'), error.record)
        raise k.Refused('K8S_CATCHUP_NOT_REACHED', 'UNMEASURED') from None
    k.write(out / (name + '.json'), record)
    return record


def catchup_fetch(d, c, objects, client, s):
    """One read-only snapshot of the catch-up gate's SQL (catchup_gate.query), bracketed by the namespace checks."""
    import catchup_gate, clinical_sql
    sql = catchup_gate.query(c['completion'], s['overdueGraceSeconds'])
    baseline = k.active_baseline(d)
    def fetch():
        pod, container = clinical_sql.observe(c, objects, client, baseline, continuity_verdict='UNMEASURED')
        return k.postgres_read(client, pod, container, 'SET LOCAL statement_timeout=60000;\n' + sql, timeout=90)
    return fetch


def jsonl_log(path):
    def log(sample):
        with path.open('a') as f:
            f.write(json.dumps(sample) + '\n')
    return log


BACKLOG_RECORD = 'catchup-backlog'


def start_backlog_sampler(d, out, c, objects, client, value, record):
    """After admission, the gate's snapshot keeps being read through load and drain (decision
    catchup-gate-short-confirmation). Recurring backlog is reported in OUT/catchup-backlog.json; never a stop."""
    import catchup_gate
    try:
        s = catchup_gate.settings(value)
        samples = (record or {}).get('samples') or []
        admitted = next((x for x in samples if x.get('readAtMs') == (record or {}).get('caughtUpAtMs')), None)
        return catchup_gate.Sampler(catchup_fetch(d, c, objects, client, s), s, admitted,
                                    log=jsonl_log(out / (BACKLOG_RECORD + '.jsonl'))).start()
    except Exception as error:
        k.write(out / (BACKLOG_RECORD + '.json'), {'verdict': 'UNMEASURED', 'role': 'reported field, not a stop',
                                                   'code': 'K8S_CATCHUP_BACKLOG_SAMPLER_UNAVAILABLE',
                                                   'errorType': type(error).__name__})
        return None


def finish_backlog_sampler(out, sampler):
    if sampler is None or (out / (BACKLOG_RECORD + '.json')).exists():
        return
    try:
        value = sampler.stop()
    except Exception as error:
        value = {'verdict': 'UNMEASURED', 'role': 'reported field, not a stop',
                 'code': 'K8S_CATCHUP_BACKLOG_UNMEASURED', 'errorType': type(error).__name__}
    k.write(out / (BACKLOG_RECORD + '.json'), value)


def capture_bookend(d, out, c, objects, client, name):
    """A load bookend: durable SQL rows for writer-driven evaluators (lazy tenant loading makes the
    inspection RPC refuse unloaded tenants), the inspection RPC otherwise."""
    import progress_sql
    if progress_sql.writer_driven(c):
        return sql_bookend(d, out, c, objects, client, name)
    return retained_progress(d, out, c, objects, client, name)


class OfflineLatency:
    """Stands where the live accepted-input observer stands; reads nothing during the run."""
    def __init__(self, runid, mode='offline-v1'):
        self.runid = runid
        self.mode = mode

    def start(self):
        pass

    def close(self):
        pass

    def finish(self, out, *, drain_end=None, storage=None):
        offline_latency_oracle(out, self.runid, self.mode)


def latency_observation(settings, c, *, load=True):
    """Commission, recovery and correctness tiers always use the live witnesses."""
    if not load or c.get('tier', 'discovery') != 'discovery':
        return 'polling-sql-v1'
    return settings.get('latencyObservation', 'offline-v1' if c.get('tier') == 'discovery' else 'polling-sql-v1')


def offline_latency_oracle(out, runid, mode='offline-v1'):
    """M3 after the run: no database read. The clock offset between the k6 driver and the viewer
    process is not measured here; the result says so (0 means same host or unmeasured)."""
    oracle = Path(__file__).resolve().parents[1] / 'm7-joined' / 'latency_oracle.py'
    k.write(out / 'latency-observation.json', {'version': 1, 'mode': mode, 'liveSqlObserver': False,
            'witnessSql': 'off' if mode == 'offline-v1' else 'on',
            'evaluatorCatchup': 'NOT_COLLECTED (polling observer retired for this profile)',
            'm3': 'm3-latency.json', 'm1m2': 'role Prometheus metrics (metrics snapshot)'})
    if not (out / 'viewer-frames.jsonl').is_file():
        k.write(out / 'm3-latency.json', {'version': 1, 'verdict': 'UNMEASURED', 'code': 'K8S_M3_FRAME_LEDGER_MISSING'})
        return
    with (out / 'm3-latency.json').open('x') as stream:
        result = subprocess.run([sys.executable, '-I', '-B', str(oracle), '--k6', str(out), '--frames', str(out / 'viewer-frames.jsonl'),
                                 '--run', runid, '--rows', str(out / 'm3-latency-rows.jsonl')],
                                stdout=stream, stderr=subprocess.PIPE, text=True, timeout=600)
    if result.returncode != 0:
        (out / 'm3-latency.json').unlink()
        k.write(out / 'm3-latency.json', {'version': 1, 'verdict': 'UNMEASURED', 'code': 'K8S_M3_ORACLE_FAILED',
                                          'returncode': result.returncode})


def gate_mode(c):
    value = dict(c.get('outcomeGate') or {})
    value.setdefault('midpointStop', 'hard')
    value.setdefault('catchup', True)
    k.need(set(value) <= {'midpointStop', 'deadlineMs', 'catchup'} and value['midpointStop'] in ('hard', 'never')
           and value['catchup'] is True, 'OUTCOME_GATE_CONFIGURATION')
    return value


def gate_config(c):
    mode = gate_mode(c)
    return {'deadlineMs':mode['deadlineMs']} if 'deadlineMs' in mode else None



def stop_process(process):
    if process is not None and process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=2)


def stop_evidence(d, out, c, objects, client, namespace_uid):
    """Early stop: retain raw final progress, then storage counts, before decoding."""
    receipt = {'version':1, 'scope':'raw-first capture after an early load stop; each step best effort and recorded'}
    if not (out/'progress-after.private.jsonl').exists():
        raw = out/'progress-stop.private.jsonl'
        try:
            import progress_sql
            if progress_sql.writer_driven(c):
                k.need(sql_bookend(d, out, c, objects, client, 'progress-stop') is not None, 'PROGRESS_SQL_UNMEASURED', 'UNMEASURED')
            else:
                k.write(out/'progress-stop.json', progress(d, c, objects, client, raw_output=raw))
            receipt['progress'] = {'verdict':'DECODED'}
        except Exception as error:
            receipt['progress'] = progress_refusal(error)
        receipt['progressRetained'] = raw.is_file()
    else:
        receipt['progress'] = 'TERMINAL_CAPTURE_PRESENT'
    if (out/'runid').is_file() and not (out/'storage-readback.json').exists():
        capture_storage(d, out, c, objects, client, (out/'runid').read_text().strip(), namespace_uid)
    receipt['storage'] = k.document(out/'storage-readback.json').get('verdict') if (out/'storage-readback.json').is_file() else 'NOT_CAPTURED'
    k.write(out/'stop-evidence.json', receipt)
    return receipt


ACCESS_STEPS = 'access-steps.jsonl'


def access_steps(d):
    """Summary of D/access-steps.jsonl: steps completed, the step started but not ended (where a kill found it)."""
    rows = []
    try:
        for line in (d / ACCESS_STEPS).read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        return {'completed': 0, 'open': None, 'file': None}
    ended = [r for r in rows if r.get('phase') == 'end']
    started = {}
    for r in rows:
        key = (r.get('step'), r.get('tenantIndex'))
        if r.get('phase') == 'start':
            started[key] = r
        elif r.get('phase') == 'end':
            started.pop(key, None)
    last = list(started.values())[-1] if started else None
    return {'completed': len(ended), 'file': ACCESS_STEPS,
            'open': {'step': last['step'], 'tenantIndex': last.get('tenantIndex'), 'at': last.get('at')} if last else None,
            'lastEnded': {k: ended[-1].get(k) for k in ('step', 'tenantIndex', 'outcome', 'ms')} if ended else None}


def access(d, c, objects, client):
    k.need(not (d / 'access.json').exists() and not (d / 'access-failure.json').exists(),
           'ACCESS_OUTPUT_EXISTS')
    try:
        phase = 'verified-roster'
        tenants = roster(c)
        baseline = k.active_baseline(d)
        phase = 'before-observe'
        k.observe(c, objects, client, baseline)
        phase = 'native-actor-readback'
        actor(c)
        phase = 'node-witness'
        # Per-step timings land in D/access-steps.jsonl as the witness runs (access.cjs K8S_ACCESS_STEPS), so a kill
        # at the 60 s bound still leaves what completed and the step it was in.
        raw = finite(c, [c['driver']['node'], k.HERE / 'access.cjs', c['tenantsFile'],
                        c['baseUrl'], c['driver']['dependencies']],
                     env={**environment(c, d), 'K8S_ACCESS_STEPS': str(d / ACCESS_STEPS)}, seconds=60)
        phase = 'witness-document'
        value = json.loads(raw)
        k.need(isinstance(value, dict), 'ACCESS_REPORT_INVALID', 'UNMEASURED')
        phase = 'after-observe'
        k.observe(c, objects, client, baseline)
        phase = 'witness-roster'
        k.need(value.get('tenantRosterSize') == len(tenants) and
               value.get('witnessTenants') == [tenants[0]['id'], tenants[-1]['id']],
               'ACCESS_WITNESS_ROSTER_CHANGED')
        value.update(pins=c['pins'], namespaceUid=baseline['namespace']['uid'], context=c['context'])
        phase = 'publish'
        k.write(d / 'access.json', value)
        return value
    except Exception as error:
        try:
            k.write(d / 'access-failure.json', {'phase': phase, **k.failure_evidence(error), 'steps': access_steps(d)})
        except OSError:
            pass
        raise


def policy_assess(observations):
    k.need(isinstance(observations,list) and len(observations)==3,'POLICY_OBSERVATION_UNMEASURED','UNMEASURED')
    k.need(observations[0].get('outcome')==observations[2].get('outcome')=='connected','POLICY_POSITIVE_CONTROL_UNMEASURED','UNMEASURED')
    k.need(observations[1].get('outcome')!='connected','OPERATOR_PLANE_EXPOSED')
    return {'verdict':'PASS','scope':'private admin TCP allowed/refused/allowed control on unchanged endpoints; no private admin API mutation'}


def policy(d, c, objects, client):
    k.need(not (d/'policy.json').exists(),'POLICY_OUTPUT_EXISTS')
    initial=k.active_baseline(d)
    before=k.observe(c,objects,client,initial)
    primer=[p for p in before['pods'].values() if p['workload']=='Job/primer' and p['containers'].get('done',{}).get('ready')]
    k.need(len(primer)==1,'POLICY_PRIMER_WAITING_REQUIRED','UNMEASURED')
    denied_pod,denied_container=k.role_pods(c,before,'api')[0]  # any api Pod is a denied source
    targets=[(primer[0]['name'],'done'),(denied_pod,denied_container),(primer[0]['name'],'done')]
    script="const net=require('node:net');let done=false;const finish=outcome=>{if(done)return;done=true;socket.destroy();console.log(JSON.stringify({outcome}));};const socket=net.connect({host:'admin',port:1342});socket.setTimeout(2000);socket.once('connect',()=>finish('connected'));socket.once('timeout',()=>finish('timeout'));socket.once('error',()=>finish('error'));"
    samples=[]
    for pod,container in targets:
        raw=client.call(['exec',pod,'-c',container,'--','node','-e',script],read=False)
        try:sample=json.loads(raw)
        except ValueError:raise k.Refused('K8S_POLICY_OBSERVATION_UNMEASURED','UNMEASURED')
        k.need(set(sample)=={'outcome'} and sample['outcome'] in ('connected','timeout','error'),'POLICY_OBSERVATION_UNMEASURED','UNMEASURED')
        samples.append({**sample,'podUid':before['pods'][pod]['uid'],'containerId':before['pods'][pod]['containers'][container]['containerID']})
    k.observe(c,objects,client,initial)
    result={**policy_assess(samples),'pins':c['pins'],'context':c['context'],'namespaceUid':initial['namespace']['uid'],'observations':samples,
            'adminServiceUid':before['objects'].get('Service/admin',{}).get('uid'),'capacityAcceptance':'NOT_GRANTED'}
    k.need(result['adminServiceUid'],'POLICY_TARGET_UNMEASURED','UNMEASURED')
    k.write(d/'policy.json',result)
    return result


def probe_drain(path):
    """The probe's own drain end ({lastAcceptedMs, endMs}), or {} when it left none."""
    try:
        value = json.loads(path.read_bytes()).get('drain')
    except (OSError, ValueError, AttributeError):
        return {}
    return {key: value[key] for key in ('lastAcceptedMs', 'endMs') if isinstance(value, dict) and type(value.get(key)) is int}


def ordinary_load_window(c, log, started, ended):
    from demand_recovery import active_marker
    marker = active_marker(log)
    k.need(marker is not None and started <= marker / 1000 < ended,
           'SCENARIO_DEMAND_UNMEASURED', 'UNMEASURED')
    # Existing first-ordinary-request witness plus configured scenario duration;
    # never count JWT setup or graceful final drain as concurrent demand.
    return marker / 1000, min(ended, marker / 1000 + c['workload']['loadSeconds'])


def stage_runid(c, name):
    point = c.get('workload', {}).get('pointId')
    k.need(point is None or isinstance(point, str) and 1 <= len(point) <= 31 and k.NAME.fullmatch(point), 'WORKLOAD_POINT_ID')
    value = c['runId'] + ('-' + point if point else '') + '-' + name
    k.need(len(value) <= 100, 'RUN_MARKER')
    return value


def execute(d, c, objects, client, load=False, recovery=False):
    name = 'load' if load else 'recovery' if recovery else 'commission'
    out = d / name
    k.need(not out.exists(), 'STAGE_OUTPUT_EXISTS')
    if load:
        k.need('k6' in c['driver'] and 'k6Sha256' in c['driver'],'LOAD_INPUTS_REQUIRED','UNMEASURED')
    gate_mode(c)
    ordinary_count = workload_runtime.driver_count(c, k.need)
    settings = workload_runtime.validate(c['workload'], k.need, ordinary_count)
    env = workload_runtime.environment(settings, environment(c, d), k.need)
    completion(c)
    tenants = roster(c)
    k.need(load or len(tenants) == 2, 'TINY_TWO_TENANTS')
    if recovery:
        k.need(k.document(d / 'restart.json').get('status') == 'OBSERVED', 'RESTART_FIRST')
    baseline = k.active_baseline(d)
    before = k.observe(c, objects, client, baseline, measure_actors=load and c.get('nativeLoad') is not None)
    readback = actor(c)
    if c.get('nativeLoad') is not None:
        readback['localScope'] = 'workstation controller/probe/observer only; Kubernetes load Pod resources and runtime custody are separate'
        readback['declaredLoadPod'] = {key:c['nativeLoad'][key] for key in
                                      ('nodeName','image','resources','exporterResources') if key in c['nativeLoad']}
    out.mkdir(mode=0o700)
    k.write(out / 'before.json', before)
    k.write(out / 'driver.json', readback)
    backlog = None
    cohort_plan = cohort_sites = None
    if load and settings.get('cohortMove'):
        # The migrating cohort (cohort_move.py): its sites ride the connector lab's synthetic upstream.
        k.need(c.get('connectors'), 'COHORT_MOVE_NEEDS_THE_CONNECTOR_UPSTREAM')
    if load and settings.get('catchupGate') is not None:
        admitted = wait_for_catchup(d, out, c, objects, client, settings["catchupGate"])
        backlog = start_backlog_sampler(d, out, c, objects, client, settings["catchupGate"], admitted)
    if load and c.get('connectors'):
        # vcpool connector tenants (connectors/stage.py): entered before the probe, scored at the end.
        sys.path.insert(0, str(k.HERE / 'connectors'))
        import stage as connector_stage
        inventory = json.loads((d / 'inventory.json').read_text())
        placement = dict(inventory.get('placement') or {}, imagePullSecrets=inventory.get('imagePullSecrets') or [])
        pod, container = k.selected_pod(c, k.active_baseline(d), 'postgres')
        if settings.get('cohortMove'):
            # Admin's cohort Secret (roots and legacy environments) before the upstream serves the cohort's sites.
            import cohort_move
            cohort_plan, cohort_sites = cohort_move.start(client.call, c, out, settings['cohortMove'], c['connectors']['image'], placement, None)
        connector_stage.start(client.call, c, tenants, out, placement=placement,
                              read_sql=lambda query: k.postgres_read(client, pod, container, query, timeout=120),
                              cohort_sites=cohort_sites)
    capture_bookend(d, out, c, objects, client, 'progress-before')
    runid = stage_runid(c, name)
    (out / 'runid').write_text(runid)
    node = c['driver']['node']
    viewer_workload = k.viewer_plan.stage_cadence(settings, load)
    probe_roster = c['tenantsFile']
    rows = tenants
    if load and (workload_runtime.partial_looping(c) or c.get('connectors')):
        # The probe roster excludes the vcpool connector group (and, for partial looping, every tenant
        # outside the ordinary prefix); the delivery check reads the same roster.
        probe_roster = str(out / 'probe-tenants.private.json')
        rows = workload_runtime.viewer_roster(c, tenants, k.need)
        k.write(probe_roster, workload_runtime.check_probe_roster(c, rows, tenants, k.need))
    argv = [node, str(d / 'probe.cjs'), '--base', c['baseUrl'], '--tenants', probe_roster, '--runid', runid,
            '--per', '2', '--clients', str(settings['logicalPollingClients']), *k.viewer_plan.setup_args(viewer_workload), '--window', str(settings['loadSeconds']),
            '--probeEvery', str(settings['probeEveryMs'] if load else 1000),
            *(['--probeTenants', str(settings['probeTenants'])] if load and 'probeTenants' in settings else []),
            '--restart', '0', '--evalTimeout', '120',
            '--out', str(out / 'probe.json'), '--signal', str(out / '.window')]
    import plannable
    role = c['roles']['realtime']
    rendered = objects.get(role['workload'], {})
    containers = rendered.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [])
    realtime = next((container for container in containers if container['name'] == role['container']), {})
    count = next((var.get('value') for var in realtime.get('env', []) if var['name'] == 'NS_SLICE_COUNT'), None)
    if count is not None:
        members = int(count)
        owners = out / 'viewer-owners.json'
        k.write(owners, {'rule': 'sha256-range-v1', 'members': members,
                         'byTenant': {row['id']: plannable.bucket(row['id'], members) for row in rows}})
        argv += ['--viewerOwners', str(owners)]
    setup = settings.get('setupSeconds', 310)
    if not load:
        argv += ['--maxWrites', '2']
    mode = latency_observation(settings, c, load=load)
    offline_latency = mode != 'polling-sql-v1'
    import progress_sql, write_outcomes
    identity_run = load and progress_sql.writer_driven(c) and offline_latency
    def capture_identities(since=None):
        try:
            write_outcomes.snapshot(d, out, c, objects, client, runid, since=since)
        except Exception as error:
            stage = 'baseline' if since is None else 'readback'
            k.write(out/('write-'+stage+'-failure.json'), k.failure_evidence(error))
    if identity_run:
        capture_identities()
    if offline_latency:
        argv += [*(['--httpFollowerEvery', str(settings['httpFollowerEveryMs'])] if 'httpFollowerEveryMs' in settings else []),
                 '--frameLedger', str(out / 'viewer-frames.jsonl'), '--viewerDrainUntil', str(out / '.restart'),
                 '--drainAfterAcceptMs', str(1000 * workload_runtime.DRAIN_AFTER_ACCEPT_SECONDS),
                 '--witnessSql', 'off' if mode == 'offline-v1' else 'on']
    started = time.time()
    process = None
    load_started = load_ended = load_process_started = load_process_ended = None
    drain_end = None
    midpoint = None
    cancel = threading.Event()
    midpoint_failure = []
    restarter = None
    loss_thread = None
    cohort_actor = None
    wal = statements = None
    def capture_midpoint():
        while not cancel.wait(.1):
            if (out / '.window').exists():
                break
        if cancel.wait(settings['loadSeconds'] / 2 if load else .5):
            return
        retained_progress(d, out, c, objects, client, 'progress-midpoint')
    observer = catchup.observer(d, c, objects, client, runid, [row['id'] for row in tenants]) if load and not offline_latency else \
        OfflineLatency(runid, mode) if load else None
    log = (out / 'probe.log').open('xb')
    try:
        if observer is not None:
            observer.start()
        bound = k.deadline(c)
        process = subprocess.Popen(['/usr/bin/timeout', '--signal=TERM', '--kill-after=3s', str(bound) + 's', *argv],
                                   stdout=log, stderr=log, env=env, start_new_session=True)
        midpoint = threading.Thread(target=capture_midpoint, daemon=True)
        midpoint.start()
        if load:
            # WAL over the window, a K receipt signal (wal_lsn.py): LSN reads while the load runs.
            import wal_lsn
            wal = wal_lsn.Sampler(lambda query: k.sql(d, c, objects, query, client), out).start()
            # pg_stat_statements snapshots, started here (before the window) so statement_window can bracket its start.
            # Read as the local superuser (every role's statements and text; no grant) in database `postgres`, where the
            # deploy's labMetrics hook creates the extension (never in the application database).
            import statement_sampler
            statements = statement_sampler.Sampler(lambda query: k.sql(d, c, objects, query, client, database='postgres'), out).start()
            work_until = k.timestamp(c['deadlines']['workUntil'])
            priming_began = time.monotonic()
            while not (out / '.window').exists():
                import stage_bounds
                stage_bounds.priming_breached(os.environ, priming_began, process.poll() is None, str(out / 'viewer-prime.json'))
                k.need(process.poll() is None and time.time() < work_until, 'PROBE_NOT_PRIMED', 'UNMEASURED')
                time.sleep(.2)
            # A native k6 already in an operator-owned finite resource scope.
            # No Docker network/volume assumption or new driver Pod is introduced.
            env.update(BASE_URL=c['baseUrl'], TENANTS_FILE=c['tenantsFile'], RUN_ID=runid, RUN_START=str(int(time.time() * 1000)),
                       DURATION=str(settings['loadSeconds']), ACCEL='1', HOT_FACTOR=str(settings.get('hotFactor', 1)),
                       SHAPES='w_sgv,w_devicestatus,w_treatments_v3,r_sgv,r_devicestatus,r_treatments,r_status')
            if 'setupSeconds' in settings:
                prime_until = min(time.time() + setup, work_until)
                setup = min(setup, int(k.deadline(c)))
                k.need(setup > 0, 'SETUP_WINDOW_EXHAUSTED', 'UNMEASURED')
                k.write(out/'setup-window.json', {'configuredSeconds': settings['setupSeconds'],
                        'remainingSecondsAtDriverLaunch': setup, 'setupUntilUnixMs': int(prime_until * 1000)})
            ordinary = ordinary_driver_inputs(c, tenants, out, env)
            # Each tenant's JWT is exchanged here, before k6 starts; k6 loads the file once and renews each
            # JWT before its exp (workload.js jwtOf), so a window past the 8 h token lifetime stays ordinary load.
            import jwt_tenants
            jwt_covers = int(time.time()) + settings['loadSeconds'] + workload_runtime.drain_bound_seconds() + 600
            ordinary = jwt_tenants.attach(ordinary, c['baseUrl'], settings.get('jwtSetupConcurrency', 1),
                                         deadline=min(time.time()+setup, work_until), covers_until=jwt_covers, renews=True)
            k.write(out/'jwt-lifetime.json', jwt_tenants.lifetime(ordinary, jwt_covers, renews=True))
            if settings.get('driverShape') in ('looping-v1', 'looping-v2'):
                # The seed's own roles (looping_history.roles over the provisioned roster in host order; v2 the same).
                import looping_driver
                import populated_history
                k.need(c.get('history', {}).get('mode') in populated_history.LOOPING_MODES, 'DRIVER_SHAPE_REQUIRES_LOOPING_FIXTURE')
                ordinary = looping_driver.annotate(c['history'], tenants, ordinary)
            env['TENANTS_FILE'] = str(jwt_tenants.write(out / 'k6-tenants.private.json', ordinary))
            load_process_started = time.time()
            if cohort_plan is not None:
                import cohort_move
                cohort_actor = cohort_move.Actor(client.call, cohort_plan, c['namespace'], c['connectors']['image'],
                                                 {c['ownerLabel']: c['runId']}, out, placement).start(load_process_started)
            if settings.get('rollingRestart'):
                import rolling_restart
                def settle():
                    initial = k.document(d / 'observation.initial.json')
                    after = k.observe(c, objects, client, initial, measure_actors=c.get('nativeLoad') is not None)
                    k.write(d / 'restart.json', {'role': 'rolling-restart', 'status': 'OBSERVED', 'before': initial, 'after': after,
                                                 'startedAt': time.time(), 'endedAt': time.time(), 'persistentRecovery': 'NOT_EXERCISED'})
                restarter = rolling_restart.start(settings['rollingRestart'], client, out, cancel, settle)
            if settings.get('nodeLoss'):
                # The standalone node-loss run (node_loss.py): arm at eventAtSeconds, follow the pods; the workstation acts.
                import node_loss
                def loss_settle():
                    initial = k.document(d / 'observation.initial.json')
                    after = k.observe(c, objects, client, initial, measure_actors=c.get('nativeLoad') is not None)
                    k.write(d / 'restart.json', {'role': 'node-loss', 'status': 'OBSERVED', 'before': initial, 'after': after,
                                                 'startedAt': time.time(), 'endedAt': time.time(), 'persistentRecovery': 'NOT_EXERCISED'})
                loss_cancel = threading.Event()
                loss_thread = node_loss.start(settings['nodeLoss'], client, out, loss_cancel, begin=load_process_started,
                                              settle=loss_settle)
            if 'driverPlan' in settings:
                if c.get('nativeLoad') is not None:
                    import native_join
                    native_join.run(d,out,c,objects,client,ordinary,runid=runid,setup=setup,failures=midpoint_failure)
                    accounting = k.document(out/'driver-accounting.json')
                else:
                    accounting = configured_load(d, out, c, env, setup, ordinary)
                load_process_ended = time.time()
                phases = [s['phases'] for s in accounting['shards']]
                k.need(all('scheduleStartMs' in p and 'scheduleEndMs' in p for p in phases),
                       'SCENARIO_DEMAND_UNMEASURED', 'UNMEASURED')
                load_started = min(p['scheduleStartMs'] for p in phases) / 1000
                load_ended = min(load_process_ended, max(p['scheduleEndMs'] for p in phases) / 1000)
            else:
                native_k6(c, out, d / 'workload.js', env=env,
                          seconds=settings['loadSeconds'] + setup + 5, failures=midpoint_failure)
                load_process_ended = time.time()
                load_started, load_ended = ordinary_load_window(c, out / 'k6.log', load_process_started, load_process_ended)
            # Drain (decision drain-ends-on-condition): it ends DRAIN_AFTER_ACCEPT_SECONDS after the last accepted
            # write. Every ordinary-driver write was answered before the driver returned (now). `.restart` stops
            # the probe's writes; the probe extends its own end past any probe write accepted after this.
            drain_started_ms = int(1000 * time.time())
            drain_end_ms = drain_started_ms + 1000 * workload_runtime.DRAIN_AFTER_ACCEPT_SECONDS
            k.write(out / '.restart', drain_end_ms)
        if load:
            try:
                # The probe ends itself (its last accepted write + the drain); only the case deadline bounds the wait.
                wait_observed(process, k.deadline(c), midpoint_failure)
            except subprocess.TimeoutExpired:
                stop_process(process)
                k.write(out/'probe-exit.json', {'verdict':'UNMEASURED', 'code':'K8S_PROBE_DRAIN_DEADLINE',
                                                'returncode':process.returncode})
            reported = probe_drain(out / 'probe.json')
            if loss_thread is not None:
                # The load has ended: stop following pods and write the final record before the evidence closes.
                loss_cancel.set()
                loss_thread.join(timeout=30)
            if restarter is not None:
                restarter.join(timeout=60)
                try:
                    window = json.loads((out / 'probe.json').read_bytes()).get('window')
                except (OSError, ValueError):
                    window = None
                import rolling_restart
                rolling_restart.finish(out, window)
            drain_end_ms = max(drain_end_ms, reported.get('endMs', 0))
            # Observers and the stored-write reconciliation close at the probe's drain end, on the monotonic clock.
            drain_end = time.monotonic() + (drain_end_ms / 1000 - time.time())
            k.write(out / 'drain.json', {'rule': 'last accepted write + %d s' % workload_runtime.DRAIN_AFTER_ACCEPT_SECONDS,
                    'perWriteClinicalDeadlineSeconds': workload_runtime.CLINICAL_DEADLINE_SECONDS,
                    'marginSeconds': workload_runtime.DRAIN_MARGIN_SECONDS, 'deadlineFrom': 'HTTP acceptance',
                    'startedAtMs': drain_started_ms, 'lastProbeAcceptedAtMs': reported.get('lastAcceptedMs'),
                    'endAtMs': drain_end_ms, 'seconds': round((drain_end_ms - drain_started_ms) / 1000, 3),
                    'scope': 'ordinary-driver writes answered before the drain started; probe writes from the probe'})
        else:
            wait_observed(process, k.deadline(c), midpoint_failure)
        if process.returncode != 0 and not (out/'probe-exit.json').exists():
            k.need(load, 'PROBE_FAILED', 'UNMEASURED')
            # Both processes have exited. Keep the failed probe's status while
            # the read-only collectors check their own custody and ledger.
            k.write(out/'probe-exit.json', {'verdict':'UNMEASURED', 'code':'K8S_PROBE_FAILED',
                                            'returncode':process.returncode})
        writers_ended = time.time()
        finish_backlog_sampler(out, backlog)
        if wal is not None:
            wal.stop()
        if statements is not None:
            statements.stop()
        if identity_run:
            capture_identities(stage_since_ms(out))
        if load:
            capture_storage(d, out, c, objects, client, runid, baseline['namespace']['uid'])
            try:
                findings = stored_writes(d, out, c, objects, client, runid)
            except Exception as error:
                # Independent clinical evidence survives a missing writer receipt or storage mismatch.
                findings = getattr(error, 'oracleFindings', None)
            observer.finish(out, drain_end=drain_end, storage=findings)
            if cohort_actor is not None:
                # The cohort Job ends on its own deadline; the drain waits for it no longer than the case allows.
                cohort_actor.finish(time.time() + max(0, min(k.deadline(c) - 300, cohort_plan['spec']['deadlineSeconds'])))
            if settings.get('catchupAlarms'):
                # C5(1) gate on the alarm subset (catchup_alarms.py): one read at drain end; judged in assess_stage.
                import catchup_alarms
                pg_pod, pg_container = k.selected_pod(c, k.active_baseline(d), 'postgres')
                catchup_alarms.record(out, c.get('catchupAlarms'), (c.get('freshCopy') or {}).get('receipt'),
                                      load_started * 1000 if isinstance(load_started, (int, float)) else None,
                                      lambda query: k.postgres_read(client, pg_pod, pg_container, query, timeout=120))
        midpoint.join(timeout=min(60, k.deadline(c)))
        if midpoint_failure:
            raise midpoint_failure[0]
        # A missing or refused midpoint is retained evidence (progress-midpoint-failure.json), not a stop.
        k.write(out / 'after.json', k.observe(c, objects, client, baseline, measure_actors=load and c.get('nativeLoad') is not None))
        k.write(out / 'window.json', {'startedAt': started, 'endedAt': writers_ended, 'loadStartedAt': load_started,
                                     'loadEndedAt': load_ended, 'loadProcessStartedAt': load_process_started,
                                     'loadProcessEndedAt': load_process_ended,
                                     'driverTransport': 'in-cluster-k6-service' if c.get('nativeLoad') is not None else 'workstation-native-k6',
                                     'loadProcessBoundary': 'Job invocation through bounded artifact custody; writer container times retained in native-load.json'
                                         if c.get('nativeLoad') is not None else 'local native process lifetime',
                                     'loadWindowBasis': 'first ordinary scenario request through configured duration capped at native exit; JWT setup and final drain excluded',
                                     'runId': runid, 'pins': c['pins'],
                                     'context': c['context'], 'namespaceUid': baseline['namespace']['uid']})
        terminal_progress(d, out, c, objects, client, runid, load, baseline['namespace']['uid'])
        if load and c.get('nativeLoad') is not None:
            import native_load
            return native_load.assess_join(d,out,c,objects,client)
        return assess_stage(d, out, c, objects, client)
    except Exception as error:
        k.write(out / 'failure.json', {'verdict': getattr(error, 'verdict', 'UNMEASURED'), 'code': str(error) if str(error) == 'EVALUATOR_SCOPE_UNSAFE' or str(error).startswith(('K8S_', 'M7_')) else 'K8S_STAGE_FAILED', 'capacityAcceptance': 'NOT_GRANTED'})
        if load and not (out / 'result.json').exists():
            cancel.set()
            stop_process(process)
            try:
                stop_evidence(d, out, c, objects, client, baseline['namespace']['uid'])
            except Exception as secondary:
                k.write(out / 'stop-evidence.json', {'version':1, 'code':'K8S_STOP_EVIDENCE_REFUSED',
                        'errorType':type(secondary).__name__})
        raise
    finally:
        cancel.set()
        if loss_thread is not None:
            loss_cancel.set()
        stop_process(process)
        finish_backlog_sampler(out, backlog)
        if wal is not None:
            wal.stop()
        if statements is not None:
            statements.stop()
        if observer is not None:
            observer.close()
        log.close()
        if load:
            metrics_snapshot(out, c, objects, client)
            if c.get('connectors') and (out / 'connectors.json').exists():
                import stage as connector_stage
                connector_stage.collect(client.call, c, out)


# One exec: ask the run's Prometheus (lab metrics component) for a TSDB snapshot, head included,
# and stream the snapshot directory out as tar. The archive is the retained metrics evidence;
# case_observer summarize reads its figures by PromQL from it after the namespace is gone.
SNAPSHOT_SCRIPT = ("set -e; n=$(wget -qO- --post-data= 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'"
                   " | sed -n 's/.*\"name\":\"\\([^\"]*\\)\".*/\\1/p'); test -n \"$n\"; cd /prometheus/snapshots/$n; tar -cf - .")


def metrics_snapshot(out, c, objects, client):
    """Best effort and never a stop: a missing snapshot leaves the metrics figures UNMEASURED."""
    if not any(obj.get('kind') == 'Deployment' and obj['metadata']['name'] == 'prometheus' for obj in objects.values()):
        return None
    target = out / 'metrics-tsdb.tar'
    receipt = {'version': 1, 'verdict': 'UNMEASURED', 'file': target.name, 'requestedAt': time.time()}
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            class Archive:
                # The exec's stdout goes straight to the archive file (kube_adapter Client.call rows=): a 24 h TSDB is
                # not held in memory, and its size is not capped by the 512 MiB in-memory bound it used to have.
                def run(self, argv, **kwargs):
                    result = subprocess.run(argv, **{**kwargs, 'stdout': stream})
                    return subprocess.CompletedProcess(argv, result.returncode, stdout=b'', stderr=result.stderr)
            raw = client.call(['exec', 'deploy/prometheus', '-c', 'prometheus', '--', 'sh', '-c', SNAPSHOT_SCRIPT],
                              read=False, timeout=120, cleanup=True, rows=Archive())
            if raw:   # a client that answers with the bytes instead of writing them
                stream.write(raw)
        size = target.stat().st_size
        k.need(size > 0, 'METRICS_SNAPSHOT_EMPTY', 'UNMEASURED')
        receipt.update(verdict='OBSERVED', bytes=size, sha256=k.digest(target), observedAt=time.time())
    except Exception as error:
        if target.is_file() and receipt['verdict'] != 'OBSERVED':
            target.unlink()   # a partial or empty archive is not evidence
        receipt.update(code=str(error) if isinstance(error, k.Refused) else 'K8S_METRICS_SNAPSHOT_UNMEASURED',
                       errorType=type(error).__name__)
    k.write(out / 'metrics-snapshot.json', receipt)
    return receipt


def terminal_progress(d, out, c, objects, client, runid, load, namespace_uid):
    import progress_sql
    if progress_sql.writer_driven(c):
        sql_bookend(d, out, c, objects, client, 'progress-after')
        return
    raw = out / 'progress-after.private.jsonl'
    try:
        k.write(out / 'progress-after.json', progress(d, c, objects, client, raw_output=raw))
    except (k.Refused, k.evaluator_progress.Refused) as error:
        evidence = {'verdict':error.verdict, 'code':str(error), 'responseRetained':raw.is_file(),
                    'namespaceUid':namespace_uid, 'pins':c['pins']}
        if diagnostic := getattr(error,'diagnostic',None):
            evidence['diagnostic'] = diagnostic  # Bounded, allowlisted row projection from round_view.
        if getattr(error, 'source_refusal', None):
            evidence['sourceRefusal'] = error.source_refusal
        k.write(out / 'progress-after-failure.json', evidence)  # a figure, never a stop


STORED_SINCE_MARGIN_SECONDS = 300


def stage_since_ms(out):
    """The earliest time a document of this stage can carry: the stage's first observation (before.json, written
    before the probe or the driver starts), less a margin for the probe's back-dated writes (60 s) and clock skew.
    None when the stage recorded no start, which reads every stored document as before."""
    before = out / 'before.json'
    if not before.is_file():
        return None
    at = k.document(before).get('observedAt')
    return int((at - STORED_SINCE_MARGIN_SECONDS) * 1000) if isinstance(at, (int, float)) else None


def capture_storage(d, out, c, objects, client, runid, namespace_uid):
    receipt = {'verdict':'UNMEASURED', 'runId':runid, 'namespaceUid':namespace_uid, 'pins':c['pins']}
    try:
        k.deadline(c)
        values = k.stored(d, c, objects, runid, client, since_ms=stage_since_ms(out))
        tenants = {row['id'] for row in roster(c)}
        k.need(set(values)<=tenants and all(set(rows)<={'entries','devicestatus','treatments','probe'} and
               all(type(n) is int and n>=0 for n in rows.values()) for rows in values.values()), 'STORAGE_ROSTER_CHANGED')
        counts = out / 'stored-counts.json'
        k.write(counts, values)
        receipt.update(verdict='OBSERVED', countsSha256=k.digest(counts))
    except Exception as error:
        code = str(error)
        receipt['code'] = code if isinstance(error,k.Refused) else 'K8S_STORAGE_OBSERVATION_UNMEASURED'
        receipt['observationFailure'] = k.failure_evidence(error)
    k.write(out / 'storage-readback.json', receipt)


def accepted_writes(out, c, values, metrics=None):
    tenants = roster(c)
    runid = (out / 'runid').read_text().strip()
    # Use the original count reducer, including missing ACK and uncertainty rules.
    ordinary = workload_runtime.ordinary_roster(c, tenants, k.need)
    if out.name in ('commission', 'recovery'):
        metrics = {'writes_ok': {'count': 0}, 'writes_uncertain': {'count': 0}}
        metrics.update({'writes_ok{kind:' + kind + '}': {'count': 0} for kind in ('entries', 'devicestatus', 'treatments')})
    else:
        k.need((out / 'k6-summary.json').is_file(), 'ACCEPTED_WRITE_UNMEASURED', 'UNMEASURED')
        if metrics is None:
            metrics = k.document(out / 'k6-summary.json').get('metrics', {})
    # discovery_counts requires the canonical private roster path. A private,
    # temporary view supplies this path without changing the runner's files.
    view = out / 'oracle-input'
    view.mkdir(mode=0o700, exist_ok=True)
    k.write(view / 'tenants.private.json', [{'id':row['id']} for row in
                                            workload_runtime.oracle_scope(c, tenants, values, out.name == 'load', k.need)])
    facade = SimpleNamespace(document=k.document, write=k.write, stored=lambda *_: values)
    counts, known = k.discovery_counts.observe(facade, view, out, runid, metrics,
                                               ordinary_ids=[row['id'] for row in ordinary],
                                               probe_ordinary_only=out.name == 'load' and workload_runtime.partial_looping(c),
                                               probe_ledger=c.get('workload', {}).get('probeLedger'))
    k.need(known, 'ACCEPTED_WRITE_UNMEASURED', 'UNMEASURED')
    import rolling_restart
    rolling_restart.segment_signals(out)
    # Uncertain writes (a 5xx that does not say whether the row committed) are resolved by the in-cluster readback
    # (write-outcomes.jsonl): the gate then measures stored writes. It stays UNMEASURED for rows the readback cannot resolve.
    import write_outcomes
    seen = write_outcomes.readback_resolution(out)
    resolved = seen is not None and seen['unresolved'] == 0 and seen['acceptedAbsent'] == 0
    ordinary_resolved = resolved and seen['uncertain']['ordinary'] == counts.get('uncertain')
    extra = seen['uncertainPresent']['ordinary'] if ordinary_resolved else 0
    k.need((counts.get('uncertain') == 0 or rolling_restart.window_clean(out) or ordinary_resolved) and counts.get('accepted') + extra == counts.get('stored'),
           'WORKLOAD_WRITE_UNCERTAIN', 'UNMEASURED')
    ledger = k.document(out / 'probe-accounting.json')
    probe_rows = ledger['byTenant'].values()
    probe_clear = all(r['uncertain'] == r['refused'] == r['pending'] == 0 for r in probe_rows)
    probe_resolved = resolved and all(r['pending'] == 0 for r in probe_rows) and seen['uncertain']['probe'] == sum(r['uncertain'] for r in probe_rows)
    k.need(sum(r['accepted'] for r in probe_rows) > 0 and (probe_clear or probe_resolved), 'ACCEPTED_WRITE_UNMEASURED', 'UNMEASURED')
    return counts


def load_checks(out, c=None):
    """Join the original M7 HTTP reducer and the configured driver's per-operation figures."""
    import http_accounting
    k.need((out/'k6-summary.json').is_file(), 'LOAD_HTTP_MISSING', 'UNMEASURED')
    metrics = k.document(out / 'k6-summary.json').get('metrics', {})
    http = http_accounting.assess(metrics)
    value = {'http': http}
    k.write(out / 'load-functional.json', value)
    if c and 'driverPlan' in c.get('workload', {}):
        import driver_accounting as driver
        measured = driver.retain(out.parent, workload_runtime.driver_manifest(c))
        value['configuredDriver'] = measured
        k.write(out / 'load-functional.json', value)
    k.need(all(type(row['attempts']) is int and row['attempts'] > 0 for row in http['shapes'].values()),
           'SCENARIO_SHAPE_UNMEASURED', 'UNMEASURED')
    # HTTP status counts are a reported signal (C5(2): 5xx), never a gate (C5(1)); an accepted write that is not stored or
    # is uncertain fails through write_outcomes. A rolling-restart segment (rolling_restart.py) splits the 5xx into the
    # window and the segment.
    import rolling_restart
    rolling_restart.segment_signals(out)
    value['httpSignal'] = {'verdict': http['httpVerdict'], 'windowClean': rolling_restart.window_clean(out),
                           'shapes': {name: row['httpVerdict'] for name, row in http['shapes'].items()}, 'gate': False}
    k.write(out / 'load-functional.json', value)
    return value


def assess_progress(out, c, ids):
    import progress_sql
    if progress_sql.writer_driven(c):
        for name in ('progress-before', 'progress-after'):
            k.need((out / (name + '.json')).is_file(), 'EVALUATOR_PROGRESS_BOOKENDS', 'UNMEASURED')
        midpoint = k.document(out / 'progress-midpoint.json') if (out / 'progress-midpoint.json').is_file() else None
        return progress_sql.assess(k.document(out / 'progress-before.json'), k.document(out / 'progress-after.json'),
                                   ids, midpoint)
    names = [name for name in ('progress-before', 'progress-midpoint', 'progress-after') if (out / (name + '.json')).is_file()]
    k.need(names and names[0] == 'progress-before' and names[-1] == 'progress-after', 'EVALUATOR_PROGRESS_BOOKENDS', 'UNMEASURED')
    rounds = [k.document(out / (name + '.json')) for name in names]
    # Keep existing progress assessment separate from durable clinical proof.
    selected=c.get('workload',{}).get('evaluatorProgressBudget')
    policy=k.evaluator_progress.capture_policy(selected)
    k.need(all(row.get('capturePolicy')==(policy if selected is not None else None) for row in rounds),
           'EVALUATOR_PROGRESS_BUDGET_CHANGED')
    # A midpoint is a signal: when only its signal was retained, the strict
    # counter/foreign/reset/work checks run over the two bookends.
    strict = rounds if len(rounds) == 3 else [rounds[0], rounds[-1], rounds[-1]]
    progress = k.evaluator_progress.assess(strict, ids, 'load', policy=policy, demand_driven=True,
                                           failure_policy=k.evaluator_progress.OUTCOME_FAILURE_POLICY)
    progress.update(counterStability='PASS', observedRounds=len(rounds),
                    queries=sum(row['queries'] for row in rounds),
                    responseBytes=sum(row['bytes'] for row in rounds),
                    collectorWallSeconds=sum(row['wallSeconds'] for row in rounds))
    return progress


def stored_writes(d, out, c, objects, client, runid):
    receipt = out / 'storage-readback.json'
    if receipt.is_file():
        readback = k.document(receipt)
        k.need(readback.get('pins') == c['pins'] and readback.get('runId') == runid and
               readback.get('namespaceUid') == k.active_baseline(d)['namespace']['uid'], 'STORAGE_READBACK_CHANGED')
        if readback['verdict'] != 'OBSERVED':
            raise k.Refused(readback['code'], readback.get('observationFailure', {}).get('verdict', readback['verdict']))
        k.need(k.digest(out/'stored-counts.json') == readback.get('countsSha256'), 'STORAGE_READBACK_CHANGED')
        values = k.document(out/'stored-counts.json')
    else:
        values = k.stored(d, c, objects, runid, client, since_ms=stage_since_ms(out))
        k.write(out/'stored-counts.json', values)
    native = out/'native-load.json'
    if native.is_file() and k.document(native).get('writerContinuity') == 'UNMEASURED':
        raise k.Refused('K8S_WRITE_ACKNOWLEDGEMENTS_INCOMPLETE', 'UNMEASURED')
    return accepted_writes(out, c, values)


def assess_stage(d, out, c, objects, client):
    import outcome_gate
    completion(c)
    tenants = roster(c)
    ids = [r['id'] for r in tenants]
    runid = (out / 'runid').read_text().strip()
    errors = []
    clinical_detail = {}

    def measure(collect):
        # Each assessment owns its inputs. Keep its original refusal for the
        # command exit, after publishing all independent observations.
        try:
            return collect()
        except Exception as error:
            errors.append(error)
            evidence = k.failure_evidence(error)
            return {**(getattr(error, 'oracleFindings', {}) or {}), **evidence}

    def clinical():
        k.need((out/'probe.json').is_file(), 'CLINICAL_UNMEASURED', 'UNMEASURED')
        probe = k.probe_document(out/'probe.json')
        # Timings only; the single assessor (assessor.py) judges the clinical property.
        return {'clinicalTiming': (probe.get('completedOutput') or {}).get('clinicalTiming', 'UNMEASURED')}

    def delivery():
        k.need(all((out/name).is_file() for name in ('fanout.json', 'probe.json')),
               'CLIENT_FRAME_UNMEASURED', 'UNMEASURED')
        probe = k.probe_document(out/'probe.json')
        k.need('window' in probe, 'CLIENT_FRAME_UNMEASURED', 'UNMEASURED')
        by_tenant = k.document(out/'fanout.json')['probeWrites']['byTenant']
        try:
            viewers = workload_runtime.viewer_roster(c, tenants, k.need) if out.name == 'load' else tenants
            frames = k.viewer_plan.check({'tenants': len(viewers), 'cadence': c['workload']}, viewers, probe, by_tenant)
        except RuntimeError as error:
            raise k.Refused(str(error), 'FAIL') from error
        k.need(frames['verdict'] == 'PASS' or c['workload']['logicalPollingClients'] == 0 and
               frames['verdict'] == 'NOT_EXERCISED', 'CLIENT_FRAME_UNMEASURED', 'UNMEASURED')
        return frames

    def gate():
        outcome = outcome_gate.judge_kubernetes_load(out, ids, config=gate_config(c),
                                                     attribution={'pins':c['pins'], 'runId':runid})
        k.write(out/'outcome-gate.json', outcome)  # reported, never a stop condition
        return {'verdict': outcome['verdict'], 'instrument': outcome['instrument'],
                'components': {name: {'verdict': row['verdict'], 'codes': row.get('codes', [])}
                               for name, row in outcome['components'].items()}}

    for name in ('probe-exit.json', 'progress-after-failure.json'):
        if (out/name).is_file():
            prior = k.document(out/name)
            errors.append(k.Refused(prior['code'], prior['verdict']))
    import progress_sql
    outcomes = None
    if out.name == 'load' and progress_sql.writer_driven(c) and latency_observation(c.get('workload',{}), c) != 'polling-sql-v1':
        # The write ledger first: stored_writes and load_checks split a rolling restart's uncertain writes and 5xx into the
        # window and the segment (rolling_restart.window_clean), and that split needs write-outcomes.jsonl to exist.
        import write_outcomes
        held = len(errors)
        outcomes = measure(lambda: write_outcomes.score(out, out/'write-outcomes.jsonl'))
        deferred, errors[held:] = errors[held:], []
    summary = {'version': 1, 'runId': runid, 'pins': c['pins'], 'storedWrites': measure(lambda: stored_writes(d, out, c, objects, client, runid)),
               'clinical': measure(clinical), 'frames': measure(delivery),
               'evaluatorProgress': measure(lambda: assess_progress(out, c, ids)), 'outcomeGate': measure(gate),
               'httpLatencyAllShards': measure(lambda: outcome_gate.http_latency(out)) if out.name == 'load' else 'NOT_SELECTED',
               'loadFunctionalChecks': measure(lambda: load_checks(out, c)) if out.name == 'load' else 'NOT_SELECTED',
               'authority': 'UNMEASURED until access.json', 'performance': 'signals only; no promotion threshold',
               'capacityAcceptance': 'NOT_GRANTED'}
    if outcomes is not None:
        summary['writeOutcomes'] = outcomes
        errors.extend(deferred)
        state = outcomes.get('verdict','UNMEASURED')
        if state != 'PASS':
            errors.append(k.Refused('K8S_WRITE_OUTCOMES_'+state, state))
    if out.name == 'load' and c.get('workload', {}).get('logicalPollingClients', 0) > 0:
        # C5(1) delivered stage (maintainer ruling 2026-11-30): the black-box probe's marks as its follower sockets
        # received them, on the probe's own clock (probe_latency.py). No stored frame and no database read.
        import probe_latency
        delivered = measure(lambda: probe_latency.score(out, runid))
        if 'rows' in delivered:
            with (out/'probe-latency-rows.jsonl').open('x') as stream:
                stream.writelines(json.dumps(row) + '\n' for row in delivered.pop('rows'))
        k.write(out/'probe-latency.json', delivered)
        summary['probeDelivered'] = delivered
        state = delivered.get('verdict', 'UNMEASURED')
        if state != 'PASS':
            errors.append(k.Refused('K8S_PROBE_DELIVERED_'+state, state))
    if out.name == 'load' and c.get('workload', {}).get('catchupAlarms'):
        # C5(1) (maintainer ruling 2026-12-01): the alarm subset's handoffs during the unprimed catch-up (catchup_alarms.py).
        import catchup_alarms
        alarms = k.document(out/catchup_alarms.RECORD) if (out/catchup_alarms.RECORD).is_file() else \
            {'verdict': 'UNMEASURED', 'reason': 'no ' + catchup_alarms.RECORD}
        summary['catchupAlarms'] = alarms
        refused = catchup_alarms.refusal(alarms)
        if refused:
            errors.append(k.Refused(*refused))
    summary['clinical'].update(clinical_detail)
    if out.name == 'load' and 'code' in summary['loadFunctionalChecks'] and (out/'load-functional.json').is_file():
        summary['loadFunctionalChecks'] = {**k.document(out/'load-functional.json'), **summary['loadFunctionalChecks']}
    refusal = next((error for error in errors if getattr(error, 'verdict', None) == 'FAIL'), next(iter(errors), None))
    summary['verdict'] = getattr(refusal, 'verdict', 'UNMEASURED') if refusal else 'OBSERVED'
    k.write(out/'result.json', summary)
    if refusal:
        raise refusal
    return summary


def assess(d, c, objects, client):
    result = {name: assess_stage(d, d / name, c, objects, client) for name in ('commission','recovery','load') if (d / name).is_dir()}
    k.need(result, 'AUTHORITY_UNMEASURED', 'UNMEASURED')
    access_result, policy_result = authority(d, c)
    value = {'version': 1, 'verdict': 'OBSERVED_COMMISSIONING', 'stages': result, 'authority': access_result,
             'privateAdminPolicy':policy_result,
             'restart': 'UNMEASURED until separate owned role restart and independent fixture continuity', 'persistentRecovery': 'UNMEASURED',
             'capacityAcceptance': 'NOT_GRANTED', 'pins': c['pins']}
    k.write(d / 'qualification.json', value)
    return value


def authority(d, c):
    access_file = d / 'access.json'
    k.need(access_file.is_file(), 'AUTHORITY_UNMEASURED', 'UNMEASURED')
    access_result = k.document(access_file)
    # UNMEASURED (socket not observable) continues with the signal recorded; only a
    # measured isolation or authorization failure refuses here.
    k.need(access_result.get('verdict') in ('PASS', 'UNMEASURED') and access_result.get('crossTenantChecks') == 2, 'AUTHORITY_REFUSED')
    k.need(access_result.get('context')==c['context'] and access_result.get('namespaceUid')==k.active_baseline(d)['namespace']['uid'],'AUTHORITY_SOURCE_CHANGED')
    if c.get('primerLocation') and not (d/'policy.json').is_file():
        return access_result, {'verdict':'UNMEASURED', 'scope':'private admin network path'}
    k.need((d/'policy.json').is_file(),'POLICY_UNMEASURED','UNMEASURED')
    policy_result=k.document(d/'policy.json')
    k.need(policy_result.get('context')==c['context'] and policy_result.get('namespaceUid')==k.active_baseline(d)['namespace']['uid'],'POLICY_SOURCE_CHANGED')
    policy_assess(policy_result.get('observations'))
    return access_result, policy_result


def restart(d, c, objects, client, role):
    k.need(not (d / 'restart.json').exists(), 'RESTART_OUTPUT_EXISTS')
    k.need((d / 'commission/result.json').is_file() and k.document(d / 'commission/result.json').get('verdict') == 'OBSERVED' and (d / 'access.json').is_file(), 'COMMISSION_FIRST')
    initial = k.document(d / 'observation.initial.json')
    before = k.observe(c, objects, client, initial)
    pod, container = k.selected_pod(c, before, role)
    # The main source-owned Node role must be PID1 (core's `bin/nightscout.js multitenant <role>` on the stock image, or the
    # deploy entrypoint of the earlier single image). Refuse a changed entrypoint;
    # never select a process by substring or kill the whole cohort Pod.
    script = "const fs=require('fs');const a=fs.readFileSync('/proc/1/cmdline','utf8').split('\\0').filter(Boolean);if(a.length>=4&&/^--max-old-space-size=[1-9][0-9]*$/.test(a[1]))a.splice(1,1);if(a.length===4&&a[1].endsWith('bin/nightscout.js')&&a[2]==='multitenant')a.splice(1,2,'nightscout multitenant');if(a.length!==3||!(a[1].endsWith('deploy/multitenant/entrypoint.js')||a[1]==='nightscout multitenant')||a[2]!==process.argv[1])throw Error('K8S_ROLE_PID1_MISMATCH');process.kill(1,'SIGTERM');"
    record = {'role': role, 'pod': pod, 'container': container, 'before': before, 'startedAt': time.time(), 'status': 'ATTEMPTED',
              'independentTenantContinuity': 'UNMEASURED; use a separately owned fixture probe spanning this window', 'persistentRecovery': 'NOT_EXERCISED'}
    k.write(d / 'restart.json', record)
    client.call(['exec', pod, '-c', container, '--', 'node', '-e', script, role], read=False)
    # Observe one exact restart. Temporary non-readiness is retained, never a
    # hidden transport retry or application write retry.
    until = min(time.time() + 90, k.timestamp(c['deadlines']['workUntil']))
    refusals = []
    while time.time() < until:
        try:
            after = k.observe(c, objects, client, initial, restarted_role=role)
            record.update(after=after, endedAt=time.time(), status='OBSERVED', readinessSamples=refusals)
            k.write(d / 'restart.json', record)
            return record
        except k.Refused as error:
            if str(error) not in ('K8S_RESTART_NOT_OBSERVED', 'K8S_CONTAINER_IDENTITY_UNMEASURED'):
                record.update(status='REFUSED', code=str(error))
                k.write(d / 'restart.json', record)
                raise
            refusals.append({'at': time.time(), 'code': str(error)})
            time.sleep(min(1, max(0, until - time.time())))
    record.update(status='UNMEASURED', endedAt=time.time(), readinessSamples=refusals)
    k.write(d / 'restart.json', record)
    raise k.Refused('K8S_RESTART_NOT_OBSERVED', 'UNMEASURED')


def continuity(d, c, independent_directory):
    peer, other, _ = k.load(independent_directory)
    restart = k.document(d / 'restart.json')
    k.need(restart.get('status') == 'OBSERVED', 'RESTART_NOT_OBSERVED', 'UNMEASURED')
    first = k.document(d / 'observation.initial.json')
    second = k.document(peer / 'observation.initial.json')
    k.need(c['context'] == other['context'] and c['namespace'] != other['namespace'] and c['runId'] != other['runId'] and first['namespace']['uid'] != second['namespace']['uid'], 'INDEPENDENT_FIXTURE_REQUIRED')
    # Both fixtures run the same image; other pins are recorded, not compared.
    k.need(c['pins']['appImageId'] == other['pins']['appImageId'], 'CONTINUITY_IMAGE_CHANGED')
    window = k.document(peer / 'load/window.json')
    result = k.document(peer / 'load/result.json')
    capture = k.probe_document(peer / 'load/probe.json')
    k.need(type(window.get('loadStartedAt')) in (int,float) and type(window.get('loadEndedAt')) in (int,float) and
           window['loadStartedAt'] < restart['startedAt'] < restart['endedAt'] < window['loadEndedAt'] and
           result.get('verdict') == 'OBSERVED', 'CONTINUITY_WINDOW_UNMEASURED', 'UNMEASURED')
    k.need(window.get('namespaceUid')==second['namespace']['uid'],'CONTINUITY_NAMESPACE_CHANGED')
    k.need(k.document(d / 'recovery/result.json').get('verdict') == 'OBSERVED', 'RECOVERY_UNMEASURED', 'UNMEASURED')
    from matrix import identity
    identity(other, second, k.document(peer / 'load/before.json'))
    identity(other, second, k.document(peer / 'load/after.json'))
    frames = capture.get('kubernetesFrames', {})
    k.need(frames.get('overflow') is False, 'CONTINUITY_FRAME_UNMEASURED', 'UNMEASURED')
    observations = []
    for tenant in roster(other):
        at = sorted(row['at'] / 1000 for row in frames['rows'] if row['tenant'] == tenant['id'])
        k.need(any(t < restart['startedAt'] for t in at) and any(t > restart['endedAt'] for t in at), 'CONTINUITY_FRAME_UNMEASURED', 'UNMEASURED')
        gaps = [b-a for a,b in zip(at, at[1:]) if a <= restart['endedAt'] and b >= restart['startedAt']]
        observations.append({'tenant':tenant['id'],'frames':len(at),'maximumObservedFrameGapSeconds':max(gaps) if gaps else None})
    value = {'version':1,'verdict':'OBSERVED','scope':'sampled independent-fixture frames across exact owned role restart; no continuous availability SLO',
             'restartWindow':{'startedAt':restart['startedAt'],'endedAt':restart['endedAt'],'role':restart['role']},
             'independentRunId':other['runId'],'independentNamespaceUid':second['namespace']['uid'],'frames':observations,
             'sharedCluster':True,'sharedDriverHost':c['driver']['hostId']==other['driver']['hostId'],'capacityAcceptance':'NOT_GRANTED'}
    k.write(d / 'continuity.json',value)
    return value


def quantity(value, cpu=False):
    return k.resource_budget.quantity(value, cpu, k.need)


def pod_limits(spec):
    """Per-resource upper bound across init phases and steady state."""
    return k.resource_budget.pod_budget(spec, k.resource_budget.LIMITS, k.need)


def matrix_plan(value):
    k.need(value.get('version')==1 and isinstance(value.get('fixtures'),list) and 1<=len(value['fixtures'])<=4,'MATRIX_BOUND')
    configs=[];names=set();owners=set();ports=set();claims=set();total={'millicpus':0,'memoryBytes':0,'ephemeralBytes':0}
    accounting = k.resource_accounting(value)
    commands=[]
    for directory in value['fixtures']:
        d,c,objects=k.load(directory)
        k.need(k.resource_accounting(c) == accounting, 'RESOURCE_ACCOUNTING_MISMATCH')
        url=urlparse(c['baseUrl'])
        k.need(url.scheme=='http' and url.hostname=='127.0.0.1' and url.port is not None and
               url.username is None and url.password is None and url.path in ('','/') and not url.query and not url.fragment,'LOOPBACK_FORWARD_REQUIRED')
        port=(c['driver']['hostId'],url.port)
        k.need((c['context'],c['namespace']) not in names and c['runId'] not in owners and port not in ports,'FIXTURE_FANOUT_COLLISION')
        names.add((c['context'],c['namespace']));owners.add(c['runId']);ports.add(port)
        if configs:
            k.need(c['context']==configs[0]['context'],'MATRIX_CONTEXT_CHANGED')
            k.need(c['pins']['appImageId']==configs[0]['pins']['appImageId'],'MATRIX_MIXED_IMAGE')
        configs.append(c)
        for obj in objects.values():
            if obj['kind'] not in k.WORKLOADS:continue
            pod=k.template(obj)['spec']
            for volume in pod.get('volumes',[]):
                if 'persistentVolumeClaim' in volume:
                    claim=(c['context'],c['namespace'],volume['persistentVolumeClaim']['claimName'])
                    # Repeated use within one fixture is legitimate; another
                    # fixture cannot share a namespaced claim with unique ns.
                    claims.add(claim)
            for dimension, amount in k.resource_budget.pod_budget(pod, accounting, k.need).items():
                total[dimension] += amount
        for actor_name in ('driver','observer'):
            for field in ('millicpus','memoryBytes'):total[field]+=c[actor_name]['resources'][field]
        placement = ({'applicationTopology':'separate-k1','applicationReplicas':{role:1 for role in k.application_topology.ROLES}}
                     if k.application_topology.selection(c,k.need)==k.application_topology.SEPARATE else {'cohortReplicas':1})
        commands.append({'runId':c['runId'],'namespace':c['namespace'],**placement,
                         'argv':[sys.executable,'-B',str(k.HERE/'adapter.py'),'load',str(d)],'workload':c['workload'],'deadlines':c['deadlines']})
    ceiling=value.get('aggregateCeiling',{})
    k.need(set(ceiling)==set(total) and all(type(ceiling[key]) is int and total[key]<=ceiling[key] for key in total),'AGGREGATE_HEADROOM_EXCEEDED')
    return {'version':1,'status':'PLANNED_ONLY','commands':commands,
            'resourceAccounting':accounting, 'accounting':k.resource_budget.scope(accounting),
            ('aggregateRequests' if accounting == k.resource_budget.REQUESTS else 'conservativeAggregateLimits'):total,'aggregateCeiling':ceiling,
            'admission':'Lane E current per-node and driver headroom still required; this plan reserves nothing',
            'contention':'shared nodes, disk, PostgreSQL, network/control plane and driver/observer costs remain attributed',
            'capacityAcceptance':'NOT_GRANTED'}
