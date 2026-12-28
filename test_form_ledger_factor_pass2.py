from pathlib import Path
import unittest

import numpy as np

from research import form_ledger_factor_pass2 as study


class LedgerFactorPass2(unittest.TestCase):
    def test_sealed_request_rejected_before_read(self):
        with self.assertRaisesRegex(ValueError, 'outside_preregistration'):
            study.read(Path('/does-not-exist'), (2024,))

    def test_factors_preserve_unknowns_and_poor_form(self):
        self.assertEqual(study.factors({}), (None, None, None, False))
        row = dict(last5_positions='[6,7,8,9,6]', days_since_last='18',
                   class_change='-4', distance_change_m='200')
        self.assertEqual(study.factors(row), ('fit', 'up', 'drop', True))
        self.assertEqual(study.factors(dict(row, prep_stage='3', last5_positions='[null,7,8,9,6]')),
                         ('third', 'up', 'drop', False))

    def test_frozen_comparison_on_synthetic_complete_fields(self):
        fields = []
        for i in range(1, 29):
            rows = [dict(prep_stage='3', days_since_last='18', last5_positions='[5,6,7,8,9]',
                         distance_change_m='200', class_change='-5', sp='3', finish_position='1'),
                    dict(days_since_last='10', last5_positions='[6,6,7,8,9]', distance_change_m='0',
                         class_change='0', sp='4', finish_position='2')]
            fields.append(((f'2020-01-{i:02}', 'Synthetic', '1'), rows, [3, 4], [1, 0]))
        data = study.arrays(fields)
        coefficients = [study.fit(data, i) for i in (None, 0, 1, 2)]
        p = study.probabilities(study.design(data, 0) @ coefficients[1], data)
        np.testing.assert_allclose(p.reshape(-1, 2).sum(axis=1), 1)
        report = study.report_split(data, coefficients)
        self.assertLess(report['factors']['prep']['delta_logloss'], 0)
        result = study.decision(report, report)
        self.assertEqual(result['factors']['prep'], 'insufficient coverage')
        self.assertEqual(result['exemptions'], 'retain existing exemptions')
        self.assertIn('2023 validation', study.render(dict(development=report, validation=report,
                                                          decision=result)))
