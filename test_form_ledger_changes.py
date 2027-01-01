"""Owner 2 Jan 2027: the ledger records what a form guide shows: up or down in weight and class, and the last track."""
import json
from pathlib import Path
import tempfile
import unittest

from operations import form_ledger as ledger, form_ledger_refresh as refresh


class ClassScale(unittest.TestCase):
    def test_every_common_way_of_writing_a_class(self):
        for text, want in (('MDN-SW', 45), ('3UP BM56 HCP', 56), ('BenchMark 100', 100), ('CL1 HCP', 54), ('3UP CL2 50+ HCP', 58), ('0 - 56 HCP', 56),
                           ('0-64 HCP', 64), ('3UP RTG 58+ HCP', 58), ('RTG66+', 66), ('Restricted 58', 58), ('58+', 58), ('LISTED HCP', 100),
                           ('at the rate of 1% for TAB races.LISTED', 100), ('races.GROUP 3', 105), ('G1', 115), ('Open', 90)):
            self.assertEqual(ledger.class_level(text), want, text)

    def test_unclear_and_jumps_stay_blank(self):
        for text in (None, '', 'HCP', 'Handicap', 'Quality', '2Y HCP', 'Class B', 'No Metro Wins', 'Maiden Hurdle', 'Restricted Stpl', 'BM5', 'BM999'):
            self.assertIsNone(ledger.class_level(text), text)


class SinceLast(unittest.TestCase):
    def test_up_five_kilos_and_down_in_class(self):
        row = dict(weight_kg=58, race_class='BM78')
        ledger.since_last(row, dict(weight_kg=53, race_class='LISTED HCP', track_condition='Good4'))
        self.assertEqual((row['weight_change_kg'], row['class_level_change'], row['last_track_condition']), (5, -22, 'Good4'))

    def test_unknown_is_blank_not_zero(self):
        row = dict(weight_kg=58, race_class='Handicap')
        ledger.since_last(row, dict(weight_kg=None, race_class='BM64'))
        self.assertEqual(set(row), {'weight_kg', 'race_class'})
        row = dict(weight_kg=580, race_class=None)
        ledger.since_last(row, dict(weight_kg=55))
        self.assertNotIn('weight_change_kg', row)

    def test_short_heavy_label(self):
        self.assertTrue(ledger.wet_rating('HVY (8)'))
        self.assertFalse(ledger.wet_rating('GOOD (4)'))


def row(day, horse='Alpha', **extra):
    return dict(dict.fromkeys(ledger.FIELDS_V1, ''), date=day, country='AU', meeting='Ipswich', horse=horse, race_class='Maiden', weight_kg='57.0',
                outcome_status='ran', form_source='krok/betfair', **extra)


class Refresh(unittest.TestCase):
    def test_changes_ratings_and_repeat_runs(self):
        rows = [row('2021-01-01'), dict(row('2021-01-15'), race_class='Benchmark 58', weight_kg='54.5'), dict(row('2021-02-01'), meeting='Randwick')]
        rated = {('2021-01-01', 'ipswich'): 'Soft 6'}
        for _ in range(2):                                          # a second run changes nothing
            refresh.refresh(rows, rated, {})
            self.assertEqual((rows[0]['track_condition'], rows[0]['track_condition_source'], rows[0]['weight_change_kg']), ('Soft 6', 'rq_stewards', None))
            self.assertEqual((rows[1]['weight_change_kg'], rows[1]['class_level_change'], rows[1]['last_track_condition']), (-2.5, 13, 'Soft 6'))
            self.assertFalse(rows[1]['track_condition'])
            self.assertEqual((rows[2]['weight_change_kg'], rows[2]['class_level_change']), (2.5, -13))

    def test_doubtful_starts_break_the_chain(self):
        for doubt in (dict(outcome_status=''), dict(form_source='')):
            rows = [row('2021-01-01'), row('2021-01-15'), dict(row('2021-02-01'), **({} if 'outcome_status' in doubt else doubt))]
            if 'outcome_status' in doubt:
                rows[1].update(doubt)
            refresh.refresh(rows, {}, {})
            self.assertIsNone(rows[2]['weight_change_kg'])
        rows = [row('2021-01-01'), row('2021-01-15'), dict(row('2021-01-15'), meeting='Cairns'), row('2021-02-01')]      # two horses, one name
        refresh.refresh(rows, {}, {})
        self.assertIsNone(rows[3]['weight_change_kg'])

    def test_scratching_is_not_a_start(self):
        rows = [row('2021-01-01'), dict(row('2021-01-15'), weight_kg='60', scratched='true', outcome_status='scratched'), dict(row('2021-02-01'), weight_kg='58')]
        refresh.refresh(rows, {}, {})
        self.assertEqual(rows[2]['weight_change_kg'], 1)

    def test_sealed_years_are_refused(self):
        with self.assertRaises(ValueError):
            refresh.refresh([row('2024-01-01')], {}, {})

    def test_reports_must_agree_and_old_files_still_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            for day, code, value in (('2021-01-01', 'gcst', 'Soft 5'), ('2021-01-01', 'gcpt', 'Synthetic'), ('2021-01-02', 'ipsw', 'GOOD (4)'),
                                     ('2021-01-03', 'ipsw', ''), ('2024-01-02', 'ipsw', 'Good 4'), ('2021-01-04', 'zzzz', 'Good 4')):
                path = Path(tmp, 'stewards', day, code + '.json')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(dict(date=day, meeting=code, header=dict(track_rating=value))))
            self.assertEqual(refresh.ratings(Path(tmp)), {('2021-01-02', 'ipswich'): 'GOOD (4)'})
            old = Path(tmp, 'old.csv.gz')
            fields, ledger.FIELDS = ledger.FIELDS, ledger.FIELDS_V1
            try:
                old.write_bytes(ledger.csv_bytes([row('2021-01-01')]))
            finally:
                ledger.FIELDS = fields
            self.assertEqual(ledger.read_rows(old)[0]['horse'], 'Alpha')
            old.write_bytes(ledger.csv_bytes(ledger.read_rows(old)))
            self.assertIn('weight_change_kg', ledger.read_rows(old)[0])


if __name__ == '__main__':
    unittest.main()
