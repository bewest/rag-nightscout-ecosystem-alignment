"""The paid launcher takes a case file as its only input: admission, controller digest and pins derive from it.

Offline: renders the kept 3k paid case (requal-3k-20261206) with stand-in pins (core efc6b883b, controller 4dad79c4) and runs the
launcher's dry path. No provider, no cluster."""
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest

import case_file
import paid_launcher

HERE = Path(__file__).resolve().parent
CASES = HERE / 'rehearsal-cases'
# The kept paid case (contract C7(12): one requalification, kind shake-out then the 3k confirm) with its controller pin
# left out, so the stand-in controller below is the one supplied at render.
KEPT = json.loads((CASES / 'requal-3k-20261206.json').read_text())
KEPT['pins']['controllerImage'] = None
# Stand-in pins: the series pair whose derived checkouts are on this machine (core 420f91b11, deploy 8bfd04e); the bases render edge.rolePeers, which deploy since ff2e460 requires.
KEPT['pins']['core']['commit'] = '420f91b11cb1ca4bc937e152657dd1bb86ea4935'
KEPT['pins']['deploy']['commit'] = '8bfd04e488e1fb751b8a545d9d48c9c01e82039d'
A2 = Path(tempfile.mkdtemp()) / 'requal-3k-20261206.json'
A2.write_text(json.dumps(KEPT))
CTRL4 = 'sha256:4dad79c4e55cc36125a95651245b405ffa51e804e964161906e9e1515005dcfc'
CTRL1 = 'sha256:629f63f8b31b38cce025cec309aa1550c20d6c7aca9b03ab8772416eb0524567'
PY = '/usr/bin/python3'
# An admission.json written for another campaign (the first paid 10k attempt's, as it was).
ATTEMPT1_ADMISSION = {
    'campaign': 'b10nov25', 'caseName': 'ladder', 'namespacePrefix': 'ns-synth-', 'ownerLabel': 'fresh-10k-20261125',
    'context': 'do-sfo2-do-helloworld', 'appPool': 'b10nov25-app', 'pgPool': 'b10nov25-pg',
    'pgTaint': 'nominal-pg=only:NoSchedule', 'storeNamespace': 'b10nov25-store',
    'storeEndpoint': 'http://s3.b10nov25-store.svc.cluster.local:8333', 'storeBucket': 'b10nov25',
    'storeCapacityGiB': 64, 'pullSecret': 'registry-b10nov25', 'ceilingUsd': 20, 'appHourlyUsd': 0.75, 'pgHourlyUsd': 1.0,
    'appCount': 3, 'pgCount': 1, 'port': 18426}  # no shapes: attempt 1 predates them
NEEDS = [Path(json.loads(A2.read_text())['base']), Path(json.loads(A2.read_text())['pins']['builder']['receipt'])]


# A collect that fails once (a traceback on stderr, exit 1) and then prints its JSON report.
FLAKY_SCRIPT = """import sys, pathlib
m = pathlib.Path(sys.argv[1])
if not m.exists():
    m.write_text('x')
    print('Traceback: connection refused', file=sys.stderr)
    sys.exit(1)
print('{"collected": 1}')
"""


def labelled(case):
    """The labels build.sh sets on a controller image built for CASE's pins."""
    return lambda reference: {paid_launcher.PIN_LABELS[part]: case['pins'][part]['commit'] for part in ('core', 'deploy')}


def launcher(*args):
    done = subprocess.run([PY, '-B', str(HERE / 'paid_launcher.py'), *map(str, args)], capture_output=True, text=True, timeout=300)
    return done.returncode, done.stdout, done.stderr


def in_lane(lane, code, check=True):
    """Run code with the lane's own scripts on the path (fleet.py reads the lane's admission.json when imported)."""
    done = subprocess.run([PY, '-B', '-c', 'import sys, json; sys.path.insert(0, %r)\n%s' % (str(lane), code)],
                          capture_output=True, text=True, timeout=120, cwd=str(lane))
    if check and done.returncode:
        raise AssertionError(done.stderr[-2000:])
    return done


