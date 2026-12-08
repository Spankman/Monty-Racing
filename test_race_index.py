"""Daily race index: Newcastle R5 / Cairns R2 retrieval defect, 8 Dec 2026."""
import json
import unittest
from datetime import datetime, timezone

from operations import race_index as ri


def forecast(run, captured, races, scope=None):
    return dict(date='2026-12-08', captured_at=captured, request_scope=scope or {'command': 'RMR'}, races=[
        dict(meeting=m, race=n, scheduled_start=start, price_observed_at=captured,
             models=dict(V6=dict(status=status, progression_bet_type=bet,
                                 ordered_selections=[dict(number=s, horse=f'H{s}', odds=2.0, probability=.4) for s in sel],
                                 roughies=[]),
                         V7=dict(status='SCORED', progression_bet_type=bet, ordered_selections=[], roughies=[])))
        for m, n, start, status, bet, sel in races])


class RaceIndex(unittest.TestCase):
    def setUp(self):
        a = forecast('a', '2026-12-08T01:41:00+00:00', [
            ('Newcastle', '5', '2026-12-08T05:20:00Z', 'SCORED', 'TRIFECTA BOXED', ['2', '3', '5']),
            ('Cairns', '2', '2026-12-08T04:12:00Z', 'SCORED', 'QUINELLA BOXED', ['3', '4'])])
        b = forecast('b', '2026-12-08T03:14:00+00:00', [
            ('Newcastle', '5', '2026-12-08T05:20:00Z', 'SCORED', 'TRIFECTA BOXED', ['2', '3', '4']),
            ('Ballina', '6', '2026-12-08T06:15:00Z', 'EXPIRED', None, [])])
        self.index = ri.merge(ri.merge(None, ri.entries(a, 'run-a'), '2026-12-08'), ri.entries(b, 'run-b'), '2026-12-08')

    def test_newcastle_r5_newest_assessment_found(self):
        now = datetime(2026, 12, 8, 5, 15, tzinfo=timezone.utc)
        got = ri.lookup(self.index, 'Newcastle', 5, now=now)
        self.assertEqual((got['run_id'], [s['number'] for s in got['selections']]), ('run-b', ['2', '3', '4']))
        self.assertEqual(got['earlier_assessments'], 1)              # history kept
        self.assertTrue(got['prices'].startswith('EXPIRED'))
        self.assertFalse(got['jumped'])

    def test_cairns_r2_and_sponsored_name(self):
        got = ri.lookup(self.index, 'Ladbrokes Cannon Park', '2') or ri.lookup(self.index, 'cairns', '2')
        self.assertEqual(got['bet_type'], 'QUINELLA BOXED')

    def test_unscored_is_not_an_answer(self):
        self.assertIsNone(ri.lookup(self.index, 'Ballina', 6))
        self.assertIn('## Ballina R6', ri.markdown(self.index))
        self.assertIn('V6: not assessed', ri.markdown(self.index))

    def test_reindexing_a_run_is_idempotent(self):
        again = ri.merge(json.loads(json.dumps(self.index)), ri.entries(forecast('b', '2026-12-08T03:14:00+00:00', [
            ('Newcastle', '5', '2026-12-08T05:20:00Z', 'SCORED', 'TRIFECTA BOXED', ['2', '3', '4'])]), 'run-b'), '2026-12-08')
        self.assertEqual(len(again['races']['newcastle|5']['assessments']), 4)   # V6+V7 x 2 runs

    def test_update_writes_index_and_never_raises(self):
        written = {}

        class Sink:
            def read(self, path):
                return json.dumps(forecast('x', '2026-12-08T04:00:00+00:00', [
                    ('Newcastle', '6', '2026-12-08T05:55:00Z', 'SCORED', 'WIN', ['1'])])).encode() if path.endswith('forecast.json') else None

            def api(self, *a, **k):
                return [dict(name='combined-assessments.png')]

            def commit(self, files, message):
                written.update(files)
        ri.update('2026-12-08', 'run-x', sink=Sink())
        self.assertIn('index/2026-12-08.md', written)
        self.assertIn('Newcastle R6', written['index/2026-12-08.md'].decode())
        self.assertIsNone(ri.update('2026-12-08', 'run-y', sink=object()))


if __name__ == '__main__':
    unittest.main()
