import json
from pathlib import Path
import unittest

import numpy as np

from v6_market_validation import replay, paired_intervals


class BenchmarkTests(unittest.TestCase):
    def test_frozen_replay_with_synthetic_runners(self):
        artifact = Path(__file__).resolve().parents[2] / 'monty_v6/results/frozen_model.json'
        if not artifact.exists():
            artifact = Path('frozen.json')
        model = json.loads(artifact.read_text())
        odds = np.array([1.85, 3.25, 11., 22., 2., 4., 10., 35.])
        matrix = np.tile(model['imputation_medians'], (8, 1))
        matrix[1, 0] = np.nan
        matrix[2, model['input_feature_names'].index('jockey_changed')] = 1
        early = dict(race=np.repeat(['a', 'b'], 4), y=np.array([1,0,0,0,0,0,1,0]),
                     odds=odds, X=matrix, day=np.repeat(['2025-01-01','2025-01-02'], 4))
        late = dict(early, day=np.repeat(['2025-04-01', '2025-04-02'], 4))
        result = replay(model, early, late, 100)
        self.assertEqual(result['roughie_count'], 4)
        self.assertEqual(result['v6_minus_market']['days'], 2)
        with self.assertRaisesRegex(ValueError, 'precede'):
            replay(model, late, early, 100)

    def test_day_cluster_resampling_keeps_race_weights(self):
        result = paired_intervals(np.ones(4), np.array(['a','a','a','b']), 100)
        self.assertEqual(result['day_ci'], [1., 1.])
        self.assertEqual(result['race_ci'], [1., 1.])