@unittest.skipUnless(all(p.is_file() for p in NEEDS), 'the kept paid case base manifest and builder receipt are not on this machine')
class PaidLauncher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.lane = cls.tmp / 'lane'
        # In process: the stand-in controller CTRL4 is not on this machine, so its labels are answered by a stub.
        cls.dry = 0, json.dumps(paid_launcher.dry(A2, cls.lane, CTRL4, labels=labelled(case_file.load(A2)))), ''

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def fresh(self, name):
        return self.tmp / name

    def test_dry_path_accepts_the_attempt_two_case(self):
        code, out, err = self.dry
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual((report['verdict'], report['campaign']), ('ACCEPT', 'rq3k'))
        self.assertTrue(report['controllerImage'].endswith(CTRL4))
        adm = json.loads((self.lane / 'admission.json').read_text())
        self.assertEqual((adm['appPool'], adm['pgPool'], adm['storeBucket']), ('rq3k-app', 'rq3k-pg', 'rq3k'))
        self.assertEqual(adm['pins']['core'], KEPT['pins']['core']['commit'])
        self.assertTrue((self.lane / 'run.py').is_file())

    def test_node_shapes_and_counts_come_from_the_case_file(self):
        adm = json.loads((self.lane / 'admission.json').read_text())
        self.assertEqual((adm['appShape'], adm['pgShape'], adm['appCount'], adm['pgCount']),
                         ('g-8vcpu-32gb', 'g-8vcpu-32gb', 4, 1))
        got = json.loads(in_lane(self.lane, 'import fleet; print(json.dumps(fleet.SHAPES))').stdout)
        self.assertEqual(got, {'rq3k-app': ['g-8vcpu-32gb', 4], 'rq3k-pg': ['g-8vcpu-32gb', 1]})
        changed = json.loads(A2.read_text())
        changed['launch'].update(appShape='g-16vcpu-64gb', appCount=2)
        path = self.fresh('shapes.json')
        path.write_text(json.dumps(changed))
        lane = self.fresh('l-shapes')
        code, _, err = launcher('prepare', path, lane, '--controller-image', CTRL4)
        self.assertEqual(code, 0, err)
        got = json.loads(in_lane(lane, 'import fleet; print(json.dumps(fleet.SHAPES))').stdout)
        self.assertEqual(got['rq3k-app'], ['g-16vcpu-64gb', 2])

    def test_attempt_one_admission_is_refused(self):
        stale = self.fresh('stale.json')
        stale.write_text(json.dumps(ATTEMPT1_ADMISSION))
        code, _, err = launcher('dry', A2, self.fresh('l-stale'), '--controller-image', CTRL4, '--admission', stale)
        self.assertEqual(code, 2)
        self.assertIn('ADMISSION_MISMATCH', err)

    def test_mismatched_controller_digest_is_refused(self):
        code, _, err = launcher('dry', A2, self.fresh('l-ctrl-bad'), '--controller-image', 'sha256:' + '0' * 64)
        # No digest in the case: whatever is supplied is the controller, and its labels are read from it (absent here).
        self.assertEqual((code, err.strip()), (2, 'CONTROLLER_PINS_MISMATCH:core'))
        # The same case with a controller already named, and a different one supplied.
        pinned = json.loads(A2.read_text())
        pinned['pins']['controllerImage'] = paid_launcher.controller_reference(CTRL4)
        path = self.fresh('pinned.json')
        path.write_text(json.dumps(pinned))
        code, _, err = launcher('dry', path, self.fresh('l-ctrl-2'), '--controller-image', CTRL1)
        self.assertEqual((code, err.strip()), (2, 'CONTROLLER_DIGEST_MISMATCH'))
        # An admission written for a different controller than the render.
        manifest = json.loads((self.lane / 'render/campaign.json').read_text())
        case = paid_launcher.load_case(A2, CTRL4)
        adm = json.loads((self.lane / 'admission.json').read_text())
        paid_launcher.check_admission(adm, case, manifest)
        adm['controllerImage'] = paid_launcher.controller_reference(CTRL1)
        with self.assertRaisesRegex(paid_launcher.Refused, 'ADMISSION_MISMATCH:controllerImage'):
            paid_launcher.check_admission(adm, case, manifest)
        with self.assertRaisesRegex(paid_launcher.Refused, 'CONTROLLER_DIGEST_MISMATCH'):
            paid_launcher.check_case(self.lane / 'render', manifest, adm)
        with self.assertRaisesRegex(paid_launcher.Refused, 'CONTROLLER_IMAGE_REFERENCE'):
            paid_launcher.controller_reference('sha256:abc')

    def test_a_controller_built_for_other_pins_is_refused(self):
        # The dry run refuses what would fail on the fleet (execution log, "Ruling, fixture identity is the data spec",
        # item 4: the controller is selected by its commits).
        case = paid_launcher.load_case(A2, CTRL4)
        paid_launcher.check_controller_pins(case, labelled(case))
        for part in ('core', 'deploy'):
            other = dict(labelled(case)(None), **{paid_launcher.PIN_LABELS[part]: '0' * 40})
            with self.subTest(part=part), self.assertRaisesRegex(paid_launcher.Refused, 'CONTROLLER_PINS_MISMATCH:' + part):
                paid_launcher.check_controller_pins(case, lambda ref: other)
        with self.assertRaisesRegex(paid_launcher.Refused, 'CONTROLLER_PINS_MISMATCH:core'):
            paid_launcher.check_controller_pins(case, lambda ref: {})   # an image without the labels

    def test_missing_case_and_missing_controller_are_refused(self):
        code, _, err = launcher('dry', self.fresh('nope.json'), self.fresh('l-missing'), '--controller-image', CTRL4)
        self.assertEqual((code, err.strip()), (2, 'CASE_MISSING'))
        self.assertFalse(self.fresh('l-missing').exists())
        code, _, err = launcher('dry', A2, self.fresh('l-nocontroller'))
        self.assertEqual((code, err.strip()), (2, 'CONTROLLER_IMAGE_REQUIRED'))

    def test_a_used_lane_is_refused(self):
        code, _, err = launcher('prepare', A2, self.lane, '--controller-image', CTRL4)
        self.assertEqual((code, err.strip()), (2, 'LANE_NOT_FRESH'))

    def test_the_launch_scripts_name_no_attempt_one_file(self):
        for name in paid_launcher.SCRIPTS:
            text = (self.lane / name).read_text()
            for stale in ('controller-load-only-final', 'b10nov25', '629f63f8', '5k-render-20261125', '5k-campaign-20261125',
                          '10k-fresh-live-20261125/'):
                self.assertNotIn(stale, text.replace('b5nov25', '') if name == 'prepull-template.json' else text, name + ' ' + stale)

    # Store readiness: the store answers, not just the port.
    def test_the_store_tunnel_check_needs_an_answer_not_an_open_port(self):
        silent = socket.socket()
        silent.bind(('127.0.0.1', 0))
        silent.listen(8)   # accepts TCP connections in the kernel, never answers: kubectl before the store is up
        self.addCleanup(silent.close)
        port = silent.getsockname()[1]
        lane = self.fresh('l-port')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        admission = json.loads((lane / 'admission.json').read_text())
        admission['port'] = port
        (lane / 'admission.json').write_text(json.dumps(admission))
        done = in_lane(lane, 'import run; print(json.dumps([run.port_in_use(), run.rehearse.store_answers(run.C["port"])]))')
        self.assertEqual(json.loads(done.stdout), [True, False])

    # IN-CLUSTER-OPS (2026-12-05): no forward is held during the load. Each step that needs the store opens its own,
    # closes it after, and a forward or step that fails is asked again with a fresh one until the step's deadline.
    def test_each_store_step_opens_and_closes_its_own_forward_and_is_asked_again_until_its_deadline(self):
        code = '''
import run
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 2, tzinfo=timezone.utc)
clock = [t0]
def now(): return clock[0]
def sleep(s): clock[0] += timedelta(seconds=s)
events = []
class F:
    def __init__(self, answers): self.answers = answers
    def ensure(self):
        events.append('open')
        if not self.answers:
            raise RuntimeError('STORE_FORWARD_NOT_READY')
    def stop(self): events.append('close')
answers = iter([False, False, False, True])
out = {}
out['opened_after_three'] = [run.with_store(lambda: 'done', t0 + timedelta(minutes=30), sleep=sleep, now=now,
                                            opener=lambda: F(next(answers))), (now() - t0).seconds, events[:]]
events.clear(); calls = []
def flaky():
    calls.append(1)
    if len(calls) == 1:
        raise RuntimeError('step lost')
    return 'done'
out['step_asked_again'] = [run.with_store(flaky, t0 + timedelta(hours=1), sleep=sleep, now=now, opener=lambda: F(True)), events[:]]
events.clear(); calls.clear()
try:
    run.with_store(flaky, t0 + timedelta(hours=1), repeat=False, sleep=sleep, now=now, opener=lambda: F(True))
    out['once'] = 'no error'
except RuntimeError as e:
    out['once'] = [str(e), events[:]]
clock[0] = t0
try:
    run.with_store(lambda: 'never', t0 + timedelta(seconds=60), repeat=False, sleep=sleep, now=now, opener=lambda: F(False))
    out['deadline'] = 'no error'
except RuntimeError as e:
    out['deadline'] = [str(e), (now() - t0).seconds]
print(json.dumps(out))
'''
        got = json.loads(in_lane(self.lane, code).stdout)
        self.assertEqual(got['opened_after_three'], ['done', 70, ['open', 'close'] * 4])   # back-off 10, 20, 40
        self.assertEqual(got['step_asked_again'], ['done', ['open', 'close'] * 2])
        self.assertEqual(got['once'], ['step lost', ['open', 'close']])        # apply: never repeated
        self.assertEqual(got['deadline'][0], 'STORE_FORWARD_NOT_READY')
        self.assertGreaterEqual(got['deadline'][1], 60)

    def test_red_the_load_is_watched_with_kubectl_and_no_forward_opens_until_the_controller_ended(self):
        code = '''
import run, subprocess
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 3, tzinfo=timezone.utc)
clock = [t0]
run.fleet.now = lambda: clock[0]
run.fleet.stamp = lambda: clock[0].isoformat()
run.time.sleep = lambda s: clock.__setitem__(0, clock[0] + timedelta(seconds=s))
run.fleet.read = lambda name: ({'retireAt': (t0 + timedelta(hours=5)).isoformat()} if name == 'armed.json'
                               else {'kept': [], 'failures': [], 'pending': [], 'collected': {run.C['caseName']: 'scored'}})
run.fleet.save = lambda name, value: None
class P:
    def poll(self): return None
    def terminate(self): pass
    def wait(self, timeout=None): pass
run.start_observer = lambda: P()
run.observe_custody = lambda: True
events, polls = [], []
class F:
    def ensure(self): events.append(('open', len(polls)))
    def stop(self): events.append(('close', len(polls)))
run.forward = lambda: F()
def cmd(argv, timeout=90):
    if 'job' in argv:
        polls.append(argv)
        if len(polls) == 2:
            raise subprocess.CalledProcessError(1, argv)   # an API blip, or the workstation off the network
        done = len(polls) >= 5
        return json.dumps({'status': {'conditions': [{'type': 'Complete', 'status': 'True'}] if done else []}})
    return json.dumps({run.C['caseName']: {'state': 'scored'}})
run.fleet.cmd = cmd
run.do = lambda *a, **k: None
print(json.dumps({'result': run.collect('m'), 'events': events, 'polls': len(polls)}))
'''
        lane = self.fresh('l-no-held-forward')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        got = json.loads(in_lane(lane, code).stdout)
        self.assertEqual(got['result'], 'scored')
        self.assertEqual(got['polls'], 5)
        # Forwards open only after the fifth poll saw the Job complete: status, collect, close, each opened and closed.
        self.assertEqual(got['events'], [['open', 5], ['close', 5]] * 3)

    def test_an_api_blip_in_the_custody_read_is_asked_again_and_a_custody_mismatch_still_ends_the_run(self):
        # r6c3k (2026-12-04) ended at 02:52Z on one `kubectl get pv` EOF inside close_resources.observe(), unretried.
        code = '''
import run, subprocess
calls = []
def blip():
    calls.append(1)
    raise subprocess.CalledProcessError(1, ['kubectl', 'get', 'pv'])
run.close_resources.observe = blip
out = {'blip': run.observe_custody(), 'calls': len(calls)}
def mismatch():
    raise AssertionError('Unexpected snapshot custody on fresh COPY')
run.close_resources.observe = mismatch
try:
    run.observe_custody(); out['mismatch'] = 'swallowed'
except AssertionError as e:
    out['mismatch'] = str(e)
run.close_resources.observe = lambda: None
out['ok'] = run.observe_custody()
src = open(run.__file__).read()
body = src[src.index('def collect(manifest):'):]
out['loop_uses_helper'] = 'observe_custody()' in body and 'close_resources.observe()' not in body
print(json.dumps(out))
'''
        got = json.loads(in_lane(self.lane, code).stdout)
        self.assertEqual(got['blip'], False)
        self.assertEqual(got['calls'], 1)
        self.assertEqual(got['mismatch'], 'Unexpected snapshot custody on fresh COPY')
        self.assertEqual(got['ok'], True)
        self.assertTrue(got['loop_uses_helper'])
        self.assertTrue((self.lane/'api-blips.jsonl').exists())

    # Rescue opens its own bounded forward and never holds up retirement; resume re-attaches idempotently; timers persist.
    def test_rescue_uses_its_own_forward_and_records_lost_evidence_when_the_copy_fails(self):
        code = '''
import run
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 2, tzinfo=timezone.utc)
saved, events = {}, []
run.fleet.now = lambda: t0
run.fleet.stamp = lambda: 'T'
run.fleet.read = lambda name: {'retireAt': (t0 + timedelta(minutes=30)).isoformat()}
run.fleet.save = lambda name, value: saved.__setitem__(name, value)
class T:
    def stop(self): events.append('stop')
    def ensure(self): events.append('open')
run.forward = lambda: T()
out = {}
run.do = lambda *a, **k: events.append('copy')
run.rescue_before_retire('o')
out['ok'] = [events[:], sorted(saved)]
events.clear(); saved.clear()
def failing(*a, **k): raise TimeoutError('slow')
run.do = failing
run.rescue_before_retire('o')          # does not raise: retirement goes on
out['lost'] = [events[:], sorted(saved)]
print(json.dumps(out))
'''
        got = json.loads(in_lane(self.lane, code).stdout)
        self.assertEqual(got['ok'][0], ['open', 'copy', 'stop'])
        self.assertEqual(got['ok'][1], ['evidence-rescue.json'])
        self.assertEqual(got['lost'][0], ['open', 'stop'])
        self.assertEqual(got['lost'][1], ['emergency-pickup-error.json', 'evidence-lost.json'])

    def test_resume_refuses_an_unapplied_run_and_otherwise_attends_without_applying_and_concludes(self):
        code = '''
import run
from pathlib import Path
out = {}
run.preflight = lambda o: {'caseDeadlineSeconds': 100}
calls = []
run.attend = lambda o, m, d, apply: calls.append(('attend', apply)) or 'scored'
run.conclude = lambda c, manifest=None: calls.append(('conclude', c.isoformat()))
run.fleet.read = lambda name: {'cutoffUtc': '2026-12-02T20:00:00+00:00'}
D = run.D
for name in ('armed.json', 'apply.log', 'observation-ended'):
    (D / name).unlink(missing_ok=True)
try:
    run.resume(Path('r'))
    out['unapplied'] = 'no error'
except AssertionError as e:
    out['unapplied'] = str(e)
(D / 'armed.json').write_text('{}'); (D / 'apply.log').write_text(''); (D / 'observation-ended').write_text('')
out['result'] = run.resume(Path('r'))
out['calls'] = calls
out['marker_removed'] = not (D / 'observation-ended').exists()
print(json.dumps(out))
'''
        lane = self.fresh('l-resume')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        got = json.loads(in_lane(lane, code).stdout)
        self.assertEqual(got['unapplied'], 'RESUME_RUN_NOT_APPLIED')
        self.assertEqual(got['result'], 'scored')
        self.assertEqual(got['calls'], [['attend', False], ['conclude', '2026-12-02T20:00:00+00:00']])
        self.assertTrue(got['marker_removed'])

    # PAID-PATH-SMOKE review: a resume joins a case already running. The before-apply window check (the whole case must
    # fit before retirement) refused any resume later than the arming margin, and the refusal ran rescue and retirement.
    def test_before_apply_the_store_wait_is_bounded_and_a_resume_opens_no_forward(self):
        code = '''
import run
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 3, tzinfo=timezone.utc)
armed = {'retireAt': (t0 + timedelta(hours=5)).isoformat()}
run.fleet.now = lambda: t0
run.fleet.read = lambda name: armed
run.fleet.active_timer = lambda suffix: True
seen = []
def with_store(step, give_up, repeat=True, **k):
    seen.append([(give_up - t0).total_seconds(), repeat])
    raise RuntimeError('STORE_FORWARD_NOT_READY')
run.with_store = with_store
run.collect = lambda manifest: 'scored'
run.rescue_before_retire = lambda out: None
out = []
for apply in (True, False):
    try:
        out.append(run.attend('o', 'm', 100, apply=apply))
    except RuntimeError as e:
        out.append(str(e))
print(json.dumps([seen, out]))
'''
        lane = self.fresh('l-first-answer')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        self.assertEqual(json.loads(in_lane(lane, code).stdout),
                         [[[600.0, False]], ['STORE_FORWARD_NOT_READY', 'scored']])

    def test_a_resume_mid_run_attends_while_the_timers_are_armed_and_apply_still_needs_the_whole_window(self):
        code = '''
import run
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 3, tzinfo=timezone.utc)
deadline = 8786
armed = {'retireAt': (t0 + timedelta(seconds=deadline + run.PICKUP_SECONDS + 600)).isoformat()}
clock = [t0 + timedelta(minutes=30)]                  # the launcher was killed 30 min into the load
run.fleet.now = lambda: clock[0]
run.fleet.read = lambda name: armed
run.fleet.active_timer = lambda suffix: True
calls = []
run.do = lambda log, *a, **k: calls.append(log)
run.collect = lambda manifest: 'scored'
run.rescue_before_retire = lambda out: calls.append('rescue')
out = {}
try:
    out['resume'] = run.attend('o', 'm', deadline, apply=False)
except ValueError as e:
    out['resume'] = str(e)
out['resume_calls'] = calls[:]
calls.clear()
try:
    out['apply'] = run.attend('o', 'm', deadline, apply=True)
except ValueError as e:
    out['apply'] = str(e)
out['apply_calls'] = calls[:]
calls.clear()
clock[0] = datetime.fromisoformat(armed['retireAt'])   # retirement time reached: a resume no longer attends
try:
    out['late'] = run.attend('o', 'm', deadline, apply=False)
except ValueError as e:
    out['late'] = str(e)
run.fleet.active_timer = lambda suffix: suffix != 'hardstop'
clock[0] = t0 + timedelta(minutes=30)
try:
    out['disarmed'] = run.attend('o', 'm', deadline, apply=False)
except ValueError as e:
    out['disarmed'] = str(e)
print(json.dumps(out))
'''
        lane = self.fresh('l-resume-window')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        got = json.loads(in_lane(lane, code).stdout)
        self.assertEqual((got['resume'], got['resume_calls']), ('scored', []))
        self.assertEqual((got['apply'], got['apply_calls']), ('RETIREMENT_WINDOW_TOO_SHORT', ['rescue']))
        self.assertEqual(got['late'], 'RETIREMENT_WINDOW_TOO_SHORT')
        self.assertEqual(got['disarmed'], 'RETIREMENT_TIMERS_NOT_ACTIVE')

    # PAID-PATH-SMOKE review: a report asked again (a failed attempt, or a resume) appended to the same log, so the
    # report read back was not JSON.
    def test_a_report_asked_twice_reads_the_last_attempt(self):
        code = '''
import run, sys
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 3, tzinfo=timezone.utc)
run.fleet.now = lambda: t0
class T:
    def ensure(self): pass
    def stop(self): pass
flaky = run.D / 'flaky.py'
flaky.write_text(FLAKY)
marker = run.D / 'flaky.marker'
marker.unlink(missing_ok=True)
(run.D / 'collect.log').unlink(missing_ok=True)
got = run.report(t0 + timedelta(minutes=10), 'collect.log', [sys.executable, str(flaky), str(marker)], 30,
                 sleep=lambda s: None, opener=T)
print(json.dumps({'report': got, 'kept': sorted(p.name for p in run.D.glob('collect.log*'))}))
'''.replace('FLAKY', repr(FLAKY_SCRIPT))
        lane = self.fresh('l-report')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        got = json.loads(in_lane(lane, code).stdout)
        self.assertEqual(got['report'], {'collected': 1})
        self.assertEqual(got['kept'], ['collect.log', 'collect.log.1'])   # the failed attempt is kept beside it

    # PAID-PATH-SMOKE review: after `kill -9` of the launcher its workstation observer lived on, and `resume` (which removes
    # observation-ended) started a second one beside it. The observer now dies with the launcher.
    def test_the_workstation_observer_dies_with_the_launcher(self):
        code = '''
import run
seen = {}
class P:
    def __init__(self, argv, **kw): seen.update(argv=[str(a) for a in argv], preexec=kw.get('preexec_fn'))
run.subprocess.Popen = P
run.start_observer()
print(json.dumps({'observer': seen['argv'][-1].endswith('observe-case.py'),
                  'dies_with_parent': seen['preexec'] is run.rehearse.die_with_parent}))
'''
        lane = self.fresh('l-observer')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        got = json.loads(in_lane(lane, code).stdout)
        self.assertEqual(got, {'observer': True, 'dies_with_parent': True})

    def test_retire_and_hard_stop_timers_are_persistent(self):
        code = '''
import fleet
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 2, tzinfo=timezone.utc)
argvs = []
fleet.baseline = lambda: None
fleet.now = lambda: t0
fleet.read = lambda name: {'rates': {n: 0.1 for n in fleet.SHAPES}}
fleet.save = lambda name, value: None
fleet.cmd = lambda argv, timeout=90: argvs.append(argv) or ''
fleet.active_timer = lambda suffix: True
fleet.arm((t0 + timedelta(hours=3)).isoformat())
print(json.dumps([a for a in argvs if a[0] == 'systemd-run']))
'''
        lane = self.fresh('l-timers')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        rows = json.loads(in_lane(lane, code).stdout.strip().splitlines()[-1])
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIn('--timer-property=Persistent=true', row)

    # Retirement timers: the arithmetic attempt 1 used (offline-controls/red-green.log) and the arming.
    def test_timers_active_with_room_pass_and_each_defect_is_refused(self):
        code = '''
from datetime import datetime, timedelta, timezone
import case_checks
now = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)
armed = {'retireAt': (now + timedelta(seconds=13526 + 1200 - 300 + 301)).isoformat()}
def run(active, armed, deadline=13526 + 1200 - 300):
    try:
        case_checks.check_timers(lambda s: active[s], armed, now, deadline)
        return 'PASS'
    except ValueError as e:
        return str(e)
both = {'retire': True, 'hardstop': True}
print(json.dumps([run(both, armed), run({'retire': True, 'hardstop': False}, armed),
                  run({'retire': False, 'hardstop': True}, armed),
                  run(both, {'retireAt': (now + timedelta(seconds=13526 + 1200 - 300 + 300)).isoformat()})]))
'''
        got = json.loads(in_lane(self.lane, code).stdout)
        self.assertEqual(got, ['PASS', 'RETIREMENT_TIMERS_NOT_ACTIVE', 'RETIREMENT_TIMERS_NOT_ACTIVE', 'RETIREMENT_WINDOW_TOO_SHORT'])

    def test_arming_sets_both_timers_and_refuses_a_bad_window_or_budget(self):
        lane = self.fresh('l-arm')
        shutil.copytree(self.lane, lane, ignore=shutil.ignore_patterns('render'))
        code = '''
from datetime import datetime, timedelta, timezone
import fleet
calls = []
fleet.baseline = lambda: None
fleet.C['ceilingUsd'] = 25   # the budget these rates (four app nodes, one PostgreSQL node) and windows are judged against
fleet.save('opening.json', {'rates': {fleet.C['appPool']: 0.75, fleet.C['pgPool']: 1.0}})
def cmd(args, timeout=90):
    calls.append(args)
    return 'active\\n' if args[:2] == ['systemctl', '--user'] else ''
fleet.cmd = cmd
def arm(delta):
    for name in ('armed.json',):
        (fleet.D / name).unlink(missing_ok=True)
    calls.clear()
    try:
        fleet.arm((datetime.now(timezone.utc) + delta).isoformat())
        return 'ARMED'
    except AssertionError:
        return 'REFUSED'
out = {'ok': arm(timedelta(hours=5))}
armed = fleet.read('armed.json')
timers = [c for c in calls if c[0] == 'systemd-run']
hard = datetime.fromisoformat(armed['absenceBy'])
out['retire'] = (hard - datetime.fromisoformat(armed['retireAt'])).total_seconds()
out['backup'] = (hard - datetime.fromisoformat(armed['backupAt'])).total_seconds()
out['actions'] = [t[-1] for t in timers]
out['cost'] = round(armed['maxFleetUsdWithReserve'], 4)
fleet.C['ceilingUsd'] = 200   # so only the armed-window cap (30 h) can refuse 30 h 10 min
out['too_long'] = arm(timedelta(hours=30, minutes=10))
out['longest'] = arm(timedelta(hours=29, minutes=55))
out['too_short'] = arm(timedelta(minutes=110))
fleet.C['ceilingUsd'] = 15
out['over_budget'] = arm(timedelta(hours=5))
print(json.dumps(out))
'''
        got = json.loads(in_lane(lane, code).stdout.strip().splitlines()[-1])
        self.assertEqual((got['ok'], got['retire'], got['backup'], got['actions']),
                         ('ARMED', 1800, 900, ['teardown', 'retire-pools']))
        self.assertAlmostEqual(got['cost'], 5 * 4.0 + 1.5, places=2)
        self.assertEqual((got['too_long'], got['too_short'], got['over_budget']), ('REFUSED', 'REFUSED', 'REFUSED'))
        self.assertEqual(got['longest'], 'ARMED')


