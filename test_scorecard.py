"""Scorecard settlement with synthetic results (no licensed data)."""
import unittest

from operations.scorecard import score, settle_bet

RACE = dict(status='final', country='AU', venue='Gosford', race_number=5,
            placings=[dict(number=9, position=1, win_price=9.5), dict(number=3, position=2),
                      dict(number=4, position=3), dict(number=1, position=4)],
            dividends=dict(straight=[dict(market='WIN', product='FIXED', number=9, amount=9.5)],
                           exotics=[dict(code='QN', amount=20.0), dict(code='TF', amount=300.0),
                                    dict(code='FF', amount=900.0)]))


class Scorecard(unittest.TestCase):
    def test_bet_types(self):
        self.assertEqual(settle_bet(RACE, 'WIN', [9]), ('WIN', 1.0, 9.5))
        self.assertEqual(settle_bet(RACE, 'WIN', [3]), ('LOSE', 1.0, 0.0))
        self.assertEqual(settle_bet(RACE, 'QUINELLA BOXED', [3, 9]), ('HIT', 1.0, 20.0))
        self.assertEqual(settle_bet(RACE, 'TRIFECTA BOXED', [9, 3, 4]), ('HIT', 6.0, 300.0))
        self.assertEqual(settle_bet(RACE, 'TRIFECTA BOXED', [9, 3, 1]), ('MISS', 6.0, 0.0))
        self.assertEqual(settle_bet(RACE, 'FIRST FOUR BOXED', [9, 3, 4, 1]), ('HIT', 24.0, 900.0))
        self.assertEqual(settle_bet(None, 'WIN', [9])[0], 'UNSETTLED')

    def test_dedupe_and_groups(self):
        pick = dict(meeting='Gosford', race='5', number='9', qualification='RELAXED')
        receipt = dict(daily_roughie_tracking=dict(V6=[pick]),
                       baseline_selection_tracking=dict(V6=dict(daily_best_bets=[], daily_ruffies=[pick])))
        rows, groups = score([('a', receipt), ('b', receipt)], [RACE])
        self.assertEqual(len(rows), 2)   # overlay + baseline, each once despite two slips
        g = groups['overlay | roughie | WIN | RELAXED']
        self.assertEqual((g['settled'], g['hits'], g['hypothetical_roi']), (1, 1, 8.5))

    def test_unfinished_race_never_settled(self):
        rows, _ = score([('a', dict(daily_roughie_tracking=dict(V6=[dict(meeting='Gosford', race='5', number='9')])))],
                        [dict(RACE, status='interim')])
        self.assertEqual(rows[0]['outcome'], 'UNSETTLED')


if __name__ == '__main__':
    unittest.main()
