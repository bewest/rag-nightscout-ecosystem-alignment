"""Guard against renumbering synthetic tenants within a fixture COPY stream."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import kube_adapter  # Puts the history generator on the Python path.
import looping_history_v2 as history


class BulkFixtureShards(unittest.TestCase):
    def test_four_streams_keep_global_ordinals_and_contents(self):
        tool = Path(__file__).parent
        generator = tool / 'fixture-files' / 'generate.py'
        env = dict(os.environ, PYTHONPATH=str(tool.parent / 'm7-joined'))
        spec = history.default_spec(1764000000000, seed=20261121, cgmOnlyPercent=25,
                                    deepHistoryTenants=1, deepHistoryDays=3, phaseSpreadMs=299000,
                                    unseededTailTenants=1)
        tenants = 10
        seeded = tenants - spec['unseededTailTenants']

        def emitted(domain, shard=None):
            request = dict(spec=spec, tenants=tenants)
            if shard is not None:
                request['shard'] = shard
            result = subprocess.check_output([sys.executable, '-B', generator, domain], env=env,
                                             input=json.dumps(request), text=True)
            return [json.loads(line) for line in result.splitlines()]

        for domain in ('entries', 'devicestatus', 'treatments', 'profile'):
            with self.subTest(domain=domain):
                serial = emitted(domain)
                self.assertEqual([row['ordinal'] for row in serial], list(range(seeded)))
                self.assertEqual(sum(row['role'] == 'deep' for row in serial), 1)
                for offset in range(4):
                    self.assertEqual(emitted(domain, [offset, 4]), serial[offset::4])
