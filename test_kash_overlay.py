from copy import deepcopy
import unittest

from operations.provisional_intelligence import adjust


class KashTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(number=i, horse=f'Horse {i}', odds=v, probability=p)
                     for i, v, p in [(1, 2, .5), (2, 4, .25), (3, 10, .15), (4, 20, .1)]]
        self.race = dict(country='AU', meeting='Test', race='1',
                         captured_at='2026-12-08T00:00:00Z', scheduled_start='2026-12-08T01:00:00Z')
        self.race['pi_kash_evidence'] = dict(self.race, verified=True, source='BETFAIR_KASH_PUBLIC',
            source_sha256='a'*64, published_at='2026-12-07T22:00:00Z',
            observed_at='2026-12-07T23:59:00Z',
            runners=[dict(r, rated_price=v) for r, v in zip(self.rows, [3, 9, 2, 15])])
        self.config = dict(signals={}, kash=dict(enabled=True, weight=.05, max_age_seconds=86400))

    def test_weight_grid_and_original_scores(self):
        baseline = adjust(self.race, self.rows, dict(signals={}))
        original = deepcopy(self.rows)
        prior = 0
        for w in (0, .025, .05, .10):
            variant = deepcopy(self.config)
            variant['kash']['weight'] = w
            result = adjust(self.race, self.rows, variant)
            self.assertAlmostEqual(sum(r['pi_probability'] for r in result.values()), 1)
            movement = max(abs(row['pi_probability'] - baseline[n]['pi_probability'])
                           for n, row in result.items())
            self.assertGreaterEqual(movement, prior)
            prior = movement
        self.assertGreater(prior, 0)
        self.assertEqual(self.rows, original)

    def test_unavailable_stale_future_and_market_copy_neutral(self):
        baseline = adjust(self.race, self.rows, dict(signals={}))
        for patch in ({'verified': False}, {'published_at': '2026-12-06T00:00:00Z'},
                      {'observed_at': '2026-12-08T00:00:01Z'},
                      {'runners': self.race['pi_kash_evidence']['runners'][:-1]},
                      {'runners': [dict(r, rated_price=r['odds']) for r in self.rows]}):
            race = deepcopy(self.race)
            race['pi_kash_evidence'].update(patch)
            self.assertEqual(adjust(race, self.rows, self.config), baseline)
