from copy import deepcopy
import unittest

from place028_admission import admit, net_market_profit, paper_back


class PlaceAdmissionTests(unittest.TestCase):
    def setUp(self):
        runners = [dict(selection_id=str(n), status='ACTIVE', near_bsp=3+n) for n in range(3)]
        base = dict(race_id='race', observed_at='2026-12-08T00:58:55Z', status='OPEN',
                    in_play=False, runners=runners)
        self.snapshot = dict(race_id='race', scheduled_start='2026-12-08T01:00:00Z',
                             win=dict(base, market_id='win', product='WIN'),
                             place=dict(base, market_id='place', product='PLACE', number_of_winners=2))

    def test_pair_requires_asof_and_exact_runner_identity(self):
        self.assertEqual(admit(self.snapshot, 60)[-1], 2)
        for patch in (dict(observed_at='2026-12-08T00:59:01Z'), dict(in_play=True),
                      dict(number_of_winners=3),
                      dict(runners=self.snapshot['place']['runners'][:2])):
            pair = deepcopy(self.snapshot)
            pair['place'].update(patch)
            with self.assertRaises(ValueError):
                admit(pair, 60)

    def test_depth_and_market_commission(self):
        self.assertAlmostEqual(paper_back([(3., .4), (2.5, .6)], 1., 2.5), 2.7)
        self.assertIsNone(paper_back([(3., .4), (2.49, .6)], 1., 2.5))
        self.assertAlmostEqual(net_market_profit(2 - 1, .05), .95)
        self.assertEqual(net_market_profit(-1, .05), -1)
