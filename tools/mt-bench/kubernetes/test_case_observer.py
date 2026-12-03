"""case_observer: per-Pod usage, CPU model per node, bounded role-log followers. No cluster."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

import case_observer as o

RUN = 'k2-case'
CPUINFO = 'processor\t: 0\nmodel name\t: Intel(R) Xeon(R) Platinum 8168 CPU @ 2.70GHz\nflags\t: x\n'


def pod(name, node, labels, containers):
    return {'metadata': {'name': name, 'labels': {o.LABEL: RUN, **labels}}, 'spec': {'nodeName': node},
            'status': {'phase': 'Running', 'containerStatuses': [{'name': c, 'state': {'running': {}}} for c in containers]}}


class Fake:
    """Answers the observer's kubectl reads; follow() returns a finite fake log stream."""

    def __init__(self, logs):
        self.logs, self.follows = logs, []
        # Deploy A1 (bc728f0): the evaluator set is named per K and its Pods carry the component and slices labels.
        ev = {'app': 'ev', 'app.kubernetes.io/component': 'evaluator', 'nightscout.org/slices': '2'}
        self.pods = [pod('evaluator-k2-0', 'node-a', ev, ['evaluator']),
                     pod('evaluator-k2-1', 'node-a', ev, ['evaluator']),
                     pod('api-5d-x', 'node-a', {'app': 'api', 'app.kubernetes.io/component': 'api'}, ['api'])]

    def __call__(self, *args, timeout=12):
        if args[:2] == ('get', 'ns'):
            return json.dumps({'metadata': {'uid': 'ns-uid', 'labels': {o.LABEL: RUN}}})
        if args[:2] == ('get', 'pods'):
            return json.dumps({'items': self.pods})
        if args[:2] == ('top', 'node'):
            return 'node-a 2400m 15% 3000Mi 10%\n'
        if args[:2] == ('top', 'pods'):
            return ('evaluator-k2-0 evaluator 1050m 500Mi\nevaluator-k2-1 evaluator 640m 410Mi\n'
                    'api-5d-x api 400m 300Mi\n')
        if args[0] == 'exec' and args[-1] == '/proc/cpuinfo':
            return CPUINFO
        raise AssertionError(args)

    def follow(self, name, container, since=None):
        self.follows.append((name, container, since))
        lines = self.logs.get((name, len([f for f in self.follows if f[0] == name])), [])
        process = type('P', (), {})()
        process.stdout = io.BytesIO(b''.join(lines))
        process.wait = lambda timeout=None: 0
        process.poll = lambda: 0
        process.terminate = lambda: None
        return process


class Clock:
    def __init__(self, samples):
        self.t, self.samples = 0.0, samples

    def monotonic(self):
        return self.t

    def sleep(self, seconds):
        # Let the fake log streams drain so restarts are deterministic.
        for thread in threading.enumerate():
            if thread is not threading.main_thread():
                thread.join(2)
        self.t += seconds


def case(tmp, role_env):
    d = Path(tmp)/'case'
    (d/'runtime').mkdir(parents=True)
    write = lambda name, value: (d/name).write_text(json.dumps(value))
    write('environment.json', {'context': 'ctx', 'namespace': 'k1cc-' + RUN, 'runId': RUN, 'cleanupDeadlineSeconds': 100})
    write('native-run-template.json', {'nativeLoad': {'nodeName': 'node-a'}})
    write('binding-inputs.json', {'slices': {'evaluator': 2}, **({'roleEnv': role_env} if role_env else {})})
    def spec(role, name, labels):
        return {'apiVersion': 'apps/v1', 'kind': 'StatefulSet' if role == 'evaluator' else 'Deployment',
                'metadata': {'name': name, 'labels': labels}, 'spec': {'selector': {'matchLabels': labels},
                'template': {'metadata': {'labels': labels}, 'spec': {'containers': [{'name': role}]}}}}
    ev = {'app': 'ev', 'app.kubernetes.io/component': 'evaluator', 'nightscout.org/slices': '2'}
    write('render.json', {'apiVersion': 'v1', 'kind': 'List', 'items': [
        spec('evaluator', 'evaluator-k2', ev), spec('api', 'api', {'app': 'api', 'app.kubernetes.io/component': 'api'})]})
    write('runtime/custody.json', {'namespaceUid': 'ns-uid'})
    write('runtime/stages.json', [{'stage': o.TRAFFIC}])
    return o.Case(d)


