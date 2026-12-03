"""Original configured driver/CSV through finite native artifact custody.

The optional real binary test uses a synthetic loopback HTTP server and the
cached image's extracted binaries, never a Kubernetes or Docker actor.
"""
import copy
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import threading
import time
import unittest

import native_load as n
import native_files as f
import kube_adapter as k
import workload
import workload_runtime
from test_native_load import control, Kube, TENANTS, OPTIONS


def configured():
    c, job = control()
    c['workload'].update(loadSeconds=2, setupSeconds=5, offeredRps=28, driverPlan=dict(version=1,
        observer='scheduling-v1', maxTraceBytes=4*1024**2, maxTraceRows=100000,
        scenarios={shape: dict(gracefulStopSeconds=1)
                   for shape in workload_runtime.SHAPES}))
    c['roles']['api'] = {'workload': 'Deployment/api', 'container': 'api'}
    resources = copy.deepcopy(job['spec']['template']['spec']['containers'][0]['resources'])
    contract = {'classification': 'reproduced', 'image': job['spec']['template']['spec']['containers'][0]['image'],
                'shell': '/bin/sh', 'k6': '/usr/bin/k6', 'fileLimitBlockBytes': 512, 'evidenceSha256': '1'*64}
    options = dict(OPTIONS, seconds=30, setup_seconds=5, run_start_ms=int(time.time()*1000),
                   exporter_resources=resources, shell_contract=contract)
    return c, job, options


