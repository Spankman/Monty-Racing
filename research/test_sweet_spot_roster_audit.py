from copy import deepcopy
import unittest
from sweet_spot_roster_audit import audit


def pair(key, prices, leader=0, mode='common_clock_replay'):
    stamp = '2025-06-01T04:00:00+00:00'
    race = dict(market_id=key, date='2025-06-01', clock_class=mode, verified_complete_roster=True,
                decision_at=stamp, observed_at=stamp, actual_off_at='2025-06-01T04:01:00Z',
                verified_at_decision=True)
    rows = [dict(runner_id=str(i), tab=i+1, scratched=False, odds=price,
                 probability=.6 if i == leader else .4) for i, price in enumerate(prices)]
    return dict(race, runners=rows), dict(race, runners=deepcopy(rows))


class RosterTests(unittest.TestCase):
    def test_all_four_band_cells_and_proxy_isolated(self):
        pairs = [pair('a', [4, 10]), pair('b', [3, 4], 1), pair('c', [4, 11], 1), pair('d', [3, 11]),
                 pair('e', [4, 10], mode='scheduled_off_proxy')]
        result = audit(*zip(*pairs))['price_band_overlap']
        self.assertEqual(result['common_clock_replay'], dict(both=1, model_only=1, market_only=1, neither=1))
        self.assertEqual(result['scheduled_off_proxy']['both'], 1)

    def test_absent_market_and_partial_roster_do_not_change_rankings(self):
        a, b = pair('a', [4, 6])
        c, _ = pair('c', [4, 6])
        b['runners'].pop()
        result = audit([a,c], [b])
        self.assertEqual(result['reconciliation']['no_market_id_match'], 1)
        self.assertEqual(result['reconciliation']['model_runner_ids_absent_from_market'], 1)
        self.assertEqual(sum(result['price_band_overlap']['common_clock_replay'].values()), 0)

    def test_rejects_same_tab_wrong_identity_and_unproven_clock(self):
        a, b = pair('a', [4, 6])
        c, d = pair('c', [4, 6])
        b['runners'][0]['runner_id'] = 'replacement'
        d['observed_at'] = '2025-06-01T04:00:01Z'
        counts = audit([a,c], [b,d])['reconciliation']
        self.assertEqual(counts['roster_or_scratch_mismatch'], 1)
        self.assertEqual(counts['common_clock_unproven'], 1)

    def test_sealed_dates_and_duplicate_markets_fail_closed(self):
        a, b = pair('a', [4, 6])
        with self.assertRaises(ValueError):
            audit([a,a], [b])
        with self.assertRaises(ValueError):
            audit([a], [dict(b, date='2026-11-01')])

    def test_requested_bands_keep_cutoffs_and_strict_rank_one(self):
        pairs = [pair('a', [5, 6], 1), pair('b', [6, 7], 1), pair('c', [7, 8], 1),
                 pair('d', [5, 10], 1)]
        result = audit(*zip(*pairs))['price_band_overlap_by_band']['common_clock_replay']
        self.assertEqual(result['6–7.99'], dict(both=1, model_only=1, market_only=1, neither=1))
        self.assertEqual(result['6–6.99']['model_only'], 1)
        self.assertEqual(result['7–7.99']['market_only'], 1)
        self.assertEqual(result['8–10']['model_only'], 2)
        self.assertEqual(result['4–10']['both'], 4)
