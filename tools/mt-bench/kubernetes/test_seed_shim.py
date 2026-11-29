"""The controller image has no Docker: the seeding command is answered by a restricted stand-in (controller-image/docker-seed-shim.sh).

Controls: the unshimmed deploy script ends 127 at `docker run` (attempt 1); a wrong run owner ends 65 before any
object is made, with the shim present; the shim refuses a foreign image (66), any other command (127) and any other
argument shape (64) before it runs anything."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SHIM = Path(__file__).parent/'controller-image'/'docker-seed-shim.sh'
DEPLOY = Path(os.environ.get('NS_DEPLOY_CHECKOUT', '/home/bewest/src/nightscout-deploy'))
DEPLOY_PIN = '2467d3a986385eda8634f4a5e8486e9226c42816'
IMAGE = 'registry.test/app@sha256:' + 'a'*64


def seed_command(image=IMAGE, seed='/seed', ops='/ops', extra=(), network='none'):
    return ['run', '--rm', '--network', network, '--read-only', '--tmpfs', '/tmp', '--user', '1000:1000', '-w', '/opt/app',
            '-v', seed+':/seed', '-v', ops+':/run/ns-overlay:ro', *extra, '--entrypoint', 'node', image,
            '/run/ns-overlay/seed.cjs']


class ShimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.app, self.seed, self.ops = self.tmp/'app', self.tmp/'seed', self.tmp/'ops'
        for d in (self.app, self.seed, self.ops):
            d.mkdir()
        (self.app/'SEED-PIN.env').write_text('SEED_APP_IMAGE=%s\nSEED_SOURCE_COMMIT=%s\n' % (IMAGE, 'c'*40))
        (self.ops/'seed.cjs').write_text(
            "const fs=require('fs');fs.writeFileSync(process.env.NS_SEED_ROOT+'/ran',JSON.stringify("
            "{cwd:process.cwd(),commit:process.env.NS_SOURCE_COMMIT,k:process.env.NS_EVALUATOR_WORKERS||null,"
            "leak:process.env.NS_SHIM_TEST_LEAK||null,env:process.env.NODE_ENV}))")

    def run_shim(self, argv):
        env = dict(os.environ, NS_SEED_APP=str(self.app), NS_SHIM_TEST_LEAK='x')
        return subprocess.run(['bash', str(SHIM), *argv], capture_output=True, text=True, env=env)

    def command(self, **kw):
        return seed_command(seed=str(self.seed), ops=str(self.ops), **kw)

    def test_runs_the_seeder_in_the_closure(self):
        r = self.run_shim(self.command(extra=['-e', 'NS_EVALUATOR_WORKERS=32']))
        self.assertEqual(r.returncode, 0, r.stderr)
        import json
        ran = json.loads((self.seed/'ran').read_text())
        self.assertEqual((ran['cwd'], ran['commit'], ran['k'], ran['leak'], ran['env']),
                         (os.path.realpath(self.app), 'c'*40, '32', None, 'production'))

    def test_foreign_image_is_refused_before_running(self):
        r = self.run_shim(self.command(image='registry.test/app@sha256:' + 'b'*64))
        self.assertEqual(r.returncode, 66)
        self.assertFalse((self.seed/'ran').exists())

    def test_other_docker_commands_stay_absent(self):
        for argv in (['ps'], ['image', 'inspect', IMAGE], []):
            self.assertEqual(self.run_shim(argv).returncode, 127, argv)

    def test_other_argument_shapes_are_refused(self):
        for label, argv in (('network', self.command(network='host')),
                            ('environment', self.command(extra=['-e', 'NS_X=1'])),
                            ('option', self.command(extra=['--privileged'])),
                            ('mount', seed_command(seed=str(self.seed), ops=str(self.ops), extra=['-v', '/etc:/mnt']))):
            r = self.run_shim(argv)
            self.assertEqual(r.returncode, 64, label)
            self.assertFalse((self.seed/'ran').exists(), label)
        self.assertEqual(self.run_shim(self.command()[:-1] + ['/bin/sh']).returncode, 127)

    def test_missing_closure_is_127(self):
        (self.app/'SEED-PIN.env').unlink()
        self.assertEqual(self.run_shim(self.command()).returncode, 127)


@unittest.skipUnless((DEPLOY/'.git').exists() and subprocess.run(['git', '-C', str(DEPLOY), 'cat-file', '-e', DEPLOY_PIN]).returncode == 0,
                     'deploy checkout at the pinned commit is not available')
class DeployScriptTests(unittest.TestCase):
    """The pinned deploy script itself, with a recording kubectl; no cluster, no Docker."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        deploy = self.tmp/'deploy'
        deploy.mkdir()
        archive = subprocess.run(['git', '-C', str(DEPLOY), 'archive', DEPLOY_PIN, 'bindings/kubernetes'], capture_output=True, check=True).stdout
        subprocess.run(['tar', '-x', '-C', str(deploy)], input=archive, check=True)
        self.script = deploy/'bindings/kubernetes/scripts/secrets.sh'
        bins = self.tmp/'bin'
        bins.mkdir()
        (bins/'kubectl').write_text('#!/bin/sh\necho "$@" >> %s/kubectl.log\n'
                                    'case "$*" in *"get namespace"*) printf "%%s" "${STUB_OWNER:-run-1}";; esac\n' % self.tmp)
        (bins/'kubectl').chmod(0o755)
        self.bins = bins
        # A PATH that has the tools the script needs and no docker.
        self.base_path = str(bins)
        for tool in ('bash', 'env', 'mktemp', 'rm', 'head', 'od', 'tr', 'openssl', 'dirname', 'basename', 'sed', 'id', 'cat', 'wc', 'grep', 'mkdir', 'sort'):
            found = shutil.which(tool)
            if found and not (bins/tool).exists():
                (bins/tool).symlink_to(found)
        self.assertIsNone(shutil.which('docker', path=self.base_path))

    def seed(self, owner='run-1', shim=False):
        if shim:
            shutil.copy(SHIM, self.bins/'docker')
        env = dict(PATH=self.base_path, NS_KUBE_CONTEXT='ctx', NS_RUN_ID='run-1', STUB_OWNER=owner,
                   NS_SEED_APP=str(self.tmp/'nowhere'), HOME=str(self.tmp))
        return subprocess.run([str(self.bins/'bash'), str(self.script), 'seed', 'ns', IMAGE], capture_output=True, text=True, env=env)

    def objects_created(self):
        log = self.tmp/'kubectl.log'
        return log.exists() and 'create secret' in log.read_text()

    def test_red_without_docker_ends_127_before_any_object(self):
        r = self.seed()
        self.assertEqual(r.returncode, 127, r.stderr)
        self.assertIn('docker', r.stderr)
        self.assertFalse(self.objects_created())

    def test_red_owner_mismatch_ends_65_before_any_object(self):
        for shim in (False, True):
            r = self.seed(owner='another-run', shim=shim)
            self.assertEqual(r.returncode, 65, r.stderr)
            self.assertFalse(self.objects_created())

    def test_shim_reaches_the_seeder_command(self):
        # The pinned script's own argument shape is accepted by the shim: it gets past argument parsing and stops
        # only because this test has no packaged closure (127, 'no packaged application closure').
        r = self.seed(shim=True)
        self.assertEqual(r.returncode, 127)
        self.assertIn('no packaged application closure', r.stderr)


if __name__ == '__main__':
    unittest.main()
