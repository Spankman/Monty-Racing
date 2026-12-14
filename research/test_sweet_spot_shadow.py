import unittest

from research.sweet_spot_shadow import compare_fallback


def runner(race, odds, p):
    return dict(meeting='Orange', race=str(race), odds=odds, probability=p, primary_number='1')


class FallbackShadowTests(unittest.TestCase):
    def test_weight_changes_national_cut_without_changing_real_probabilities(self):
        standard = [runner(1, 4., .2)]
        alternatives = [runner(2, 4.5, .26), runner(3, 5., .25), runner(4, 6., .24),
                        runner(5, 7.99, .8), runner(6, 8., .249), runner(2, 5., .12)]
        comparison = compare_fallback(standard, alternatives, [('AU','orange','5')])
        self.assertEqual(comparison['0.025']['added'], 0)
        self.assertEqual(comparison['0.05']['added'], 1)
        self.assertEqual(comparison['0.05']['dropped'], 1)
        self.assertEqual(comparison['0.05']['weighted_band'], 1)
        self.assertEqual(comparison['0.05']['standard'], 1)
        self.assertEqual(alternatives[2]['probability'], .24)

    def test_rejects_unverified_protection_or_out_of_band(self):
        with self.assertRaises(ValueError):
            compare_fallback([], [], None)
        with self.assertRaises(ValueError):
            compare_fallback([], [runner(1, 3.99, .3)], [])