class Observer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def observe(self, role_env, logs=None, cap=1 << 20, samples=2):
        self.round = getattr(self, 'round', 0) + 1
        root = Path(self.tmp.name)/str(self.round)
        c = case(root, role_env)
        fake = Fake(logs or {})
        clock = Clock(samples)
        stop = lambda: clock.t >= samples * 15
        out = root/'out'
        original = o.sample
        def no_slot(case_, kubectl, state):
            stages = case_.runtime/'stages.json'
            stages.write_text(json.dumps([{'stage': 'serving'}]))  # no psql exec in this fake
            row = original(case_, kubectl, state)
            stages.write_text(json.dumps([{'stage': o.TRAFFIC}]))
            row['stage'] = o.TRAFFIC
            return row
        o.sample = no_slot
        try:
            state = o.observe(c, out, interval=15, cap=cap, kubectl=fake, stop=stop, clock=clock)
        finally:
            o.sample = original
        for follower in state['followers'].values():
            follower.stop()
        return c, out, fake

    def test_each_evaluator_ordinal_and_the_node_cpu_model_are_reported(self):
        c, out, _ = self.observe(None)
        summary = o.summarize(c, out)
        pods = summary['steadyPodUsage']
        self.assertEqual(pods['evaluator-k2-0']['evaluator']['cpuMillicores']['median'], 1050)
        self.assertEqual(pods['evaluator-k2-1']['evaluator']['cpuMillicores']['median'], 640)
        self.assertEqual(pods['evaluator-k2-1']['node'], 'node-a')
        role = summary['steadyContainerUsage']['evaluator']
        self.assertEqual((role['pods'], role['cpuMillicores']['median']), (2, 1690))
        self.assertEqual(summary['steadyContainerUsage']['api']['pods'], 1)
        self.assertEqual(summary['nodes'][0]['name'], 'node-a')
        self.assertEqual(summary['nodes'][0]['cpuModel'], 'Intel(R) Xeon(R) Platinum 8168 CPU @ 2.70GHz')
        self.assertIsNone(summary['podLogs'])
        self.assertFalse((out/'podlogs').exists(), 'no follower without roleEnv')

    def test_role_logs_follow_each_pod_dedupe_on_restart_and_stop_at_cap(self):
        first = [b'2026-11-20T01:00:00.1Z a\n', b'2026-11-20T01:00:00.2Z b\n']
        again = [b'2026-11-20T01:00:00.2Z b\n', b'2026-11-20T01:00:00.25Z c\n']
        logs = {('evaluator-k2-0', 1): first, ('evaluator-k2-0', 2): again, ('evaluator-k2-1', 1): [b'2026-11-20T01:00:01Z x\n']}
        c, out, fake = self.observe({'evaluator': [{'name': 'NS_M7_DIAGNOSTICS', 'value': '1'}]}, logs)
        self.assertEqual((out/'podlogs'/'evaluator-k2-0.evaluator.log').read_bytes(), b''.join(first) + again[1])
        self.assertEqual((out/'podlogs'/'evaluator-k2-1.evaluator.log').read_bytes(), logs[('evaluator-k2-1', 1)][0])
        self.assertNotIn('api-5d-x', {f[0] for f in fake.follows})
        self.assertEqual(fake.follows[2], ('evaluator-k2-0', 'evaluator', '2026-11-20T01:00:00.200000000Z'))
        # Bounded: a follower stops writing at its cap and is not restarted.
        c, out, fake = self.observe({'evaluator': []}, {('evaluator-k2-0', 1): first * 10}, cap=60)
        records = {r['pod']: r for r in json.loads((out/'podlogs'/'followers.json').read_text())}
        self.assertTrue(records['evaluator-k2-0']['truncatedAtCap'])
        self.assertLessEqual(records['evaluator-k2-0']['bytes'], 60)
        self.assertEqual(records['evaluator-k2-0']['starts'], 1)


TERMINATED = {'exitCode': 78, 'reason': 'Error', 'signal': None, 'startedAt': '2026-11-26T04:00:00Z',
              'finishedAt': '2026-11-26T04:05:00Z'}


