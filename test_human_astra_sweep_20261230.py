"""Synthetic checks for the Human Astra Stage 2 sweep (no real ledger data)."""
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from research import human_astra_sweep_20261230 as sweep
from test_human_astra_mar_20261230 import write_ledger


class SweepSyntheticTests(unittest.TestCase):
    def test_conditions_and_neutral_missing(self):
        self.assertEqual(sweep.going('Soft 6'), 'wet')
        self.assertEqual(sweep.going('Good 4'), 'good')
        self.assertIsNone(sweep.going(''))
        self.assertTrue(sweep.is_metro({'key': ('2021-01-02', 'Eagle Farm', '1')}))
        self.assertFalse(sweep.is_metro({'key': ('2021-01-02', 'Moranbah', '1')}))
        row = dict(number='1', horse='A', horse_ref='a')
        x = sweep.runner_features(row, 8, [], {}, {})
        self.assertEqual(len(x), len(sweep.NAMES))
        self.assertTrue(np.isnan(x[sweep.NAMES.index('log_days')]))   # missing stays missing → 0 after standardising

    def test_form_guide_factors(self):
        get = lambda x, name: x[sweep.NAMES.index(name)]  # noqa: E731
        past = [dict(won_res=.8, won=1, rank_res=.5, finish=1, n=8, venue='ipswich', trip=1200, going='wet'),
                dict(won_res=-.2, won=0, rank_res=-.1, finish=5, n=8, venue='doomben', trip=1600, going='good')]
        row = dict(number='1', horse='A', meeting='Ipswich', distance_m='1250', track_condition='Soft 6', weight_change_kg='-2.5', class_level_change='14')
        x = sweep.runner_features(row, 8, past, {}, {})
        self.assertEqual((get(x, 'weight_up'), get(x, 'weight_down'), get(x, 'class_step_up'), get(x, 'class_step_down')), (0, 2.5, 1.4, 0))
        want = .8 / (1 + sweep.SHRINK)
        for name in ('track_form', 'dist_form', 'wet_form'):
            self.assertAlmostEqual(get(x, name), want)
        self.assertEqual(get(x, 'dry_to_wet'), 1)
        x = sweep.runner_features(dict(row, track_condition='', weight_change_kg='', class_level_change=''), 8, past, {}, {})
        self.assertTrue(np.isnan(get(x, 'weight_up')) and np.isnan(get(x, 'class_step_down')))      # unknown is not "no change"
        self.assertEqual((get(x, 'wet_form'), get(x, 'dry_to_wet')), (0, 0))

    def test_full_sweep_runs_and_finds_planted_signal(self):
        with tempfile.TemporaryDirectory() as root, patch.object(sweep, 'RANDOM_MIXES', 200), \
                patch.object(sweep, 'REPS', 200):
            write_ledger(root, signal=1.2)
            report = sweep.run(root)
        self.assertLess(report['candidate_A']['d2021'], 0)
        self.assertLess(report['candidate_A']['boot2022'][0], 0)
        self.assertIn(next(iter(report['candidate_A']['weights'])), sweep.NAMES)
        text = sweep.render(report)
        self.assertIn('Human Astra Stage 2', text)
        self.assertIn('season:winter', report['categories'])


if __name__ == '__main__':
    unittest.main()