class NativeFiles(unittest.TestCase):
    def test_terminal_export_records_owned_lifetime_changes_and_requires_the_admitted_job(self):
        c, base, options = configured()
        wanted, _, _ = n.package(c, base, b'// synthetic driver\n', TENANTS, **options)
        kube = Kube(c)
        kube.created.append(wanted)
        job, pod = kube.readback()
        exporter = copy.deepcopy(pod['status']['containerStatuses'][0])
        exporter.update(name='artifact-exporter', containerID='containerd://exporter')
        pod['status']['containerStatuses'].append(exporter)
        # Both bookends see the same server-assigned canonical quantity.
        for spec in (pod['spec'], job['spec']['template']['spec']):
            requests = spec['containers'][0]['resources']['requests']
            requests['memory'] = str(k.resource_budget.quantity(requests['memory'], False, k.need))
        self.assertTrue(f.terminal_process(c, wanted, job, pod, job, pod)['complete'])
        changes = [
            ('job', ('metadata', 'uid'), 'different-job', 'JOB_CHANGED'),
            ('pod', ('metadata', 'ownerReferences', 0, 'uid'), 'peer', 'POD_CONTROLLER'),
            ('pod', ('spec', 'containers', 0, 'resources', 'requests', 'memory'), '1Gi', 'RESOURCES_CHANGED'),
            ('job', ('spec', 'template', 'spec', 'containers', 0, 'resources', 'requests', 'cpu'), '2', 'RESOURCES_CHANGED'),
            ('pod', ('status', 'containerStatuses', 1, 'state', 'terminated', 'exitCode'), 8, 'EXPORTER_FAILED'),
        ]
        for actor, path, value, code in changes:
            with self.subTest(actor=actor, path=path):
                final_job, final_pod = copy.deepcopy(job), copy.deepcopy(pod)
                target = final_job if actor == 'job' else final_pod
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaisesRegex(k.Refused, code):
                    f.terminal_process(c, wanted, job, pod, final_job, final_pod)
        changed = copy.deepcopy(pod)
        changed['metadata']['uid'] = 'later-pod'
        changed['status']['containerStatuses'][0]['containerID'] = 'later-k6'
        measured = f.terminal_process(c, wanted, job, pod, job, changed)
        self.assertEqual(measured['writerContinuity'], 'UNMEASURED')
        self.assertTrue(measured['complete'])
        self.assertEqual(measured['artifactSource']['podUid'], pod['metadata']['uid'])
        self.assertEqual(measured['artifactSource']['writer']['containerId'], pod['status']['containerStatuses'][0]['containerID'])
        self.assertEqual(measured['artifactSource']['exporter']['containerId'], 'containerd://exporter')
        self.assertEqual(measured['podUid'], 'later-pod')
        self.assertEqual(measured['containerId'], 'later-k6')
        self.assertEqual(measured['actorTransitions'][0]['to'], 'later-pod')
        exporter_restart = copy.deepcopy(pod)
        exporter_restart['status']['containerStatuses'][1].update(containerID='new-exporter', restartCount=1)
        observed = f.terminal_process(c, wanted, job, pod, job, exporter_restart)
        self.assertNotIn('writerContinuity', observed)
        self.assertEqual(observed['actorTransitions'][0]['actor'], 'artifact-exporter')
        with self.assertRaisesRegex(k.Refused, 'TERMINAL_POD_MISSING'):
            f.terminal_process(c, wanted, job, pod, job, None)
        self.assertTrue(f.terminal_process(c, wanted, job, pod, job, pod)['complete'])

    def test_large_artifacts_are_copied_in_bounded_exact_ranges(self):
        class Reader:
            def __init__(self):
                self.bad = False
                self.calls = []

            def call(self, args, **options):
                self.options = options
                mode, filename, offset, length = args
                offset, length = int(offset), int(length)
                self.calls.append((mode, filename, offset, length))
                return b'x' * (length - 1 if self.bad and offset else length)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'k6.log'
            reader = Reader()
            chunk_bytes = 4096
            size = 2 * chunk_bytes + 1
            f.copy_artifact(reader, [], path, size, 'owned', lambda: 30, chunk_bytes)
            self.assertEqual(path.stat().st_size, size)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual([(offset, length) for _, _, offset, length in reader.calls],
                             [(0, chunk_bytes), (chunk_bytes, chunk_bytes), (2 * chunk_bytes, 1)])
            self.assertTrue(all(mode == 'read-range' for mode, _, _, _ in reader.calls))
            self.assertEqual(reader.options['output_limit'], 1)
            self.assertEqual(reader.options['timeout'], 30)
            failure = Path(tmp) / f.TRACE_FILE
            reader.bad = True
            with self.assertRaisesRegex(k.Refused, 'NATIVE_LOAD_ARTIFACT_BOUND'):
                f.copy_artifact(reader, [], failure, size, 'owned', lambda: 30, chunk_bytes)
            self.assertFalse(failure.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [path])

    def test_real_exporter_acknowledgement_bounds_and_deadline_controls(self):
        script = k.HERE/'native-artifacts.cjs'
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch); payload = b'synthetic-private-csv-bytes'
            (root/'sample.gz').write_bytes(payload); (root/'exit-code').write_text('0\n')
            cfg = dict(seconds=5, runId='synthetic', files={'sample.gz':128}, rangeBytes=len(payload)-1)
            (root/'config.json').write_text(json.dumps(cfg))
            env = dict(os.environ, NS_NATIVE_OUTPUT=str(root), NS_NATIVE_EXPORT_CONFIG=str(root/'config.json'))
            hold = subprocess.Popen(['node',script,'hold'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                until = time.monotonic()+3
                while not (root/'artifacts.json').exists() and time.monotonic()<until: time.sleep(.01)
                def read(*args):
                    return subprocess.run(['node',script,*args],env=env,capture_output=True,timeout=3)
                self.assertEqual(read('read','sample.gz').stdout,payload)
                for offset, length in ((0, 1), (1, len(payload) - 1), (len(payload) - 1, 1)):
                    self.assertEqual(read('read-range', 'sample.gz', str(offset), str(length)).stdout,
                                     payload[offset:offset+length])
                for offset, length in ((0, 0), (-1, 1), (len(payload), 1), (1, len(payload)), (0, len(payload))):
                    invalid = read('read-range', 'sample.gz', str(offset), str(length))
                    self.assertEqual(invalid.returncode, 78)
                    self.assertEqual(invalid.stdout, b'')
                    self.assertIn(b'ARTIFACT_BOUND', invalid.stderr)
                (root/'sample.gz').write_bytes(payload+b'X')
                failed = read('read','sample.gz')
                self.assertEqual(failed.returncode,78); self.assertEqual(failed.stdout,b'')
                self.assertIn(b'ARTIFACT_BOUND',failed.stderr)
                (root/'sample.gz').write_bytes(b'X'*129)
                oversized = read('read','sample.gz')
                self.assertEqual(oversized.returncode,78); self.assertEqual(oversized.stdout,b'')
                self.assertIn(b'ARTIFACT_BOUND',oversized.stderr)
                (root/'sample.gz').write_bytes(payload)
                self.assertEqual(read('read','sample.gz').stdout,payload)
                self.assertEqual(read('ack','peer-run').returncode,78)
                self.assertIsNone(hold.poll())
                self.assertEqual(read('ack','synthetic').returncode,0)
                self.assertEqual(hold.wait(timeout=3),0)
            finally:
                if hold.poll() is None: hold.terminate(); hold.wait(timeout=3)
                hold.stderr.close()
            (root/'artifacts.json').unlink(); (root/'exit-code').unlink(); (root/'exported').unlink()
            cfg['seconds'] = 1; (root/'config.json').write_text(json.dumps(cfg))
            expired = subprocess.run(['node',script,'hold'],env=env,capture_output=True,timeout=3)
            self.assertEqual(expired.returncode,78)
            self.assertFalse((root/'artifacts.json').exists())

    @unittest.skipUnless(os.environ.get('NS_NATIVE_IMAGE_BUSYBOX') and os.environ.get('NS_NATIVE_IMAGE_LOADER'),
                         'selected image shell required')
    def test_selected_image_shell_enforces_the_measured_file_limit(self):
        with tempfile.TemporaryDirectory() as scratch:
            target = Path(scratch)/'bounded'
            code = 'import os; f=os.open('+repr(str(target))+',os.O_CREAT|os.O_WRONLY,0o600);os.write(f,b"x"*4096);os.write(f,b"x"*4096)'
            result = subprocess.run([os.environ['NS_NATIVE_IMAGE_LOADER'],os.environ['NS_NATIVE_IMAGE_BUSYBOX'],
                                     'sh','-c','ulimit -f 3; /usr/bin/python3 -c '+shlex.quote(code)],
                                    capture_output=True,timeout=3)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(target.stat().st_size,1536)
    def test_exact_wrapper_csv_bound_and_finite_tokenless_exporter(self):
        c, job, options = configured()
        rendered, secret, receipt = n.package(c, job, b'// source control\n', TENANTS, **options)
        pod = rendered['spec']['template']['spec']; main, exporter = pod['containers']
        self.assertEqual(secret['stringData']['k6-vu-driver.js'], (k.M7/'k6-vu-driver.js').read_text())
        self.assertEqual(secret['stringData']['workload.js'], '// source control\n')
        self.assertIn('--out csv=/out/k6-scheduling.csv.gz', main['command'][2])
        self.assertIn('ulimit -f 8192', main['command'][2])
        self.assertEqual(receipt['fileLimitBytes'], 4*1024**2)
        self.assertEqual(receipt['captureMode'], 'owned-exec-files')
        self.assertEqual(exporter['image'], c['pins']['appImage'])
        self.assertEqual([v['name'] for v in exporter['volumeMounts']], ['inputs', 'artifacts'])
        self.assertNotIn('env', exporter)
        self.assertFalse(pod['automountServiceAccountToken'])
        self.assertNotIn('ttlSecondsAfterFinished', rendered['spec'])
        self.assertEqual(receipt['outcomeGate'], 'UNMEASURED')

    def test_long_write_offer_has_independent_event_and_trace_budgets(self):
        c, job, options = configured()
        c['workload'].update(loadSeconds=2400, offeredRps=250)
        c['workload']['driverPlan']['maxTraceBytes'] = 64 * 1024**2
        # Each of the three write scenarios allows up to 54,546 accepted requests.
        # The 40-minute stream needs 80 MiB with the writer's per-event allowance.
        for observer in ('scheduling-v1', 'summary-v1'):
            with self.subTest(observer=observer):
                c['workload']['driverPlan']['observer'] = observer
                rendered, secret, receipt = n.package(c, job, b'// source control\n', TENANTS, **options)
                cfg = json.loads(secret['stringData']['export.json'])
                self.assertEqual(receipt['files']['k6.log'], 80 * 1024**2)
                self.assertEqual(cfg['files'], receipt['files'])
                self.assertEqual(cfg['rangeBytes'], f.TRACE_CHUNK_BYTES)
                self.assertEqual(receipt['fileLimitBytes'], 80 * 1024**2)
                trace = cfg['files'].get(f.TRACE_FILE)
                self.assertEqual(trace, 64 * 1024**2 if observer == 'scheduling-v1' else None)
                pod = rendered['spec']['template']['spec']
                volume = next(v for v in pod['volumes'] if v['name'] == 'artifacts')
                self.assertEqual(int(volume['emptyDir']['sizeLimit']), sum(cfg['files'].values()) + 4096)

    def test_missing_shell_or_resource_measurement_refuses_before_actor_creation(self):
        c, job, options = configured()
        for key, bad, code in [('shell_contract', None, 'SHELL_CONTRACT_REQUIRED'),
                               ('exporter_resources', {}, 'UNBUDGETED_CONTAINER')]:
            changed = dict(options, **{key: bad})
            with self.assertRaisesRegex(k.Refused, code):
                n.package(c, job, b'// source control\n', TENANTS, **changed)
            n.package(c, job, b'// source control\n', TENANTS, **options)

    @unittest.skipUnless(os.environ.get('NS_NATIVE_K6_IMAGE_BINARY') and os.environ.get('NS_NATIVE_IMAGE_BUSYBOX')
                         and os.environ.get('NS_NATIVE_IMAGE_LOADER'), 'selected image binaries required')
    def test_real_seven_shape_scheduling_wrapper_raw_csv_and_existing_reducer(self):
        self.real_scheduling_control('raw-v1')

    @unittest.skipUnless(os.environ.get('NS_NATIVE_K6_IMAGE_BINARY') and os.environ.get('NS_NATIVE_IMAGE_BUSYBOX')
                         and os.environ.get('NS_NATIVE_IMAGE_LOADER'), 'selected image binaries required')
    def test_gzip_roster_preserves_seven_shape_scheduling_csv_and_existing_reducer(self):
        self.real_scheduling_control('gzip-v1')

    @unittest.skipUnless(os.environ.get('NS_NATIVE_K6_IMAGE_BINARY') and os.environ.get('NS_NATIVE_IMAGE_BUSYBOX')
                         and os.environ.get('NS_NATIVE_IMAGE_LOADER'), 'selected image binaries required')
    def test_private_data_reaches_original_k6_and_reducer(self):
        self.real_scheduling_control('fixture-data-v1')

    def real_scheduling_control(self, input_codec):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                body = {'token': 'synthetic-jwt'} if '/authorization/request/' in self.path else {'settings': {}} if '/status' in self.path else []
                raw = json.dumps(body).encode(); self.send_response(200)
                self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw)))
                self.end_headers(); self.wfile.write(raw)
            def do_POST(self):
                self.rfile.read(int(self.headers.get('Content-Length', '0')))
                raw = b'{"identifier":"synthetic"}'; self.send_response(200)
                self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw)))
                self.end_headers(); self.wfile.write(raw)
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        c, job, options = configured()
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch); inputs = root/'inputs'; inputs.mkdir(); output = root/'native'; output.mkdir()
            roster = root/'roster'; roster.mkdir()
            stage = root/'load'; stage.mkdir()
            workload.generate(k.ROOT, root/'workload.js')
            script = (root/'workload.js').read_bytes()
            env = dict(os.environ, NS_NATIVE_OUTPUT=str(output), NS_NATIVE_EXPORT_CONFIG=str(inputs/'export.json'))
            exporter_script = k.HERE/'native-artifacts.cjs'
            node = os.environ.get('NS_NATIVE_NODE_IMAGE_BINARY', 'node')
            class Kube:
                def __init__(self): self.created = []; self.k6 = self.exporter = None; self.acked = False
                def call(self, args, **kw):
                    if args[0] == 'create':
                        value = json.loads(kw['data']); self.created.append(value)
                        if value['kind'] == 'Secret':
                            for name, data in value['stringData'].items(): (inputs/name).write_text(data)
                            for name, data in value.get('data', {}).items():
                                (inputs/name).write_bytes(base64.b64decode(data, validate=True))
                            if args[-1] != 'jsonpath={.metadata.uid}':
                                raise AssertionError('unexpected Secret create response shape')
                            return 'owned-secret'
                        else:
                            for actor in value['spec']['template']['spec'].get('initContainers', []):
                                if actor['name'] == 'unpack-roster':
                                    command = [node, k.HERE/'native-input-unpack.cjs', inputs, roster, str(c['tenants'])]
                                    subprocess.run(command, check=True, capture_output=True, timeout=10)
                            main = value['spec']['template']['spec']['containers'][0]
                            selected = {row['name']:row['value'] for row in main['env']}
                            selected.update(BASE_URL='http://127.0.0.1:'+str(server.server_port),
                                            TENANTS_FILE=str((roster if input_codec != 'raw-v1' else inputs)/'tenants.json'))
                            command = main['command'][2].replace('/usr/bin/k6', os.environ['NS_NATIVE_K6_IMAGE_BINARY'])
                            command = command.replace('/roster/', str(roster)+'/')
                            command = command.replace('/out/', str(output)+'/').replace('/inputs/', str(inputs)+'/')
                            # Disable the local REST listener; the fixture only needs its loopback HTTP server.
                            command = command.replace('--address=127.0.0.1:0', '--address=')
                            self.k6 = subprocess.Popen([os.environ['NS_NATIVE_IMAGE_LOADER'], os.environ['NS_NATIVE_IMAGE_BUSYBOX'],
                                                        'sh', '-c', command], env=dict(env, **selected))
                            self.exporter = subprocess.Popen([node, exporter_script, 'hold'], env=env,
                                                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                        value = copy.deepcopy(value); value['metadata']['uid'] = 'owned-job'
                        return json.dumps(value)
                    if args[0] == 'exec':
                        if args[1] == '-i':
                            if args != ['exec', '-i', 'k6-owned', '-c', 'artifact-exporter', '--', 'node',
                                        '/inputs/native-fixture-data.cjs', 'owned-pod']:
                                raise AssertionError('unexpected private input destination')
                            if 'tenants.json' in self.created[0]['stringData'] or 'data' in self.created[0]:
                                raise AssertionError('roster in Secret')
                            # Stand-in for the image fixture seed. Use the actual receiver.
                            code = """const fs=require('fs'),rows=JSON.parse(process.argv[1]);
                            const demo={tenantIds:()=>rows.map(r=>r.id),tenantAlias:i=>rows[i].host};
                            console.log(require(process.argv[2]).install(demo,require(process.argv[3]),
                              JSON.parse(fs.readFileSync(0)),process.argv[4]));"""
                            public = [{key: row[key] for key in ('id','host')} for row in TENANTS]
                            return subprocess.run([node, '-e', code, json.dumps(public), inputs/'native-fixture-data.cjs',
                                inputs/'fixture-data.json', roster], input=kw['data'], check=True,
                                capture_output=True).stdout
                        mode = args[args.index('--')+3:]
                        result = subprocess.run([node, exporter_script, *mode], env=env,
                                                capture_output=True, timeout=kw.get('timeout', 10))
                        if result.returncode: raise RuntimeError(result.stderr.decode())
                        if mode[0] == 'ack': self.acked = True
                        return result.stdout
                    if args[0] == 'wait':
                        self.exporter.wait(timeout=kw['timeout']); self.k6.wait(timeout=kw['timeout']); return ''
                    raise AssertionError(args)
                def json(self, args, **kw):
                    if args[:2] == ['get', 'namespace']:
                        return {'metadata': {'name':c['namespace'], 'uid':'owned-ns',
                                             'labels':{c['ownerLabel']:c['runId']}}}
                    actual = copy.deepcopy(self.created[-1]); actual['metadata']['uid'] = 'owned-job'
                    rc = self.k6.poll() if self.k6 else None
                    done = self.exporter.poll() if self.exporter else None
                    if done == 0 and rc == 0:
                        actual['status'] = {'succeeded':1,'conditions':[{'type':'Complete','status':'True',
                                                                     'lastTransitionTime':'2026-11-19T00:00:00Z'}]}
                    if args[:2] == ['get', 'job']: return actual
                    statuses = []
                    for name, result in [('k6',rc),('artifact-exporter',done)]:
                        statuses.append({'name':name,'restartCount':0,'containerID':'containerd://'+name,
                                         'imageID':'containerd://sha256:'+'9'*64,
                                         'state':{'running':{}} if result is None else {'terminated':{'exitCode':result}}})
                    pod = {'kind':'Pod','metadata':{'name':'k6-owned','namespace':c['namespace'],'uid':'owned-pod',
                        'labels':copy.deepcopy(actual['spec']['template']['metadata']['labels']),'ownerReferences':[
                            {'kind':'Job','name':'k6','uid':'owned-job','controller':True}]},
                        'spec':copy.deepcopy(actual['spec']['template']['spec']),
                        'status':{'phase':'Succeeded' if done == 0 and rc == 0 else 'Running','containerStatuses':statuses}}
                    if args[:2] == ['get','pods']:
                        return {'items':[pod]}
                    # The named display read masks private reference fields;
                    # the owned one-Pod Job census supplies the exact declaration.
                    if args[:2] == ['get','pod']:
                        next(v for v in pod['spec']['volumes'] if 'secret' in v)['secret']['secretName']='<redacted>'
                    return pod
                def close(self):
                    for process in (self.k6,self.exporter):
                        if process and process.poll() is None: process.terminate(); process.wait(timeout=5)
                        if process:
                            for stream in (process.stdout, process.stderr):
                                if stream: stream.close()
            kube = Kube()
            try:
                try:
                    receipt = n.run(kube,c,job,script,TENANTS,stage,input_codec=input_codec,**options)
                except Exception:
                    if kube.exporter and kube.exporter.poll() is not None:
                        print('EXPORTER_CONTROL', kube.exporter.stderr.read().decode())
                    if (output/'k6.log').is_file(): print('K6_CONTROL', (output/'k6.log').read_text()[-1600:])
                    raise
                self.assertTrue(kube.acked)
                self.assertEqual(receipt['capture'],'CAPTURED')
                self.assertEqual((stage/'k6-scheduling.csv.gz').read_bytes(),(output/'k6-scheduling.csv.gz').read_bytes())
                self.assertTrue(gzip.decompress((stage/'k6-scheduling.csv.gz').read_bytes()).startswith(b'metric_name,'))
                accounting = k.document(stage/'driver-accounting.json')
                self.assertNotIn('offeredWorkVerdict',accounting)
                self.assertEqual(accounting['httpVerdict'],'PASS')
                self.assertEqual(len(accounting['shards'][0]['byScenario']),7)
                # The existing reducer sees the bounded original CSV. Truncation
                # cannot become a summary-only pass; restore the same bytes.
                import driver_accounting as driver
                raw = (stage/'k6-scheduling.csv.gz').read_bytes()
                (stage/'k6-scheduling.csv.gz').write_bytes(raw[:20])
                with self.assertRaises((OSError, EOFError, RuntimeError)):
                    driver.retain(root, receipt['driverManifest'])
                (stage/'k6-scheduling.csv.gz').write_bytes(raw)
                self.assertEqual(driver.retain(root, receipt['driverManifest'])['httpVerdict'],'PASS')
            finally:
                kube.close()


class Acked(Exception):
    """The scripted cluster stops the capture at the ack: every file was read by then."""


class Clock:
    def __init__(self): self.now, self.sleeps = 0.0, []
    def monotonic(self): return self.now
    def sleep(self, seconds): self.sleeps.append(seconds); self.now += seconds


class AwayCluster:
    """The load pod on a node that goes away (DEEP-COHORT attempt 2): `gone_after` pod reads, then no pod; exec reads
    that fail `read_failures` times (the kubelet cannot be reached); the node Ready, NotReady or deleted."""
    def __init__(self, c, wanted, receipt, *, k6='terminated', gone_after=None, read_failures=0, node='Ready'):
        self.c, self.receipt, self.k6, self.gone_after = c, receipt, k6, gone_after
        self.read_failures, self.node, self.pod_reads, self.reads = read_failures, node, 0, []
        self.job = copy.deepcopy(wanted); self.job['metadata']['uid'] = 'owned-job'
        limit = receipt['fileLimitBytes']
        self.files = {name: b'x' * 64 for name in receipt['files']}
        self.files['file-limits.txt'] = ('Max file size             %d              %d              bytes\n'
                                         % (limit, limit)).encode()
    def pod(self):
        statuses = [{'name': 'k6', 'restartCount': 0, 'containerID': 'containerd://k6', 'imageID': 'sha256:' + '9' * 64,
                     'state': {'terminated': {'exitCode': 0}} if self.k6 == 'terminated' else {'running': {}}},
                    {'name': 'artifact-exporter', 'restartCount': 0, 'containerID': 'containerd://exporter',
                     'imageID': 'sha256:' + '9' * 64, 'state': {'running': {}}}]
        return {'kind': 'Pod', 'metadata': {'name': 'k6-owned', 'namespace': self.c['namespace'], 'uid': 'owned-pod',
                'labels': copy.deepcopy(self.job['spec']['template']['metadata']['labels']),
                'ownerReferences': [{'kind': 'Job', 'name': 'k6', 'uid': 'owned-job', 'controller': True}]},
                'spec': dict(copy.deepcopy(self.job['spec']['template']['spec']), nodeName='node-b'),
                'status': {'phase': 'Running', 'containerStatuses': statuses}}
    def json(self, args, **kw):
        if args[:2] == ['get', 'namespace']:
            return {'metadata': {'name': self.c['namespace'], 'uid': 'owned-ns',
                                 'labels': {self.c['ownerLabel']: self.c['runId']}}}
        if args[:2] == ['get', 'job']:
            return copy.deepcopy(self.job)
        if args[:2] == ['get', 'pods']:
            self.pod_reads += 1
            gone = self.gone_after is not None and self.pod_reads > self.gone_after
            return {'items': [] if gone else [self.pod()]}
        raise AssertionError(args)
    def call(self, args, **kw):
        if args[:2] == ['get', 'node']:
            if self.node is None:
                return ''
            return json.dumps({'status': {'conditions': [{'type': 'Ready', 'status':
                                                           'True' if self.node == 'Ready' else 'Unknown'}]}})
        mode = args[args.index('--') + 3:]
        if mode[0] == 'manifest':
            return json.dumps({'kind': 'm7-native-artifacts-v1', 'runId': self.receipt['runId'], 'exitCode': 0,
                               'files': {name: {'bytes': len(data)} for name, data in self.files.items()}}).encode()
        if mode[0] in ('read', 'read-range'):
            self.reads.append(mode[1])
            if self.read_failures:
                self.read_failures -= 1
                raise k.Refused('K8S_OBSERVATION_LOST', 'UNMEASURED')
            return self.files[mode[1]]
        if mode[0] == 'ack':
            raise Acked()
        raise AssertionError(args)


class NodeAway(unittest.TestCase):
    """LOAD-EXPORT-NODE-LOSS: a node blip costs time, not the load driver's files; a lost node is NODE_LOST."""
    def setUp(self):
        self.c, base, options = configured()
        base['spec']['template']['spec']['tolerations'] = [
            {'key': 'nightscout.org/paid-run', 'operator': 'Equal', 'value': 'x', 'effect': 'NoSchedule'}]
        self.wanted, _, self.receipt = n.package(self.c, base, b'// synthetic driver\n', TENANTS, **options)
        self.receipt.update(namespaceUid='owned-ns', jobUid='owned-job', activeDeadlineSeconds=600)
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.out = Path(scratch.name) / 'load'; self.out.mkdir()

    def capture(self, cluster, clock):
        return f.capture(cluster, self.c, self.wanted, self.out, self.receipt, clock=clock)

    def test_the_pod_tolerates_its_node_away_until_the_job_deadline(self):
        tolerations = self.wanted['spec']['template']['spec']['tolerations']
        self.assertEqual(tolerations[0]['effect'], 'NoSchedule')
        self.assertEqual({(t['key'], t['effect'], t['operator'], t['tolerationSeconds']) for t in tolerations[1:]},
                         {(key, 'NoExecute', 'Exists', self.wanted['spec']['activeDeadlineSeconds'])
                          for key in ('node.kubernetes.io/not-ready', 'node.kubernetes.io/unreachable')})

    def test_exec_reads_are_asked_again_while_the_node_is_away(self):
        cluster, clock = AwayCluster(self.c, self.wanted, self.receipt, read_failures=3, node='NotReady'), Clock()
        with self.assertRaises(Acked):   # every file read, then the ack
            self.capture(cluster, clock)
        self.assertEqual(clock.sleeps[-3:], [10, 20, 40])
        self.assertEqual(sorted(set(cluster.reads)), sorted(self.receipt['files']))
        for name, data in cluster.files.items():
            self.assertEqual((self.out / name).read_bytes(), data)

    def test_a_pod_gone_during_the_load_ends_at_once_as_node_lost(self):
        cluster = AwayCluster(self.c, self.wanted, self.receipt, k6='running', gone_after=3, node='NotReady')
        clock = Clock()
        with self.assertRaisesRegex(k.Refused, '^K8S_NATIVE_LOAD_NODE_LOST$') as raised:
            self.capture(cluster, clock)
        self.assertEqual(raised.exception.verdict, 'UNMEASURED')
        self.assertLess(clock.now, 5)
        self.assertEqual(k.document(self.out / 'native-load.json')['nodeLost'],
                         {'node': 'node-b', 'end': 'K8S_NATIVE_LOAD_EXPORT_LIFETIME_UNMEASURED'})

    def test_a_deleted_node_is_node_lost(self):
        cluster = AwayCluster(self.c, self.wanted, self.receipt, k6='running', gone_after=2, node=None)
        with self.assertRaisesRegex(k.Refused, '^K8S_NATIVE_LOAD_NODE_LOST$'):
            self.capture(cluster, Clock())

    def test_a_pod_gone_from_a_ready_node_keeps_its_lifetime_reason(self):
        cluster, clock = AwayCluster(self.c, self.wanted, self.receipt, k6='running', gone_after=2), Clock()
        with self.assertRaisesRegex(k.Refused, '^K8S_NATIVE_LOAD_EXPORT_LIFETIME_UNMEASURED$'):
            self.capture(cluster, clock)
        self.assertLess(clock.now, 5)

    def test_a_node_still_away_at_the_deadline_is_node_lost(self):
        cluster, clock = AwayCluster(self.c, self.wanted, self.receipt, k6='running', node='NotReady'), Clock()
        with self.assertRaisesRegex(k.Refused, '^K8S_NATIVE_LOAD_NODE_LOST$'):
            self.capture(cluster, clock)
        self.assertGreaterEqual(clock.now, 600)
        self.assertEqual(k.document(self.out / 'native-load.json')['nodeLost']['end'], 'K8S_NATIVE_LOAD_EXPORT_DEADLINE')

    def test_a_ready_node_at_the_deadline_keeps_the_deadline_reason(self):
        cluster = AwayCluster(self.c, self.wanted, self.receipt, k6='running')
        with self.assertRaisesRegex(k.Refused, '^K8S_NATIVE_LOAD_EXPORT_DEADLINE$'):
            self.capture(cluster, Clock())


if __name__ == '__main__': unittest.main()
