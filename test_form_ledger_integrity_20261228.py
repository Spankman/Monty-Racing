import unittest

from research.form_ledger_integrity_20261228 import inspect


class FormLedgerIntegrityTest(unittest.TestCase):
    row = dict(date='2022-01-01', period='history_dev', country='AU', race='1', meeting='Test',
               number='1', horse='Synthetic', field_size='1', prep_stage='2', days_since_last='12',
               last5_positions='[7, null]', source='betfair+krok', outcome_status='loss_flag_only',
               start_time='2022-01-01T08:00:00Z', form_time='2022-01-01T08:00:00Z')

    def test_explicit_missing_values_and_leakage_diagnostics(self):
        result = inspect([self.row], 2022)
        counts = result['counts']
        self.assertEqual(counts['form_clock_at_or_after_jump'], 1)
        self.assertEqual(counts['last5_any_unknown_position'], 1)
        self.assertEqual(counts['valid_bookmaker_sp'], 0)
        self.assertEqual(counts['prep_gap_inconsistent'], 0)
        self.assertEqual(counts['binary_outcome_only'], 1)

    def test_identity_conflicts_and_roster_mismatch(self):
        result = inspect([self.row, dict(self.row, horse='Another'), dict(self.row, race='2')], 2022)
        self.assertEqual(result['counts']['duplicate_saddlecloth_rows'], 1)
        self.assertEqual(result['counts']['starter_count_mismatch'], 1)
        self.assertEqual(result['identity_on_multiple_races_same_day'], 1)

    def test_scope_gate_precedes_iteration_and_filters_partition_dates(self):
        def forbidden():
            self.fail('must not open iterator')
            yield {}
        with self.assertRaisesRegex(ValueError, 'inadmissible_year'):
            inspect(forbidden(), 2024)
        with self.assertRaisesRegex(ValueError, 'archive_period_mismatch'):
            inspect([dict(self.row, date='2024-01-01')], 2022)
