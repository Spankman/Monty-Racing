import unittest
from form_plan_b_history import extract_history


def start(n, **kw):
    day = f'2026-09-{n:02}'
    row = dict(horse_id='h', race_id=str(n), started_at=day + 'T10:00:00+10:00',
               start_known_at=day + 'T10:05:00+10:00', result_known_at=day + 'T10:06:00+10:00',
               position=2, field_size=5, margin_l=2)
    return dict(row, **kw)


def extract(rows):
    return extract_history(rows, horse_id='h', race_date='2026-09-10',
                           cutoff='2026-09-10T03:00:00Z')


class PriorHistoryTests(unittest.TestCase):
    def test_excludes_same_day_and_future_and_deduplicates(self):
        eligible = start(9)
        table = extract([start(10), start(11), eligible, eligible])
        self.assertAlmostEqual(table['log1p_prior_starts'], .69314718056)
        self.assertEqual(table['position_observed_last5'], 1)
        self.assertEqual(table['position_percentile_last1'], .75)

    def test_unwitnessed_results_stay_missing_but_verified_starts_count(self):
        table = extract([start(9, result_known_at='2026-09-10T03:00:00Z'),
                         start(8, position=None), start(7),
                         start(6, start_known_at='2026-09-10T04:00:00Z')])
        self.assertIsNone(table['position_percentile_last1'])
        self.assertEqual(table['position_missing_last3'], 2)
        self.assertEqual(table['position_observed_last3'], 1)
        self.assertEqual(table['margin_last3'], 2)

    def test_missing_history_is_not_a_confirmed_debut(self):
        self.assertIsNone(extract([])['log1p_prior_starts'])
        self.assertIsNone(extract([])['log1p_days_since_last_run'])

    def test_rejects_wrong_identity_conflicts_and_naive_times(self):
        for rows in ([start(9, horse_id='other')], [start(9), start(9, position=1)],
                     [start(9, started_at='2026-09-09T12:00:00')]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                extract(rows)
