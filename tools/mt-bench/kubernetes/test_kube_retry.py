"""kube_retry: a read-only kubectl call lost to one transient transport error is asked again; anything else is not.
Also the paid launcher's store tunnel (rehearse.Forward.keep): a forward that ended is restarted, bounded."""
import subprocess
import unittest

import kube_retry
import rehearse

KUBE = ['kubectl', '--context', 'c', '-n', 'ns']


class Fake:
    """A fake kubectl: one scripted (returncode, stdout, stderr) per call."""
    def __init__(self, *script):
        self.script, self.calls = list(script), 0

    def __call__(self, argv, **kwargs):
        self.calls += 1
        code, out, err = self.script.pop(0)
        return subprocess.CompletedProcess(argv, code, out, err)


class Retry(unittest.TestCase):
    def go(self, fake, args, **kw):
        slept = []
        done = kube_retry.run(KUBE + args, runner=fake, sleep=slept.append, capture_output=True, **kw)
        return done, slept

    def test_one_eof_then_success_passes(self):
        fake = Fake((1, b'', b'Unable to connect to the server: EOF\n'), (0, b'{}', b''))
        done, slept = self.go(fake, ['get', 'job', 'bulk-fixture', '-o', 'json'], check=True)
        self.assertEqual((done.stdout, fake.calls, slept), (b'{}', 2, [4]))

    def test_each_transient_message_is_retried(self):
        for text in (b'Unable to connect to the server: EOF', b'dial tcp: connect: connection refused',
                     b'read tcp: i/o timeout', b'net/http: TLS handshake timeout',
                     b'Error from server (ServiceUnavailable): the server is currently unable',
                     b'Error from server (TooManyRequests): slow down', b'Error from server (InternalError): boom'):
            fake = Fake((1, b'', text), (0, b'ok', b''))
            self.assertEqual(self.go(fake, ['logs', 'job/x'])[0].stdout, b'ok', text)

    def test_non_transient_error_fails_at_once(self):
        fake = Fake((1, b'', b'Error from server (NotFound): jobs.batch "bulk-fixture" not found\n'))
        with self.assertRaises(subprocess.CalledProcessError):
            self.go(fake, ['get', 'job', 'bulk-fixture'], check=True)
        self.assertEqual(fake.calls, 1)

    def test_a_write_is_never_repeated(self):
        for verb in ('create', 'delete', 'exec', 'annotate', 'patch'):
            fake = Fake((1, b'', b'Unable to connect to the server: EOF'))
            done, slept = self.go(fake, [verb, 'x'])
            self.assertEqual((done.returncode, fake.calls, slept), (1, 1, []), verb)

    def test_an_exec_marked_read_is_repeated_on_tunnel_errors_and_an_unmarked_one_is_not(self):
        for text in (b'Error from server: error dialing backend: EOF',
                     b'Error from server: error dialing backend: dial tcp 10.0.0.1:10250: i/o timeout',
                     b'error: error sending request: Post "https://x/api/v1/namespaces/n/pods/p/exec": net/http: TLS handshake timeout',
                     b'error: unable to upgrade connection: unable to read error from server response',
                     b'Error from server: currently no tunnels available: x'):
            fake = Fake((1, b'', text), (0, b'roster', b''))
            done, slept = self.go(fake, ['exec', 'reader', '-c', 'reader', '--', 'node', '-e', 'x'], read=True)
            self.assertEqual((done.stdout, fake.calls, slept), (b'roster', 2, [4]), text)
            fake = Fake((1, b'', text))
            self.assertEqual((self.go(fake, ['exec', 'reader', '--', 'node'])[0].returncode, fake.calls), (1, 1), text)

    def test_a_marked_exec_that_fails_for_another_reason_is_not_repeated(self):
        fake = Fake((1, b'', b'Error from server (NotFound): pods "reader" not found'))
        with self.assertRaises(subprocess.CalledProcessError):
            self.go(fake, ['exec', 'reader', '--', 'node'], read=True, check=True)
        self.assertEqual(fake.calls, 1)

    def test_apply_is_repeated_and_the_verb_follows_option_values(self):
        self.assertEqual(kube_retry.verb(['/bin/kubectl', '--context', 'get', '-n', 'logs', 'apply', '-f', '-']), 'apply')
        fake = Fake((1, b'', b'Unable to connect to the server: EOF'), (0, b'', b''))
        self.assertEqual(self.go(fake, ['apply', '-f', '-'])[0].returncode, 0)

    def test_bounded_five_tries_over_sixty_seconds_then_the_error_is_raised(self):
        eof = (1, b'', b'Unable to connect to the server: EOF')
        fake = Fake(*[eof] * 5)
        with self.assertRaises(subprocess.CalledProcessError):
            self.go(fake, ['get', 'pods'], check=True)
        self.assertEqual(fake.calls, 5)
        self.assertEqual(sum(kube_retry.PAUSES), 60)

    def test_the_callers_time_left_ends_the_retrying(self):
        fake = Fake((1, b'', b'Unable to connect to the server: EOF'))
        done, slept = self.go(fake, ['get', 'pods'], left=lambda: 3)
        self.assertEqual((done.returncode, fake.calls, slept), (1, 1, []))

    def test_check_output_returns_stdout_after_a_retry(self):
        seen = []
        fake = Fake((1, b'', b'EOF'), (0, b'uid', b''))
        out = kube_retry.check_output(KUBE + ['get', 'pod', 'x'], runner=lambda a, **k: seen.append(k) or fake(a, **k),
                                      sleep=lambda s: None)
        self.assertEqual(out, b'uid')


