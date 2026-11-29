"""The deep slice by template clone (C5(5); round 4, lane H4): generate.py emits each deep tenant's documents from its
controller kind's template, generated once, and `seedRoles` leaves every other role empty (a one-slice rehearsal)."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
M7 = HERE.parent / 'm7-joined'
sys.path.insert(0, str(M7))
import looping_history_v2 as v2   # noqa: E402

SPEC = dict(v2.default_spec(1795994700000, deepHistoryTenants=6, deepHistoryDays=4), deepTemplateClone=1)


def emit(domain, spec, tenants, **request):
    done = subprocess.run([sys.executable, '-B', str(HERE / 'fixture-files' / 'generate.py'), domain],
                          input=json.dumps({'spec': spec, 'tenants': tenants, **request}), capture_output=True, text=True,
                          env={'PYTHONPATH': str(M7)}, check=True, timeout=120)
    return [json.loads(line) for line in done.stdout.splitlines()]


class DeepSlice(unittest.TestCase):
    def test_a_clone_carries_its_templates_documents_under_its_own_ordinal(self):
        n = 40
        roles = v2.roles(SPEC, n)
        rows = {r['ordinal']: r for r in emit('treatments', SPEC, n)}
        template = v2.templates(SPEC, n)
        deep = [i for i in range(n) if roles[i] == 'deep']
        self.assertEqual(len(deep), 6)
        for i in deep:
            source = template[v2.kind(SPEC, i)]
            self.assertEqual((rows[i]['role'], rows[i]['kind']), ('deep', v2.kind(SPEC, i)))
            self.assertEqual(rows[i]['documents'], rows[source]['documents'])
        self.assertGreater(len(rows[deep[0]]['documents']), len(rows[[i for i in range(n) if roles[i] == 'looping'][0]]['documents']))
        # Without the key every deep tenant is generated from its own ordinal.
        plain = {k: v for k, v in SPEC.items() if k != 'deepTemplateClone'}
        clones = [i for i in deep if template[v2.kind(SPEC, i)] != i]
        self.assertTrue(clones)
        own = {r['ordinal']: r for r in emit('treatments', plain, n)}
        self.assertNotEqual(own[clones[0]]['documents'], own[template[v2.kind(SPEC, clones[0])]]['documents'])

    def test_seed_roles_leaves_other_roles_empty_and_in_order(self):
        n = 40
        rows = emit('entries', SPEC, n, seedRoles=['deep'], shard=[1, 3])
        self.assertEqual([r['ordinal'] for r in rows], list(range(1, n - SPEC.get('unseededTailTenants', 0), 3)))
        self.assertTrue(all(bool(r['documents']) == (r['role'] == 'deep') for r in rows))

    def test_a_tenant_longer_than_a_part_is_written_in_ordered_parts(self):
        # A 365-day tenant's device status is about 0.8 GB of JSON, above the worker runtime's longest string.
        code = ('import sys, json; sys.argv = ["g", "treatments"]; sys.path.insert(0, %r); import generate; generate.PART = 100; '
                'generate.main("treatments")' % str(HERE / 'fixture-files'))
        done = subprocess.run([sys.executable, '-B', '-c', code], input=json.dumps({'spec': SPEC, 'tenants': 40}),
                              capture_output=True, text=True, env={'PYTHONPATH': str(M7)}, check=True, timeout=120)
        rows = [json.loads(line) for line in done.stdout.splitlines()]
        whole = {r['ordinal']: r for r in emit('treatments', SPEC, 40)}
        by = {}
        for r in rows:
            by.setdefault(r['ordinal'], []).append(r)
        for ordinal, parts in by.items():
            self.assertEqual([p['part'] for p in parts], list(range(len(parts))))
            self.assertEqual([p['final'] for p in parts], [False] * (len(parts) - 1) + [True])
            self.assertTrue(all(len(p['documents']) <= 100 for p in parts))
            self.assertEqual([d for p in parts for d in p['documents']], whole[ordinal]['documents'])
        self.assertTrue(any(len(parts) > 1 for parts in by.values()))

    def test_the_key_is_validated(self):
        with self.assertRaises(Exception):
            v2.validate(dict(SPEC, deepTemplateClone=2))


if __name__ == '__main__':
    unittest.main()
