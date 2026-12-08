"""The shape compiler (lane FT5-SHAPES-MT-20261208): one shape document becomes the fixture builder's inputs.

Red before: there is no shape module. Green after: the named presets compile to exactly the specs, roster sizes and tenant
sets of the retained fixtures (fixture20, fixture200, the 3k ladder), a grouped shape generates the groups it names, and
a malformed shape is refused.
"""
import json
import os
import subprocess
import sys
import unittest

import looping_history_v2 as g
import populated_history as h
import shape

ANCHOR = 1_796_064_900_000
HOUR = 3_600_000
HERE = os.path.dirname(os.path.abspath(__file__))
GENERATE = os.path.join(HERE, '..', 'kubernetes', 'fixture-files', 'generate.py')

# The generator part of the retained fixtures' MANIFEST.json (key order is part of the key digest).
FIXTURE20 = '{"mode":"synthetic-history-looping-2d-v2","seed":20261121,"cgmOnlyPercent":20,"cgmOnlyWithoutProfilePercent":50,' \
            '"deepHistoryTenants":0,"deepHistoryDays":365,"phaseSpreadMs":299000,"deepTemplateClone":1}'
FIXTURE200 = '{"mode":"synthetic-history-looping-2d-v2","seed":20261121,"cgmOnlyPercent":20,"cgmOnlyWithoutProfilePercent":50,' \
             '"deepHistoryTenants":5,"deepHistoryDays":90,"phaseSpreadMs":299000}'
FIXTURE3K = '{"mode":"synthetic-history-looping-2d-v2","seed":20261121,"cgmOnlyPercent":20,"cgmOnlyWithoutProfilePercent":50,' \
            '"deepHistoryTenants":100,"deepHistoryDays":365,"phaseSpreadMs":299000,"unseededTailTenants":10,"deepTemplateClone":1}'


def generator(out):
    spec = dict(out['spec'])
    spec.pop('anchorUnixMs')
    return json.dumps(spec, separators=(',', ':'))


class Presets(unittest.TestCase):
    def test_fixture20_is_the_retained_spec_roster_and_sets(self):
        out = shape.compile('fixture20', anchor=ANCHOR)
        self.assertEqual(generator(out), FIXTURE20)
        self.assertEqual((out['spec']['anchorUnixMs'], out['tenants']), (ANCHOR, 20))
        self.assertEqual(out['sets'], {'served': [[0, 18]], 'follower': [[18, 20]], 'import': []})

    def test_fixture200_is_the_retained_spec_roster_and_sets(self):
        out = shape.compile('fixture200', anchor=ANCHOR)
        self.assertEqual(generator(out), FIXTURE200)
        self.assertEqual(out['tenants'], 200)
        self.assertEqual(out['sets'], {'served': [[0, 150]], 'follower': [[150, 200]]})

    def test_the_3k_ladder_is_the_retained_spec_roster_and_sets(self):
        out = shape.compile('fixture3k', anchor=ANCHOR)
        self.assertEqual(generator(out), FIXTURE3K)
        self.assertEqual(out['tenants'], 3000)
        self.assertEqual(out['sets'], {'served': [[0, 2690]], 'follower': [[2690, 2990]], 'import': [[2990, 3000]]})

    def test_a_preset_generates_what_its_spec_generates(self):
        out = shape.compile('fixture20', anchor=ANCHOR)
        want = g.default_spec(ANCHOR, deepHistoryDays=365, phaseSpreadMs=299000, deepTemplateClone=1)
        self.assertEqual(out['spec'], want)
        a, b = g.tenant_factory(out['spec'], 20), g.tenant_factory(want, 20)
        for i in range(20):
            self.assertEqual((a(i).role, a(i).kind, a(i).expected()), (b(i).role, b(i).kind, b(i).expected()))


EXAMPLE = {'shape': 1, 'seed': 7, 'tenants': 20, 'groups': [
    {'name': 'new', 'count': 1, 'kind': 'loop', 'history': '0d'},
    {'name': 'current', 'count': '65%', 'kind': 'mix', 'history': '3d'},
    {'name': 'gappy', 'count': 1, 'kind': 'trio', 'history': '7d', 'gaps': [['-30h', '-24h']]},
    {'name': 'stopped', 'count': 1, 'kind': 'aaps', 'history': '5d', 'lastReading': '-68h'},
    {'name': 'sensor', 'count': 1, 'kind': 'loop', 'history': '4d', 'gaps': [['-10h', '-2h']], 'gapDomains': ['entries']},
    {'name': 'veteran', 'count': 1, 'kind': 'loop', 'history': '30d'},
    {'name': 'cgm-bare', 'count': '10%', 'kind': 'cgm', 'history': '3d', 'profile': False}]}


