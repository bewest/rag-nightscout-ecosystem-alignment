"""Focused census and red controls on an owned synthetic edge and PostgreSQL fixture.

Set NS_SEALED_CENSUS_WITNESS to a private JSON file with baseUrl, tenant (id, host,
token), anchorUnixMs, firstCreatedAtUnixMs, and expectedCount.
The tenant carries looping-v2 AAPS device status in both the hot and sealed tiers.
Set NS_SEALED_CENSUS_PSQL to the command for read-only access to that fixture's
PostgreSQL database. The command must accept psql's -X, -qAt, -F and -v options.
"""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shlex
import subprocess
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qsl, urlencode, urlsplit

import edge_base
import looping_history_v2 as looping
import populated_history as history


class EdgeRequest(unittest.TestCase):
    def test_sends_tenant_host_token_and_inclusive_fixture_bound(self):
        tenant = {'host': 'demo-1.test', 'token': 'synthetic token/1'}
        first_ms = 1_763_683_200_000
        with patch.object(history, 'HTTPConnection') as transport:
            conn = transport.return_value
            conn.getresponse.return_value.status = 200
            conn.getresponse.return_value.read.return_value = b'[{"count": 25920}]'
            self.assertEqual(history._logical_devicestatus_count(
                'http://127.0.0.1:8000', tenant, ('openaps://' + looping.DEVICE,), first_ms, None), 25_920)
            transport.assert_called_once_with('127.0.0.1', 8000, timeout=120)
            method, url = conn.request.call_args.args
            self.assertEqual(method, 'GET')
            self.assertEqual(conn.request.call_args.kwargs, {'headers': {'Host': tenant['host']}})
            parsed = urlsplit(url)
            self.assertEqual(parsed.path, '/api/v1/count/devicestatus/where')
            self.assertEqual(dict(parse_qsl(parsed.query)), {
                'token': tenant['token'], 'find[device]': 'openaps://' + looping.DEVICE,
                'find[created_at][$gte]': history._iso(first_ms),
            })


@unittest.skipUnless(os.environ.get('NS_SEALED_CENSUS_WITNESS'), 'owned sealed fixture required')
class SealedHistoryCensus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(Path(os.environ['NS_SEALED_CENSUS_WITNESS']).read_text())
        cls.base = cls.fixture['baseUrl']
        cls.tenant = cls.fixture['tenant']
        if not edge_base.ok(cls.base) or not cls.tenant['host'].endswith('.test'):
            raise ValueError('Expected a synthetic tenant and a local edge or campaign edge Service')

    def count(self, devices):
        return history._logical_devicestatus_count(self.base, self.tenant, devices,
                                                  self.fixture['firstCreatedAtUnixMs'], time.time() + 120)

    def test_real_edge_rejects_missing_host_and_truncates_without_date(self):
        expected = self.fixture['expectedCount']

        def count():
            return self.count(('openaps://' + looping.DEVICE,))

        class WithoutHost(HTTPConnection):
            def request(self, method, url, *, headers):
                super().request(method, url)

        class WithoutDate(HTTPConnection):
            def request(self, method, url, *, headers):
                route, query = url.split('?', 1)
                device_only = [(key, value) for key, value in parse_qsl(query)
                               if key != 'find[created_at][$gte]']
                super().request(method, route + '?' + urlencode(device_only), headers=headers)

        self.assertEqual(count(), expected)
        with patch.object(history, 'HTTPConnection', WithoutHost):
            with self.assertRaisesRegex(ValueError, '^M7_HISTORY_LOGICAL_COUNT_HTTP_400$'):
                count()
        with patch.object(history, 'HTTPConnection', WithoutDate):
            recent = count()
            self.assertGreater(recent, 0)
            self.assertLess(recent, expected)
        self.assertEqual(count(), expected)
        print(f'edge count={expected}, without Host HTTP 400, without bound count={recent}, restored={expected}')

    @unittest.skipUnless(os.environ.get('NS_SEALED_CENSUS_PSQL'), 'owned PostgreSQL census command required')
    def test_looping_v2_sql_census_matches_storage_through_seal(self):
        def sql(query):
            return subprocess.run(
                [*shlex.split(os.environ['NS_SEALED_CENSUS_PSQL']), '-X', '-qAt', '-F', '\t', '-v', 'ON_ERROR_STOP=1'],
                input='BEGIN READ ONLY;\n' + query + '\nROLLBACK;\n',
                text=True, check=True, capture_output=True, timeout=120).stdout

        tables = history._tables(sql)
        expected = self.fixture['expectedCount']
        tenant_id = self.tenant['id']
        anchor = self.fixture['anchorUnixMs']

        def read():
            logical = self.count(looping.DS_DEVICES)
            return looping.census(sql, tables, anchor, 0, logical_counts={tenant_id: logical})[tenant_id]

        full = read()
        self.assertEqual(full['devicestatus'], expected)
        self.assertEqual(full['devicestatusUnavailable']['fields'], ['devicestatusBytes', 'dsBattery'])
        self.assertNotIn('dsBattery', full)
        self.assertNotIn('devicestatusBytes', full)

        # The old SQL-only census is the control. Its hot view cannot prove logical completeness.
        hot = looping.census(sql, tables, anchor, 0)[tenant_id]['devicestatus']
        self.assertGreater(hot, 0)
        self.assertLess(hot, expected)
        self.assertEqual(read(), full)
        print(f'looping-v2 hot-only={hot}, sealed={expected - hot}, edge logical={expected}, restored={expected}')


if __name__ == '__main__':
    unittest.main()