class Exits(Fake):
    """Fake kubectl whose api container restarts after the first sample, realtime fails to give its log."""

    def __init__(self):
        super().__init__({})
        self.calls = []
        self.samples = 0

    def __call__(self, *args, timeout=12):
        if args[:2] == ('get', 'pods'):
            self.samples += 1
            if self.samples == 2:
                api = self.pods[2]['status']['containerStatuses'][0]
                api.update(restartCount=1, lastState={'terminated': TERMINATED})
                rt = pod('realtime-0', 'node-a', {'app': 'rt'}, ['realtime'])
                rt['metadata']['uid'] = 'rt-uid'
                rt['status']['containerStatuses'][0].update(restartCount=2, lastState={'terminated': dict(TERMINATED, exitCode=1)})
                self.pods.append(rt)
        if args[0] == 'logs':
            self.calls.append(args)
            if args[1] == 'realtime-0':
                raise subprocess.CalledProcessError(1, 'kubectl', stderr='previous terminated container not found')
            return '2026-11-26T04:04:59Z fatal: exit 78\n'
        return super().__call__(*args, timeout=timeout)


class RestartCapture(Observer):
    def run_exits(self, samples=4, terminal_after=None):
        self.n = getattr(self, 'n', 0) + 1
        root = Path(self.tmp.name)/('exits%d' % self.n)
        self.last_case = None
        c = self.last_case = case(root, None)
        fake, clock = Exits(), Clock(samples)
        original = o.sample
        sleeps = []

        def no_slot(case_, kubectl, state):
            stages = case_.runtime/'stages.json'
            stages.write_text(json.dumps([{'stage': 'serving'}]))
            row = original(case_, kubectl, state)
            stages.write_text(json.dumps([{'stage': o.TRAFFIC}]))
            if terminal_after and fake.samples >= terminal_after:
                (case_.runtime/'terminal-pods.json').write_text('[]')
            return row
        o.sample = no_slot
        real_sleep = clock.sleep
        clock.sleep = lambda seconds: (sleeps.append(seconds), real_sleep(seconds))[1]
        try:
            o.observe(c, root/'out', interval=15, kubectl=fake, stop=lambda: clock.t >= samples * 15, clock=clock)
        finally:
            o.sample = original
        return root/'out', fake, sleeps

    def test_restart_saves_previous_log_and_last_termination_once(self):
        out, fake, _ = self.run_exits()
        rows = json.loads((out/'exits'/'exits.json').read_text())
        by = {r['container']: r for r in rows}
        self.assertEqual(sorted(by), ['api', 'realtime'])
        self.assertEqual(by['api']['lastTerminated']['exitCode'], 78)
        self.assertEqual(by['api']['lastTerminated']['reason'], 'Error')
        self.assertEqual((by['api']['previousSeenCount'], by['api']['restartCount']), (0, 1))
        self.assertIn('fatal: exit 78', (out/'exits'/by['api']['logFile']).read_text())
        self.assertEqual(by['realtime']['restartCount'], 2)
        self.assertEqual(by['realtime']['lastTerminated']['exitCode'], 1)
        self.assertIn('not found', by['realtime']['logErrorText'])
        self.assertNotIn('logFile', by['realtime'])
        # Once per rise, bounded in size, and the unchanged evaluators never asked.
        self.assertEqual(len(rows), 2)
        self.assertEqual(sorted(c[1] for c in fake.calls), ['api-5d-x', 'realtime-0'])
        for call in fake.calls:
            self.assertIn('--previous', call)
            self.assertIn('--limit-bytes=%d' % o.EXIT_LOG_BYTES, call)
        self.assertEqual(o.summarize(self.last_case, out)['containerExits'], rows)

    def test_exits_are_captured_without_a_metrics_api(self):
        # Kind has no Metrics API: `kubectl top` fails on every sample. The exit capture must not depend on it.
        original = Exits.__call__
        def no_metrics(fake, *args, timeout=12):
            if args[0] == 'top':
                raise subprocess.CalledProcessError(1, 'kubectl', stderr='Metrics API not available')
            return original(fake, *args, timeout=timeout)
        Exits.__call__ = no_metrics
        try:
            out, _, _ = self.run_exits()
        finally:
            Exits.__call__ = original
        rows = json.loads((out/'exits'/'exits.json').read_text())
        self.assertEqual(sorted(r['container'] for r in rows), ['api', 'realtime'])
        samples = [json.loads(line) for line in (out/'samples.jsonl').read_text().splitlines()]
        self.assertTrue(samples and all(r.get('podUsageError') == 'CalledProcessError' and 'error' not in r for r in samples))

    def test_no_restart_leaves_no_exit_files(self):
        c, out, fake = self.observe(None)
        self.assertFalse((out/'exits').exists())

    def test_samples_speed_up_once_the_controller_has_made_its_last_read(self):
        _, _, slow = self.run_exits()
        _, _, fast = self.run_exits(terminal_after=2)
        self.assertTrue(all(x > 14 for x in slow))
        self.assertIn(o.SWEEP_SECONDS, fast)
        self.assertLess(max(fast[-1:]), 15)


