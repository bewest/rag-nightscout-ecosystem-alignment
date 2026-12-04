"""The probe covers every realtime slice by construction (C5(1) scores each slice; maintainer 2026-12-04).

Run: python3 -m unittest test_probe_cover (node on PATH)."""
import hashlib
import json
import subprocess
import unittest
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent


def bucket(tenant, members):
    # core lib/pool-membership/slice.js sha256-range-v1
    return (int.from_bytes(hashlib.sha256(tenant.encode()).digest()[:8], 'big') * members) >> 64


def roster(n):
    return [str(uuid.uuid5(uuid.NAMESPACE_URL, 'probe-cover/%d' % i)) for i in range(n)]


def select(tenants, viewers, members, probe_tenants=None):
    owners = {'rule': 'sha256-range-v1', 'members': members, 'byTenant': {t: bucket(t, members) for t in tenants}}
    script = ("const s=require(process.argv[1]);const a=JSON.parse(require('node:fs').readFileSync(0,'utf8'));"
              "try{process.stdout.write(JSON.stringify({probed:s.select(a)}))}catch(e){process.stdout.write(JSON.stringify({error:e.message}))}")
    args = {'tenants': [{'id': t} for t in tenants], 'viewers': viewers, 'owners': owners, 'probeTenants': probe_tenants}
    out = subprocess.run(['node', '-e', script, str(HERE/'probe-cover.cjs')], input=json.dumps(args),
                         capture_output=True, text=True, timeout=60, check=True).stdout
    return json.loads(out), owners


class ProbeCover(unittest.TestCase):
    def test_every_slice_with_a_followed_tenant_gets_a_probed_tenant_at_large_k(self):
        tenants = roster(4000)
        for members, n in ((42, 60), (64, 60), (128, 10)):
            with self.subTest(members=members, probeTenants=n):
                result, owners = select(tenants, [1] * len(tenants), members, n)
                probed = result['probed']
                self.assertEqual(len(set(probed)), len(probed))
                covered = {owners['byTenant'][tenants[i]] for i in probed}
                self.assertEqual(covered, set(range(members)))
                # probeTenants stays the rotation size where it already exceeds K; the cover raises it otherwise.
                self.assertEqual(len(probed), max(n, members))

    def test_the_old_first_n_rule_misses_slices_at_large_k(self):
        # The defect (reproduced on this roster): the first 60 followed tenants own fewer than 64 slices.
        tenants = roster(4000)
        self.assertLess(len({bucket(t, 64) for t in tenants[:60]}), 64)

    def test_unfollowed_tenants_are_never_probed_and_the_whole_roster_default_is_kept(self):
        tenants = roster(400)
        viewers = [1 if i % 2 == 0 else 0 for i in range(len(tenants))]
        result, owners = select(tenants, viewers, 16, 20)
        self.assertTrue(all(viewers[i] > 0 for i in result['probed']))
        self.assertEqual({owners['byTenant'][tenants[i]] for i in result['probed']}, set(range(16)))
        whole, _ = select(tenants, viewers, 16, None)
        self.assertEqual(whole['probed'], list(range(len(tenants))))

    def test_refuses_only_when_a_slice_owns_no_followed_served_tenant(self):
        tenants = roster(30)
        result, owners = select(tenants, [1] * len(tenants), 64, 60)
        self.assertEqual(result.get('error', '').split(':')[0], 'M7_PROBE_SLICE_UNCOVERED')
        missing = set(range(64)) - set(owners['byTenant'].values())
        self.assertEqual(result['error'], 'M7_PROBE_SLICE_UNCOVERED:' + ','.join(map(str, sorted(missing))))


if __name__ == '__main__':
    unittest.main()
