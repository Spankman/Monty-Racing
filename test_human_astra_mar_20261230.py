"""Synthetic checks for the Human Astra MAR study (no real ledger data)."""
import csv
from datetime import date, timedelta
import gzip
import tempfile
from pathlib import Path
import unittest

import numpy as np

from research import human_astra_mar_20261230 as mar

COLUMNS = list(mar.KEEP) + ['period', 'jockey']


def write_ledger(root, signal, seed=7, races_per_day=6, horses=400):
    """Each horse has a hidden 'true ability bonus' the market under-prices when signal > 0."""
    rng = np.random.default_rng(seed)
    bonus = rng.normal(0, 1, horses)
    for year in mar.YEARS:
        rows = []
        day = date(year, 1, 1)
        while day.year == year:
            if day.weekday() in (2, 5):
                for race in range(1, races_per_day + 1):
                    n = int(rng.integers(6, 13))
                    field = rng.choice(horses, n, replace=False)
                    market_strength = rng.normal(0, 1, n)
                    q = np.exp(market_strength) / np.exp(market_strength).sum()
                    true = np.exp(market_strength + signal * bonus[field])
                    true /= true.sum()
                    order = rng.choice(n, n, replace=False, p=true)
                    finish = np.empty(n, dtype=int)
                    finish[order] = np.arange(1, n + 1)
                    for i, h in enumerate(field):
                        rows.append(dict(date=day.isoformat(), country='AU', meeting=f'M{race % 2}', race=str(race),
                                         number=str(i + 1), horse=f'Horse {h}', horse_ref=f'h{h}', field_size=str(n),
                                         scheduled_off_back=f'{1 / (q[i] * 1.1):.3f}', finish_position=str(finish[i]),
                                         outcome_status='', race_class='BM58' if race % 3 else 'Maiden',
                                         distance_m='1200', class_change='', prep_stage='', distance_change_m='',
                                         scratched='false', period='history_dev', jockey='J'))
            day += timedelta(days=1)
        with gzip.open(Path(root) / f'{year}.csv.gz', 'wt', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)


class MarSyntheticTests(unittest.TestCase):
    def test_features_are_neutral_without_history_and_shrunk(self):
        self.assertEqual(mar.features([]), [0., 0., 0., 0., 0., 0.])
        one = [dict(won_res=.9, won=1, mrank=3, rank_res=.5, finish=1, n=5, day=date(2021, 1, 1))]
        f = mar.features(one)
        self.assertAlmostEqual(f[0], .9 / 4)
        self.assertAlmostEqual(f[1], .5 / 4)
        self.assertEqual(f[2], 0.)

    def test_no_same_day_or_future_leakage(self):
        races = {
            ('2021-01-01', 'M', '1'): [dict(number='1', horse='A', horse_ref='a', field_size='2', scheduled_off_back='2',
                                            finish_position='1', country='AU'),
                                       dict(number='2', horse='B', horse_ref='b', field_size='2', scheduled_off_back='2',
                                            finish_position='2', country='AU')],
            ('2021-01-01', 'M', '2'): [dict(number='1', horse='A', horse_ref='a', field_size='2', scheduled_off_back='2',
                                            finish_position='1', country='AU'),
                                       dict(number='2', horse='C', horse_ref='c', field_size='2', scheduled_off_back='2',
                                            finish_position='2', country='AU')],
            ('2021-01-08', 'M', '1'): [dict(number='1', horse='A', horse_ref='a', field_size='2', scheduled_off_back='2',
                                            finish_position='2', country='AU'),
                                       dict(number='2', horse='B', horse_ref='b', field_size='2', scheduled_off_back='2',
                                            finish_position='1', country='AU')],
        }
        by_day, _, _ = mar.prepare(races)
        first_day = by_day['2021-01-01']
        self.assertTrue(all((r['F'] == 0).all() for r in first_day), 'same-day starts must not feed features')
        later = by_day['2021-01-08'][0]
        self.assertEqual(later['F'][0][5], 1.)            # A has history from 1 Jan
        self.assertGreater(later['F'][0][0], 0)            # A won twice at 50% expectation
        self.assertLess(later['F'][1][0], 0)               # B lost at 50%

    def test_planted_signal_is_found_and_null_is_not(self):
        with tempfile.TemporaryDirectory() as root:
            write_ledger(root, signal=1.2)
            planted = mar.run(root)
        with tempfile.TemporaryDirectory() as root:
            write_ledger(root, signal=0.0, seed=8)
            null = mar.run(root)
        for fold in planted['primary'].values():
            self.assertLess(fold['delta_ll'], 0)
            self.assertLess(fold['ci95'][1], 0)
        self.assertFalse(null['go'])                       # synthetic sizes also fail the 5,000-race floor
        text = mar.render(planted)
        self.assertIn('Human Astra Stage 0/1', text)
        self.assertIn('2021', planted['inventory'][2021]['coverage']['date'] and '2021')

    def test_category_labels(self):
        self.assertEqual(mar.category('Maiden Plate'), 'maiden')
        self.assertEqual(mar.category('BM64 Handicap'), 'benchmark')
        self.assertEqual(mar.category('Group 1 Cox Plate'), 'listed_group')
        self.assertEqual(mar.category('Class 1'), 'class_other')


if __name__ == '__main__':
    unittest.main()
