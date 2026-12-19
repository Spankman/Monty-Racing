"""Run from repository root with python -m unittest research.test_astra_indices."""
import unittest
from datetime import date
from dataclasses import replace
from research.astra_indices import Start, features, benchmarks


class Checks(unittest.TestCase):
    def setUp(self):
        self.day = date(2022, 6, 1)
        a = [Start(date(2022, m, 1), date(2022, m, 2), r, 8)
             for m, r in enumerate([8, 8, 1, 1], 1)]
        self.rows = {"a": a, "b": [replace(x, rank=9-x.rank) for x in a]}

    def freeze(self):
        return features(self.day, ["a", "b"], self.rows, verified=True)

    def test_direction_and_scale(self):
        self.rows["a"].reverse()
        self.assertEqual(self.freeze(), ({"a": .5, "b": .5}, {"a": 1, "b": -1}, "a", 100))

    def test_ties(self):
        self.rows["a"] = self.rows["b"]
        f = self.freeze()
        self.assertEqual(f[2:], (None, 0))
        p = benchmarks(f, {"a": 2, "b": 3})
        self.assertEqual(p["market"], p["separation"])

    def test_reject(self):
        a = self.rows["a"]
        for bad in [a[:-1], a + a[:1], [replace(a[0], rank=None)] + a[1:],
                    a + [replace(a[0], day=self.day)], a + [replace(a[0], day=date(2023,1,1))],
                    a[:-1] + [replace(a[-1], known=self.day)],
                    [replace(a[0], day=date(2021,5,1))] + a[1:]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.rows["a"] = bad
                self.freeze()

    def test_gates(self):
        with self.assertRaises(ValueError):
            features(self.day, list(self.rows), self.rows)
        with self.assertRaises(ValueError):
            features(self.day, ["a","a"], self.rows, verified=True)
        self.day = date(2023,1,1)
        with self.assertRaises(ValueError):
            self.freeze()

    def test_benchmarks(self):
        f = self.freeze()
        p = benchmarks(f, {"a": 3, "b": 3})
        for values in p.values():
            self.assertAlmostEqual(sum(values.values()), 1)
        self.assertGreater(p["momentum"]["a"], p["level"]["a"])
        self.assertGreater(p["separation"]["a"], p["market"]["a"])
        self.assertEqual(f, self.freeze())
        for bad in [{"a": 2}, {"a": 2, "b": float("nan")}, {"a": 2, "b": 1}]:
            with self.assertRaises(ValueError):
                benchmarks(f, bad)



class AddedComparators(unittest.TestCase):
    def test_controls_and_plan_b_leave_registered_features_unchanged(self):
        from research.astra_indices import comparator_forecasts, feature_controls, place_momentum, predictability_controls
        day = date(2022, 6, 1)
        history = {h: [Start(date(2022, m, 1), date(2022, m, 2), p, 8)
                       for m, p in enumerate(positions, 1)]
                   for h, positions in {'A': (8, 8, 1, 1), 'B': (3, 3, 3, 3)}.items()}
        frozen, latest = feature_controls(day, ['A', 'B'], history, verified=True)
        self.assertEqual(frozen, features(day, ['A', 'B'], history, verified=True))
        self.assertEqual(latest['A'], 1)
        market = {'A': 3, 'B': 2}
        for probabilities in comparator_forecasts(frozen, latest, market).values():
            self.assertAlmostEqual(sum(probabilities.values()), 1)
        controls = predictability_controls(frozen, market, race_class='BM64', benchmark_grade=64,
                                          meeting_tier='country', lightly_raced_count=0)
        self.assertEqual(controls['index'], frozen[-1])
        self.assertAlmostEqual(controls['market_probability'], .4)
        starts = [dict(placed=p, starters=8, starters_verified=True, three_place_verified=True, standard_distinct_places_verified=True)
                  for p in (False, False, True, True)]
        self.assertEqual(place_momentum(starts), 1)
        starts[0]['placed'] = None
        self.assertIsNone(place_momentum(starts))