SMOKE = CASES / 'r6-shakeout-200-prepaid.json'   # the kept prepaid case


@unittest.skipUnless(SMOKE.is_file() and Path(json.loads(SMOKE.read_text())['base']).is_file(),
                     'the survival base manifest is not on this machine')
class SmokeLane(unittest.TestCase):
    """The no-spend smoke entry (paid_launcher.py smoke): the provider is the doctl stub, and a smoke lane never launches."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.lane = cls.tmp / 'smoke'
        cls.adm = paid_launcher.prepare_smoke(SMOKE, cls.lane, 'ctx', 18433)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_provider_is_the_stub_which_lists_nothing_and_refuses_every_change(self):
        code = """
import fleet, subprocess
out = {'do': fleet.DO[-1].endswith('doctl_stub.py'), 'pools': fleet.pools()}
for argv in (fleet.POOL + ['create', 'x'], fleet.POOL + ['delete', 'x', 'id', '--force'],
             fleet.DO + ['compute', 'droplet', 'delete', '1', '--force'], fleet.DO + ['registry', 'docker-config']):
    out.setdefault('refused', []).append(subprocess.run(argv, capture_output=True).returncode)
out['retire'] = fleet.retire_pool(fleet.C['appPool']) if (fleet.D / 'armed.json').exists() else None
print(json.dumps(out))
"""
        got = json.loads(in_lane(self.lane, code).stdout)
        self.assertEqual(got, {'do': True, 'pools': [], 'refused': [3, 3, 3, 3], 'retire': None})
        self.assertEqual((self.adm['appCount'], self.adm['pgCount'], self.adm['appHourlyUsd'], self.adm['port']), (0, 0, 0.0, 18433))

    def test_a_smoke_lane_never_launches_and_a_paid_case_or_the_paid_port_is_refused(self):
        done = in_lane(self.lane, "import run\ntry:\n    run.run(None, None)\nexcept AssertionError as e:\n    print(e)")
        self.assertEqual(done.stdout.strip(), 'SMOKE_LANE_IS_NOT_A_LAUNCH')
        with self.assertRaises(paid_launcher.Refused):
            paid_launcher.prepare_smoke(SMOKE, self.tmp / 'paidport', 'ctx', 18426)
        if A2.is_file():
            with self.assertRaises(paid_launcher.Refused):
                paid_launcher.prepare_smoke(A2, self.tmp / 'paidcase', 'ctx', 18433)


class StoreAnswers(unittest.TestCase):
    def test_http_answer_or_refusal_is_ready_and_a_dead_or_silent_port_is_not(self):
        import io
        import urllib.error
        import rehearse

        def opener(result):
            def urlopen(url, timeout):
                if isinstance(result, Exception):
                    raise result
                return io.BytesIO()
            return urlopen
        self.assertTrue(rehearse.store_answers(1, opener(None)))
        self.assertTrue(rehearse.store_answers(1, opener(urllib.error.HTTPError('u', 403, 'denied', {}, None))))
        self.assertFalse(rehearse.store_answers(1, opener(ConnectionRefusedError())))
        self.assertFalse(rehearse.store_answers(1, opener(urllib.error.URLError('reset'))))


if __name__ == '__main__':
    unittest.main()
