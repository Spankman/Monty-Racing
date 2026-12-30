"""Owner 30 Dec: Human Astra Candidate A live in V7 (supplants native barrier/class/weight families)."""
from datetime import datetime, timedelta, timezone
import math
import os
import unittest
from unittest.mock import patch

import numpy as np

from operations import v7_human_astra as ha

NOW = datetime(2026, 12, 30, 1, tzinfo=timezone.utc)
START = (NOW + timedelta(hours=1)).isoformat()


def field(n=4, **extra):
    runners = [dict(number=str(i), barrier=i, weight=54 + i, benchmark_class_change=(1 if i == 2 else 0)) for i in range(1, n + 1)]
    for r in runners:
        r.update(extra.get(r['number'], {}))
    rows = [dict(number=str(i), probability=1 / n, score_trace={}) for i in range(1, n + 1)]
    return rows, runners


class HumanAstraTests(unittest.TestCase):
    def test_coefficients_match_prereg_candidate(self):
        self.assertAlmostEqual(ha.COEF['class_rise'], .025 / .2016811063647342)
        self.assertAlmostEqual(ha.COEF['barrier_rel'], .025 / .31962007243785)
        self.assertAlmostEqual(ha.COEF['weight_rel'], .025 / 2.1405993303898936)

    def test_direction_and_mass(self):
        rows, runners = field()
        out, cmp_ = ha.adjust(rows, runners, START, now=NOW)
        p = {r['number']: r['probability'] for r in out}
        self.assertTrue(math.isclose(sum(p.values()), 1, abs_tol=1e-9))
        self.assertGreater(p['4'], p['1'])                  # wider draw and more weight up-weighted
        self.assertGreater(p['2'], p['3'] - .02)             # class rise lifts runner 2 above its neighbour trend
        self.assertEqual(cmp_['status'], 'APPLIED')
        self.assertEqual(set(cmp_['without']), set(p))

    def test_native_families_are_supplanted_not_stacked(self):
        rows, runners = field()
        for row in rows:                                     # pretend V7 already gave runner 4 a big native barrier boost
            row['score_trace'] = {'v7_human_astra_native': {'barrier': .5 if row['number'] == '4' else 0.}}
        out, _ = ha.adjust(rows, runners, START, now=NOW)
        plain, _ = ha.adjust(field()[0], runners, START, now=NOW)
        self.assertLess(dict((r['number'], r['probability']) for r in out)['4'],
                        dict((r['number'], r['probability']) for r in plain)['4'])

    def test_missing_inputs_are_neutral(self):
        rows = [dict(number=str(i), probability=.25, score_trace={}) for i in range(1, 5)]
        runners = [dict(number=str(i)) for i in range(1, 5)]
        out, cmp_ = ha.adjust(rows, runners, START, now=NOW)
        self.assertIs(out, rows)
        self.assertIsNone(cmp_)

    def test_ratio_cap(self):
        rows, runners = field(**{'4': dict(weight=70)})
        rows[0]['score_trace'] = {'v7_human_astra_native': {'barrier': -5.}}
        out, _ = ha.adjust(rows, runners, START, now=NOW)
        for before, after in zip(rows, out):
            self.assertLessEqual(after['probability'] / before['probability'], 1.15 + 1e-9)
            self.assertGreaterEqual(after['probability'] / before['probability'], .85 - 1e-9)

    def test_off_switch_and_after_start(self):
        rows, runners = field()
        with patch.dict(os.environ, {'MONTY_V7_HUMAN_ASTRA': 'off'}):
            self.assertEqual(ha.adjust(rows, runners, START, now=NOW), (rows, None))
        self.assertEqual(ha.adjust(rows, runners, START, now=NOW + timedelta(hours=2)), (rows, None))

    def test_native_terms_pick_families_and_missing_indicators(self):
        values = np.array([[1., 2., 3., 4.], [0., 1., 0., 0.]])
        names = ['barrier_fraction', 'barrier_fraction_missing', 'benchmark_class_change', 'last3_win_rate']
        out = ha.native_terms(values, names)
        self.assertEqual(out['barrier'], [3., 1.])
        self.assertEqual(out['class'], [3., 0.])
        self.assertNotIn('weight', out)


if __name__ == '__main__':
    unittest.main()
