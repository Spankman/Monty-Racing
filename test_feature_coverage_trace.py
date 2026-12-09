import unittest

import numpy as np
from operations.audit.feature_coverage_trace import summarize


def packet():
    values = [[1, 2, np.nan, 3], [1, np.nan, np.nan, 4]]
    return dict(model="V6", feature_names=["derived", "partial", "blank", "unused"],
                term_names=["derived", "partial", "blank", "partial_missing"],
                supplied_column_values=[[np.nan, 2, np.nan, 3], [np.nan, np.nan, np.nan, 4]],
                original_values=values, observed=np.isfinite(values),
                term_weights=[.3, .2, .2, .4],
                within_race_centered_contributions=[[0, .2, 0, .1], [0, -.2, 0, -.1]])


class FeatureCoverageTraceTests(unittest.TestCase):
    def test_counts_separate_supply_imputation_and_ranking_variation(self):
        result = summarize([packet()])["models"]["V6"]
        self.assertEqual(result["derived"]["derived_observed_rows"], 2)
        self.assertEqual(result["derived"]["nonconstant_weighted_races"], 0)
        self.assertEqual(result["partial"]["imputed_active_rows"], 1)
        self.assertEqual(result["partial"]["nonconstant_weighted_races"], 1)
        self.assertEqual(result["blank"]["all_missing_races"], 1)
        self.assertFalse(result["unused"]["has_active_term"])
        self.assertEqual(result["unused"]["imputed_active_rows"], 0)

    def test_rejects_mixed_weights_and_untrue_observation_masks(self):
        with self.assertRaisesRegex(ValueError, "Mixed frozen"):
            summarize([packet(), dict(packet(), term_weights=[.3, .2, .2, .5])])
        with self.assertRaisesRegex(ValueError, "observation mask"):
            summarize([dict(packet(), observed=np.ones((2, 4), dtype=bool))])

    def test_separate_frozen_models_and_missing_packet(self):
        models = summarize([packet(), dict(packet(), model="V7")])["models"]
        self.assertEqual(set(models), {"V6", "V7"})
        with self.assertRaisesRegex(ValueError, "No verified"):
            summarize([])