class Tunnel(unittest.TestCase):
    class Proc:
        def __init__(self, alive):
            self.alive = alive

        def poll(self):
            return None if self.alive else 1

        def terminate(self):
            self.alive = False

        def wait(self, timeout=None):
            pass

    def test_a_forward_that_ended_is_started_again_on_the_same_port(self):
        argvs, procs = [], iter([self.Proc(True)])
        f = rehearse.Forward('ctx', 'ns', 18426, spawn=lambda argv, out: argvs.append(argv) or next(procs),
                             probe=lambda: True, sleep=lambda s: None, seconds=60)
        f.process = self.Proc(False)
        f.ensure()
        self.assertEqual((f.starts, len(argvs), f.alive()), (1, 1, True))
        self.assertIn('18426:8333', argvs[0])
        f.ensure()
        self.assertEqual(f.starts, 1)

    def test_fails_only_when_it_cannot_come_back(self):
        f = rehearse.Forward('ctx', 'ns', 1, spawn=lambda argv, out: self.Proc(False), probe=lambda: False,
                             sleep=lambda s: None, seconds=60)
        f.process = self.Proc(False)
        with self.assertRaisesRegex(RuntimeError, 'STORE_FORWARD_NOT_READY'):
            f.ensure()
        self.assertEqual(f.starts, 30)


class Through(unittest.TestCase):
    """rehearse.through_forward: each campaign.py call has its own forward; a call lost to a killed one is asked again."""
    class F:
        def __init__(self):
            self.process, self.up, self.ensured, self.stopped = object(), False, 0, 0

        def alive(self):
            return self.up

        def ensure(self):
            self.ensured += 1
            self.up = True

        def stop(self):
            self.stopped += 1
            self.up = False

    def test_status_is_repeated_after_the_tunnel_is_restored_and_apply_is_not(self):
        f, seen = self.F(), []

        def run(argv, data=None, env=None):
            seen.append(argv[3])
            if len(seen) == 2:
                f.up = False
                raise RuntimeError('STEP_FAILED')
            return 'ok'
        sh = rehearse.through_forward(run, f)
        self.assertEqual(sh(['py', '-B', 'campaign.py', 'status', 'm']), 'ok')   # ensure, call 1
        self.assertEqual(sh(['py', '-B', 'campaign.py', 'status', 'm']), 'ok')   # call 2 fails, ensure, call 3
        self.assertEqual(seen, ['status'] * 3)
        # IN-CLUSTER-OPS: each call opens its own forward and leaves none open after it.
        self.assertEqual((f.ensured, f.up), (3, False))
        calls = []

        def broken(argv, data=None, env=None):
            calls.append(1)
            f.up = False
            raise RuntimeError('STEP_FAILED')
        with self.assertRaises(RuntimeError):
            rehearse.through_forward(broken, f)(['py', '-B', 'campaign.py', 'apply', 'm'])
        self.assertEqual(len(calls), 1)

    def test_a_failure_with_the_tunnel_up_is_raised_at_once(self):
        f = self.F()
        f.up = True
        calls = []

        def broken(argv, data=None, env=None):
            calls.append(1)
            raise RuntimeError('STEP_FAILED')
        with self.assertRaises(RuntimeError):
            rehearse.through_forward(broken, f)(['py', '-B', 'campaign.py', 'collect', 'm'])
        self.assertEqual(len(calls), 1)


