import csv
from datetime import date
import gzip
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from operations import form_ledger as live
from operations import form_ledger_history as history
from research.form_blend_dataset import betfair_month


class FormLedgerHistoryTest(unittest.TestCase):
    first = date(2020, 1, 1)
    last = date(2020, 3, 31)

    def test_sealed_and_boundary_partitions_rejected_before_reader(self):
        root = Path('/synthetic')
        reader = Mock()
        for path, kind in [('ANZ_Thoroughbreds_2024_01.csv.gz', 'betfair'),
                           ('2023-12-31/results.json.gz.cms', 'krok'),
                           ('2026-10-31/test.json', 'stewards')]:
            with self.assertRaises(ValueError):
                history.observed(root / path, root, kind, history.LAST, reader)
        reader.assert_not_called()
        self.assertEqual(history.quarter('2020-Q1'), (self.first, self.last))
        with self.assertRaises(ValueError):
            history.quarter('2024-Q1')

    def test_only_earlier_days_and_same_day_identity_collision(self):
        from collections import defaultdict
        histories, conflicts = defaultdict(list), {}
        first = dict(date='2020-01-02', country='AU', horse='Example', distance_m=1200,
                     race_class='BM 60', finish_position=4, outcome_status='ran',
                     track_condition='Soft 5', finish_margin=2)
        history.apply_history([first], histories, conflicts, False)
        later = dict(first, date='2020-04-02', distance_m=1300, finish_position=1, finish_margin=0)
        history.apply_history([later], histories, conflicts, True)
        self.assertEqual(later['last5_positions'], [4])
        self.assertEqual(later['last5_margins'], [2])
        self.assertEqual(later['prep_stage'], 1)
        self.assertEqual(later['wet_starts'], 1)
        collision = [dict(first, date='2020-04-03'), dict(first, date='2020-04-03')]
        history.apply_history(collision, histories, conflicts, True)
        self.assertTrue(conflicts)
        self.assertTrue(all('form_source' not in row for row in collision))

    def test_racing_row_join_preserves_unknown_and_post_race_roles(self):
        bf = dict(date='2022-01-01', state='QLD', race_no='2', track='Example', distance=1200,
                  runners=[dict(tab='4', name='example', display_name='Example', result='LOSER', back=4)])
        k = dict(runners=[dict(tab_number=4, name='Example', finish_position=2,
                               in_running={'in_run': '4-2-2'})])
        row, = history.build_race(bf, k)
        self.assertEqual(row['finish_position'], 2)
        self.assertEqual(row['in_running'], [4, 2, 2])
        self.assertNotIn('odds', row)
        self.assertIsNone(row['track_condition'])
        history.stewards_roles(row, {'races': {'2': [{'horse': 'Example', 'incidents': [
            {'role': 'victim', 'negated': False}, {'role': 'cause', 'negated': True}]}]}})
        self.assertEqual(row['stewards_roles'], ['victim'])
        self.assertEqual(history.report([row])['krok']['pct_with_in_running'], 100)
        k['runners'][0]['name'] = 'Wrong Horse'
        row, = history.build_race(bf, k)
        self.assertEqual(row['outcome_status'], 'loss_flag_only')
        self.assertNotIn('finish_position', row)

    def test_betfair_filter_rejects_embedded_foreign_date_before_outcome_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ANZ_Thoroughbreds_2023_12.csv.gz'
            with gzip.open(path, 'wt') as fh:
                # There are deliberately no outcome/market columns.
                fh.write('LOCAL_MEETING_DATE\n2024-01-01\n')
            self.assertFalse(betfair_month(path, allow_date=lambda day: day.startswith('2023-12')))

    def test_replace_quarter_keeps_other_chunks_and_live_v1_reads(self):
        row = dict(date='2020-01-01', country='AU', meeting='Example', race='2', number='4', horse='Example')
        other = dict(row, date='2020-04-01')
        merged = history.replace_quarter([row, other], [row], self.first, self.last)
        self.assertEqual(merged, [row, other])
        self.assertEqual(live.csv_bytes(merged), live.csv_bytes([row, other]))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            history.replace_quarter([row, other], [], self.first, self.last)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'legacy.csv.gz'
            with gzip.open(path, 'wt', newline='') as fh:
                writer = csv.DictWriter(fh, fieldnames=live.BASE_FIELDS)
                writer.writeheader()
                writer.writerow(dict(row, date='2026-12-01'))
            self.assertEqual(live.read_rows(path, legacy_live=True)[0]['period'], 'live')
            with self.assertRaises(ValueError):
                live.read_rows(path)


if __name__ == '__main__':
    unittest.main()