if __name__ == '__main__':
    unittest.main()


class Traffic(Fake):
    """A case in traffic: PostgreSQL and two evaluator ordinals; records every exec."""

    def __init__(self):
        super().__init__({})
        ev = {'app': 'ev', 'app.kubernetes.io/component': 'evaluator'}
        self.pods = [pod('evaluator-0', 'node-a', ev, ['evaluator']), pod('evaluator-1', 'node-a', ev, ['evaluator']),
                     pod('postgres-0', 'node-a', {'app': 'pg'}, ['postgres'])]
        self.execs = []

    def __call__(self, *args, timeout=12):
        if args[0] == 'exec':
            self.execs.append(args)
            return ''
        return super().__call__(*args, timeout=timeout)


class FakePrometheus:
    """Stands in for LocalPrometheus: answers each query from a table, records the bookend."""
    queries = []

    def __init__(self, archive):
        self.archive = archive

    def query(self, expr, at):
        FakePrometheus.queries.append((expr, at))
        if expr.startswith('max by (queryid, query)'):
            return [{'labels': {'queryid': '7', 'query': 'SELECT $1'}, 'value': 1.0}]
        if expr.startswith('topk(25, sum by (queryid) (increase(pg_stat_statements_seconds_total'):
            return [{'labels': {'queryid': '7'}, 'value': 2.5}]
        return [{'labels': {'pod': 'evaluator-0'}, 'value': 0.5}]

    def close(self):
        pass


