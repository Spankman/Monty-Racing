import unittest

from race_class_strata import class_stratum


class ClassificationTest(unittest.TestCase):
    def test_exact_benchmark_and_class_are_distinct(self):
        for text, group, number in [('BM55', 'BM_50_55', 55), ('Benchmark 56', 'BM_56_60', 56),
                                    ('BM85', 'BM_79_85', 85), ('BM86', 'BM_86_PLUS', 86),
                                    ('Class 6', 'CLASS_6', None), ('0–58 Hcp', 'RESTRICTED_RATINGS', None),
                                    ('Group 2', 'GROUP_2', None), ('Open Handicap', 'OPEN_HANDICAP', None)]:
            self.assertEqual(class_stratum(text, 'AU'), ('MAPPED', group, number))

    def test_missing_conflicts_and_cross_country_fail_closed(self):
        for label, country, status in [('BM64 Class 2', 'AU', 'AMBIGUOUS'),
                                       ('BM64 / BM65', 'AU', 'AMBIGUOUS'),
                                       ('Prize $100000', 'AU', 'UNMAPPED'),
                                       ('BM48', 'AU', 'UNMAPPED'),
                                       ('BM64', 'NZ', 'JURISDICTION_UNMAPPED'),
                                       (None, 'AU', 'MISSING')]:
            self.assertEqual(class_stratum(label, country)[0], status)