def records(out, domain):
    request = dict(spec=out['spec'], tenants=out['tenants'], shard=[0, 1])
    run = subprocess.run([sys.executable, '-B', GENERATE, domain], input=json.dumps(request), capture_output=True, text=True,
                         cwd=HERE, env=dict(os.environ, PYTHONPATH=HERE), check=True)
    return [json.loads(line) for line in run.stdout.splitlines()]


class Groups(unittest.TestCase):
    def setUp(self):
        self.out = shape.compile(EXAMPLE, anchor=ANCHOR)

    def test_empty_groups_become_the_unseeded_tail_and_the_rest_keep_their_order(self):
        spec = self.out['spec']
        self.assertEqual((self.out['tenants'], spec['unseededTailTenants']), (20, 1))
        self.assertEqual([x['n'] for x in spec['groups']], [13, 1, 1, 1, 1, 2])
        g.validate(spec)

    def test_every_group_generates_its_kind_depth_and_silence(self):
        entries = {r['ordinal']: len(r['documents']) for r in records(self.out, 'entries')}
        self.assertEqual(sorted(entries), list(range(19)))                         # the empty site generates nothing
        make = g.tenant_factory(self.out['spec'], 20)
        self.assertEqual([make(i).kind for i in range(13, 17)], ['trio', 'aaps', 'loop', 'loop'])
        self.assertEqual([make(i).role for i in (17, 18)], ['cgm-only', 'cgm-only'])
        self.assertEqual(entries[13], 7 * 288 - 6 * 12)                            # trio, 7 d, a 6 h gap
        self.assertEqual(entries[14], 5 * 288 - 68 * 12)                           # aaps, 5 d, stopped 68 h before the anchor
        self.assertEqual(entries[15], 4 * 288 - 8 * 12)                            # loop, a sensor dropout of 8 h
        self.assertEqual(entries[16], 30 * 288)                                    # veteran
        self.assertEqual({entries[i] for i in range(13)}, {3 * 288})                # the mix group, 3 d

    def test_the_sensor_dropout_leaves_the_other_domains_whole(self):
        ds = {r['ordinal']: len(r['documents']) for r in records(self.out, 'devicestatus')}
        self.assertEqual(ds[15], g.devicestatus_rows('loop', 4 * 288))

    def test_cgm_bare_group_has_no_profile(self):
        profile = {r['ordinal']: len(r['documents']) for r in records(self.out, 'profile')}
        self.assertEqual([profile[17], profile[18]], [0, 0])
        self.assertTrue(all(profile[i] > 0 for i in range(13, 17)))

    def test_ordinals_are_global_so_two_groups_of_one_kind_differ(self):
        make = g.tenant_factory(self.out['spec'], 20)
        self.assertNotEqual(make(15).expected()['entriesMd5'], make(16).expected()['entriesMd5'])


class Refusals(unittest.TestCase):
    def bad(self, **changes):
        doc = json.loads(json.dumps(EXAMPLE))
        doc.update(changes)
        with self.assertRaises(shape.ShapeError):
            shape.compile(doc, anchor=ANCHOR)

    def test_counts_must_sum_to_the_roster(self):
        self.bad(tenants=30)

    def test_unknown_keys_and_versions_are_refused(self):
        self.bad(shape=2)
        self.bad(extra=1)
        self.bad(groups=[{'count': 1, 'kind': 'loop', 'history': '3d', 'bogus': 1}], tenants=1)

    def test_a_profile_flag_only_means_something_for_cgm_sites(self):
        self.bad(groups=[{'count': 1, 'kind': 'loop', 'history': '3d', 'profile': False}], tenants=1)

    def test_bad_times_and_depths_are_refused(self):
        self.bad(groups=[{'count': 1, 'kind': 'loop', 'history': '3 days'}], tenants=1)
        self.bad(groups=[{'count': 1, 'kind': 'loop', 'history': '3d', 'lastReading': '+5h'}], tenants=1)
        self.bad(groups=[{'count': 1, 'kind': 'loop', 'history': '90d'}], tenants=1)

    def test_deep_belongs_to_a_shape_of_one_mix_group(self):
        self.bad(groups=[{'count': 5, 'kind': 'mix', 'history': '3d', 'deep': {'count': 1, 'history': '60d'}},
                         {'count': 1, 'kind': 'loop', 'history': '3d'}], tenants=6)


if __name__ == '__main__':
    unittest.main()
