"""Scorecard settlement with synthetic results (no licensed data)."""
import unittest
from test_black_book import BlackBookTests  # scorecard CI
from test_settlement_retention import FirstPublication, SettlementRetention  # covered by the scorecard CI suite

from unittest import mock

from operations import scorecard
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
        g = groups['V6 | overlay | roughie | WIN | RELAXED']
        self.assertEqual((g['settled'], g['hits'], g['hypothetical_roi']), (1, 1, 8.5))

    def test_unfinished_race_never_settled(self):
        rows, _ = score([('a', dict(daily_roughie_tracking=dict(V6=[dict(meeting='Gosford', race='5', number='9')])))],
                        [dict(RACE, status='interim')])
        self.assertEqual(rows[0]['outcome'], 'UNSETTLED')

    def test_v7_and_favourite_benchmark(self):
        pick = dict(meeting='Gosford', race='5', number='4', qualification='STANDARD')
        forecast = dict(races=[dict(meeting='Gosford', race='5', market_integrity=dict(market_only_baseline=[
            dict(number='9', odds=2.5), dict(number='4', odds=12.0)]))])
        receipt = dict(daily_roughie_tracking=dict(V6=[pick], V7=[pick]))
        rows, groups = score([('a', receipt), ('b', receipt)], [RACE], {'a': forecast, 'b': forecast})
        self.assertEqual(len(rows), 4)   # V6 + V7 pick, plus one favourite benchmark each
        self.assertEqual(groups['V7 | overlay | roughie | WIN | STANDARD']['hits'], 0)
        bench = groups['V6 | market_favourite | roughie | WIN | STANDARD']
        self.assertEqual((bench['settled'], bench['hits'], bench['returned']), (1, 1, 9.5))

    def test_unsettled_counted(self):
        rows, groups = score([('a', dict(daily_roughie_tracking=dict(V6=[dict(meeting='Ballina', race='1', number='2')])))], [RACE])
        self.assertEqual(groups['V6 | overlay | roughie | ALL | ALL']['unsettled'], 1)

    def test_results_paging_stops_when_offset_ignored(self):
        page = [dict(RACE, race_number=n) for n in range(1, 51)]
        client = mock.Mock(); client.get.return_value = page
        with mock.patch('puntersedge_adapter.Client', return_value=client):
            races, truncated = scorecard.fetch_results('2026-12-05')
        self.assertEqual((len(races), truncated, client.get.call_count), (50, True, 2))


if __name__ == '__main__':
    unittest.main()
