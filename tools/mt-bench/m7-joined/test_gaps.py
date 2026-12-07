"""Gaps and trailing silence in looping_history_v2 (lane FT1-GAPS-20261207).

Red before: the spec keys are UNSUPPORTED. Green after: dropped documents are exactly those in the interval, per domain,
and the default spec is unchanged.
"""
import unittest

import looping_history_v2 as g
import populated_history as h

ANCHOR = 1_800_000_000_000 // h.STEP_MS * h.STEP_MS
HOUR = 3_600_000


def times(spec, kind_='trio'):
    t = g.Tenant(spec, 0, 'looping')
    t.kind = kind_
    rel = lambda ms: ms - ANCHOR
    return dict(entries=[rel(r['date']) for r in g.entries(t)],
                devicestatus=[rel(g._ms(r['created_at'])) for r in g.devicestatus(t)],
                treatments=[rel(g._ms(r['created_at'])) for r in g.treatments(t)],
                profile=len(g.profiles(t)), expected=t.expected())


class Gaps(unittest.TestCase):
    def test_gap_drops_every_domain_inside_it_and_nothing_outside(self):
        base = times(g.default_spec(ANCHOR, historyDays=5))
        gap = [-30 * HOUR, -24 * HOUR]
        got = times(g.default_spec(ANCHOR, historyDays=5, gaps=[gap]))
        for d in g.DOMAINS:
            self.assertTrue(any(gap[0] <= x < gap[1] for x in base[d]), d)
            self.assertEqual(got[d], [x for x in base[d] if not gap[0] <= x < gap[1]], d)
        self.assertEqual(got['profile'], base['profile'])

    def test_gap_domains_entries_is_a_sensor_dropout(self):
        base = times(g.default_spec(ANCHOR, historyDays=5))
        got = times(g.default_spec(ANCHOR, historyDays=5, gaps=[[-30 * HOUR, -24 * HOUR]], gapDomains=['entries']))
        self.assertLess(len(got['entries']), len(base['entries']))
        self.assertEqual(got['devicestatus'], base['devicestatus'])
        self.assertEqual(got['treatments'], base['treatments'])

    def test_last_reading_is_trailing_silence(self):
        got = times(g.default_spec(ANCHOR, historyDays=5, lastReading=-68 * HOUR))
        for d in g.DOMAINS:
            self.assertTrue(got[d] and max(got[d]) <= -68 * HOUR, d)
        self.assertEqual(max(got['entries']), -68 * HOUR)    # newest reading sits on the 5 min grid

    def test_expected_matches_the_documents(self):
        spec = g.default_spec(ANCHOR, historyDays=5, gaps=[[-30 * HOUR, -24 * HOUR]], lastReading=-41 * HOUR)
        got = times(spec)
        e = got['expected']
        self.assertEqual((e['entries'], e['devicestatus'], e['treatments']),
                         tuple(len(got[d]) for d in g.DOMAINS))

    def test_default_spec_is_unchanged(self):
        self.assertEqual(times(g.default_spec(ANCHOR)), times(g.default_spec(ANCHOR, gaps=[], gapDomains=list(g.DOMAINS))))

    def test_bad_options_are_refused(self):
        for bad in (dict(gaps=[[0, -1]]), dict(gaps=[[-5, 1]]), dict(lastReading=5), dict(gapDomains=['profile']),
                    dict(gaps=[[-1]])):
            with self.assertRaises(Exception, msg=bad):
                g.validate(g.default_spec(ANCHOR, **bad))


if __name__ == '__main__':
    unittest.main()
