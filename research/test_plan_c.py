import math
import unittest

from research import plan_c as pc


def race(day, n, signal):
    runners = []
    for i in range(n):
        runners.append(dict(selection_id=str(100 + i), number=str(i + 1),
                            features=dict(prior_starts=5, days_since=20, pct_last1=signal[i], pct_last3=signal[i],
                                          pct_last5=None if i == 0 else signal[i], margin_last3=1.0,
                                          observed_last1=1, observed_last3=3, observed_last5=4,
                                          missing_last1=0, missing_last3=0, missing_last5=1)))
    return dict(race_id=f'{day}|x|{n}', day=day, market_id=f'M{day}{n}', runners=runners,
                market={str(i + 1): 1 / n for i in range(n)})


class PlanC(unittest.TestCase):
    def test_fit_learns_signal_and_evaluates(self):
        rows = []
        for d in range(40):
            c = race(f'2026-06-{1 + d % 28:02d}', 4, [0.9, 0.5, 0.3, 0.1])
            c['race_id'] += str(d)
            rows.append((c, 0))                            # the high-percentile runner always wins
        X, stats = pc.design([c for c, _ in rows])
        w, loss = pc.fit(X, [y for _, y in rows])
        P = [pc.probs(b, w, [0] * len(b)) for b in X]
        self.assertTrue(all(p[0] == max(p) for p in P))
        out = pc.evaluate(rows, dict(form_only=P, form_plus_market=P, market=[[.25] * 4 for _ in rows]))
        self.assertEqual(out['arms']['form_only']['top_pick_strike'], 1.0)
        self.assertLess(out['primary']['mean'], 0)
        self.assertIn('UNAVAILABLE', out['primary']['v6_arm'])

    def test_manifest_is_order_independent(self):
        a, b = race('2026-06-01', 3, [.1, .2, .3]), race('2026-06-02', 3, [.1, .2, .3])
        self.assertEqual(pc.manifest_bytes([a, b]), pc.manifest_bytes([b, a]))


if __name__ == '__main__':
    unittest.main()
