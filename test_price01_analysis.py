"""PRICE-01 analysis on synthetic tape reads (no provider data)."""
import unittest
from datetime import datetime, timedelta, timezone

from operations import price01_analysis as P

BOOKS = ['tab', 'sportsbet', 'ladbrokes_au', 'neds', 'pointsbetau', 'bet365']


def read(at, start, prices, race_id='r1', closed=None):
    """prices: {book: [p1, p2, p3]} for runners 1..3."""
    runners = [dict(number=i + 1, name=f'H{i + 1}', bookmakers=[
        dict(key=b, win_price=ps[i], age_seconds=30, last_update=at.isoformat()) for b, ps in prices.items()])
        for i in range(3)]
    return dict(read_at=at.isoformat(), board=[dict(race_id=race_id, venue='Test', race_number=1,
                                                    start_time=start.isoformat(), runners=runners,
                                                    market_closed_at=closed)])


class Analysis(unittest.TestCase):
    start = datetime(2026, 12, 8, 4, 0, tzinfo=timezone.utc)

    def tape(self, d_prices, c_prices, n_prices=None, day_shift=0):
        s = self.start + timedelta(days=day_shift)
        out = [read(s - timedelta(minutes=45), s, d_prices, race_id=f'r{day_shift}')]
        out.append(read(s - timedelta(minutes=30), s, n_prices or d_prices, race_id=f'r{day_shift}'))
        out.append(read(s - timedelta(minutes=10), s, c_prices, race_id=f'r{day_shift}'))
        return out

    def test_generous_best_quote_has_positive_clv(self):
        d = {b: [2.0, 3.0, 12.0] for b in BOOKS}
        d['bet365'] = [2.3, 3.0, 12.0]                       # best quote on the favourite
        c = {b: [2.0, 3.0, 12.0] for b in BOOKS}
        rows, excl = P.evaluate(self.tape(d, c))
        self.assertEqual(len(rows['H1']), 1)
        self.assertGreater(rows['H1'][0]['clv'], 0)
        self.assertEqual(rows['H1'][0]['book'], 'bet365')
        self.assertTrue(rows['H1'][0]['survived'])
        self.assertTrue(rows['H4'])                          # bet365 2.3 is >10% over leave-one-out consensus

    def test_too_few_families_excluded(self):
        d = {b: [2.0, 3.0, 12.0] for b in ('ladbrokes_au', 'neds', 'tab')}   # entain mirrors count once
        rows, excl = P.evaluate(self.tape(d, d))
        self.assertEqual(rows['H1'], [])
        self.assertEqual(excl, {'fewer than 3 independent families': 1})

    def test_closed_market_is_not_a_close_read(self):
        s = self.start
        p = {b: [2.0, 3.0, 12.0] for b in BOOKS}
        tape = [read(s - timedelta(minutes=45), s, p), read(s - timedelta(minutes=5), s, p, closed=s.isoformat())]
        rows, excl = P.evaluate(tape)
        self.assertEqual(excl, {'no valid D or C': 1})

    def test_report_decision_and_clustering(self):
        d = {b: [2.0, 3.0, 12.0] for b in BOOKS}; d['bet365'] = [2.3, 3.0, 12.0]
        c = {b: [2.0, 3.0, 12.0] for b in BOOKS}
        reads = [r for k in range(5) for r in self.tape(d, c, day_shift=k)]
        out = P.report(*P.evaluate(reads), interim=True)
        self.assertEqual(out['H1']['days'], 5)
        self.assertIn(out['decision'], ('H1 SUPPORTED', 'CONTINUE'))
        self.assertFalse(out['minimum_sample_met'])
        self.assertIn('bet365', out['book_share'])


    def test_secondary_late_scratching_lag(self):
        s = self.start
        base = {b: [2.0, 3.0, 12.0] for b in BOOKS}
        first = read(s - timedelta(minutes=50), s, base)
        lag = {b: [2.0, 3.0, 12.0] for b in BOOKS}; lag['bet365'] = [2.6, 3.0, 12.0]   # bet365 not re-priced
        second = read(s - timedelta(minutes=35), s, lag)
        second['board'][0]['scratchings'] = [3]
        out = P.secondary([first, second])
        self.assertIn('H5_after', out)
        self.assertGreater(out['H5_after']['mean'], 0)


if __name__ == '__main__':
    unittest.main()