class Inject(unittest.TestCase):
    def test_the_survival_shim_answers_with_eof_n_times_and_the_call_then_succeeds(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'inject')
            open(path, 'w').write('2')
            os.environ['NS_KUBE_RETRY_INJECT'] = path
            self.addCleanup(os.environ.pop, 'NS_KUBE_RETRY_INJECT')
            fake = Fake((0, b'real', b''))
            slept = []
            done = kube_retry.run(KUBE + ['get', 'job', 'x'], runner=fake, sleep=slept.append, capture_output=True, check=True)
            self.assertEqual((done.stdout, fake.calls, slept, open(path).read()), (b'real', 1, [4, 8], '0'))
            self.assertEqual(len(open(path + '.log').read().splitlines()), 2)
            open(path, 'w').write('1')
            fake = Fake((0, b'', b''))
            kube_retry.run(KUBE + ['create', '-f', '-'], runner=fake, sleep=slept.append, capture_output=True)   # a write: not injected
            self.assertEqual(open(path).read(), '1')

    def test_the_shim_answers_a_marked_exec_and_leaves_an_unmarked_one(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'inject')
            open(path, 'w').write('1')
            os.environ['NS_KUBE_RETRY_INJECT'] = path
            self.addCleanup(os.environ.pop, 'NS_KUBE_RETRY_INJECT')
            fake = Fake((0, b'once', b''))
            kube_retry.run(KUBE + ['exec', 'p', '--', 'true'], runner=fake, sleep=lambda s: None, capture_output=True)
            self.assertEqual((open(path).read(), fake.calls), ('1', 1))
            fake = Fake((0, b'real', b''))
            done = kube_retry.run(KUBE + ['exec', 'p', '--', 'true'], runner=fake, sleep=lambda s: None, capture_output=True,
                                  check=True, read=True)
            self.assertEqual((done.stdout, open(path).read(), fake.calls), (b'real', '0', 1))

    def test_no_file_no_effect(self):
        fake = Fake((0, b'real', b''))
        self.assertEqual(kube_retry.run(KUBE + ['get', 'pods'], runner=fake, capture_output=True).stdout, b'real')


class Hold(unittest.TestCase):
    def test_a_multi_minute_forward_outage_is_ridden_out_with_backoff_until_the_deadline(self):
        clock, pauses = [0], []

        def sleep(s):
            pauses.append(s)
            clock[0] += s
        fails = [5]

        def probe():
            fails[0] -= 1
            return fails[0] < 0
        f = rehearse.Forward('ctx', 'ns', 1, spawn=lambda argv, out: Tunnel.Proc(True), probe=probe, sleep=lambda s: None, seconds=2)
        f.hold(10**6, clock=lambda: clock[0], sleep=sleep)
        self.assertEqual(pauses, [10, 20, 40, 60, 60])      # five failed ensures, then it answers
        fails[0] = 10**9
        clock[0], pauses[:] = 0, []
        with self.assertRaisesRegex(RuntimeError, 'STORE_FORWARD_NOT_READY'):
            f.hold(300, clock=lambda: clock[0], sleep=sleep)
        self.assertEqual(pauses[:5], [10, 20, 40, 60, 60])
        self.assertGreaterEqual(clock[0], 300)


if __name__ == '__main__':
    unittest.main()