class Capture(unittest.TestCase):
    def test_summarize_cli_selects_each_points_samples_snapshot_and_window(self):
        with tempfile.TemporaryDirectory() as temp:
            c = case(temp, None)
            out = Path(temp)
            points = ['small', 'larger', 'unfinished']
            (c.d/'lifecycle-input.json').write_text(json.dumps({'loadPoints':points}))
            measurements = {'byShard':[{'executorWindows':{'upload':{'executorStartMs':1000, 'steadyEndMs':3000}}}]}
            (c.d/'result.json').write_text(json.dumps({'points':[{'pointId':'small', 'measurements':measurements}]}))
            for point, start, end in [('small', .5, 4), ('larger', 5, 8)]:
                load = c.runtime/'points'/point/'packet/load'
                load.mkdir(parents=True)
                (load/'window.json').write_text(json.dumps({'loadStartedAt':start,'loadEndedAt':end}))
                (load/'metrics-snapshot.json').write_text(json.dumps({'verdict':'UNMEASURED','code':point}))
            samples = [{'at':f'1970-01-01T00:00:0{index}+00:00', 'stage':o.TRAFFIC,
                        'podUsage':[f'api-0 api {index}m 1Mi']} for index in range(1, 9)]
            (out/'samples.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in samples))
            result = json.loads(subprocess.check_output([sys.executable, '-B', o.__file__, 'summarize', c.d, out]))
            rows = result['points']
            self.assertEqual([row['pointId'] for row in rows], points)
            self.assertEqual([row['samples'] for row in rows], [2, 3, 0])
            self.assertEqual([row['window'] for row in rows],
                             ['k6 executor start to steady end', 'controller load window', 'UNMEASURED'])
            self.assertEqual([row['steadyContainerUsage']['api']['cpuMillicores']['median'] for row in rows[:2]],
                             [1.5, 6])
            self.assertEqual([row['prometheus']['reason'] for row in rows[:2]], points[:2])

    def test_traffic_samples_make_no_exec(self):
        # The hand capture (/proc threads, walsender, pg_stat_statements, slot) is retired on
        # Kubernetes: with the node's CPU model known, a traffic sample makes no exec at all.
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        c = case(tmp.name, None)
        out = Path(tmp.name)/'out'; out.mkdir()
        fake = Traffic()
        state = {'out': out, 'nodes': {'node-a': {'cpuModel': 'X'}}, 'followers': {}, 'cap': 1}
        rows = [o.sample(c, fake, state) for _ in range(4)]
        self.assertEqual(fake.execs, [])
        self.assertFalse(any(key in row for row in rows for key in ('threads', 'walsender', 'slot')))
        self.assertEqual(list(out.glob('pg_stat_statements-*.json')), [])

    def test_prometheus_figures_need_a_snapshot(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        c = case(tmp.name, None)
        self.assertEqual(o.prometheus_figures(c, 0, 1000, local=FakePrometheus)['verdict'], 'UNMEASURED')
        (c.d/'runtime'/'packet'/'load').mkdir(parents=True)
        (c.d/'runtime'/'packet'/'load'/'metrics-snapshot.json').write_text(json.dumps({'verdict': 'UNMEASURED', 'code': 'K8S_METRICS_SNAPSHOT_UNMEASURED'}))
        value = o.prometheus_figures(c, 0, 1000, local=FakePrometheus)
        self.assertEqual((value['verdict'], value['reason']), ('UNMEASURED', 'K8S_METRICS_SNAPSHOT_UNMEASURED'))

    def test_prometheus_figures_at_the_steady_bookends(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        c = case(tmp.name, None)
        (c.d/'runtime'/'packet'/'load').mkdir(parents=True)
        (c.d/'runtime'/'packet'/'load'/'metrics-snapshot.json').write_text(json.dumps({'verdict': 'OBSERVED', 'file': 'metrics-tsdb.tar', 'sha256': 'ab'}))
        # No k6 executor windows: the controller's load window is the bookend.
        (c.d/'runtime'/'packet'/'load'/'window.json').write_text(json.dumps({'loadStartedAt': 1000.0, 'loadEndedAt': 1600.5}))
        FakePrometheus.queries = []
        value = o.prometheus_figures(c, None, None, local=FakePrometheus)
        self.assertEqual(value['verdict'], 'OBSERVED')
        self.assertEqual(value['window'], {'basis': 'controller load window', 'startMs': 1000000.0, 'endMs': 1600500.0, 'seconds': 600})
        self.assertEqual({at for _, at in FakePrometheus.queries}, {1600.5})
        self.assertTrue(all('[600s]' in expr for expr, _ in FakePrometheus.queries))
        self.assertEqual(set(value['figures']), set(o.QUERIES) - {'statementText'})
        self.assertEqual(value['figures']['topStatementsSeconds'], [{'labels': {'queryid': '7'}, 'value': 2.5, 'query': 'SELECT $1'}])

    def test_writer_driven_summary_uses_api_writes_and_skips_cdc(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        baseline = case(tmp.name, None)
        out = Path(tmp.name)
        (out/'samples.jsonl').touch()
        (baseline.d/'binding-inputs.json').write_text(json.dumps({'inputTransport': 'writer-driven'}))
        c = o.Case(baseline.d)
        summary = o.summarize(c, out)
        self.assertNotIn('pgstreamDelivery', summary)
        packet = c.runtime/'packet'/'load'
        packet.mkdir(parents=True)
        (packet/'metrics-snapshot.json').write_text(json.dumps({'verdict': 'OBSERVED', 'file': 'metrics-tsdb.tar'}))
        FakePrometheus.queries = []
        figures = o.prometheus_figures(c, 0, 10000, local=FakePrometheus)['figures']
        self.assertIn('pendingOldestAgeMaxSeconds', figures)
        write_queries = [q for q, _ in FakePrometheus.queries if 'nightscout_http_request_seconds_count' in q]
        self.assertEqual(len(write_queries), 2)
        self.assertTrue(all('workload="api"' in q for q in write_queries))

