"""Synthetic RQ form-guide fixtures (no Racing Queensland data committed)."""
import math
import unittest
from unittest.mock import patch

import rq_form
from operations import rq_enrichment

GUIDE = """                         TAB Example Park Form Guide
3/12/2026                                                    Page 1 of 9

1 02:07PM EXAMPLE BENCHMARK 65
Handicap 1400M
Prizemoney: 1st: $20000 2nd: $6000
01. Alpha Star (NZ)                                                         (1) 58 J Rider
Career:12-3-2-1 $90,000 Firm: 0-0-0-0
4-9 GCST 1200 Good4 1/06/2026 BM60 (Race 3)          58 J Rider (2) 58     $20,000
2-8 DOOM 1400 Soft5 20/06/2026 BM65 (Race 5)         58 J Rider (2) 58     $20,000
1-10 FR. 1600 Soft 5/08/2026 3Y COND WFA (Race 1)    58 J Rider (2) 58     $20,000
6-12 E FM 1600 Good4 2/11/2026 F&M CL
                                                                      (Race 7)
   Trial - 3 1.2L GCST (Trial 4) Thursday, November 26, 2026 (No Res) 1050m J Rider Good4 1-05.06 1st-X
1-9 SCST 1200 Good4 26/11/2026 BM58 (Race 2)         58 J Rider (2) 58     $20,000
5-9 IPSW 1400 Good4 3/12/2026 BM65 (Race 1)          58 J Rider (2) 58     $20,000
02. Debut Dancer                                                            (2) 56 K Rider
Career:0-0-0-0 Firm: 0-0-0-0
1st..........................................2nd....................
"""


class RQForm(unittest.TestCase):
    def setUp(self):
        self.race = rq_form.parse(GUIDE)[1]

    def test_parse_wrapped_header_and_starts(self):
        self.assertEqual((self.race['distance_m'], rq_form.numeric_class(self.race['class_text'])), (1400, 65.0))
        alpha = self.race['runners']['1']
        self.assertEqual(alpha['career'], (12, 3, 2, 1))
        self.assertEqual([s['venue'] for s in alpha['starts']], ['GCST', 'DOOM', 'FR.', 'E FM', 'SCST', 'IPSW'])
        self.assertNotIn('Trial', [s['venue'] for s in alpha['starts']])

    def test_v6_definitions_and_same_day_leak_excluded(self):
        values, audit = rq_form.features('2026-12-03', self.race, self.race['runners']['1'])
        # The 3/12 run is on race day (regenerated guide) and must be ignored.
        self.assertAlmostEqual(values['days_since_run_log'], math.log1p(7))
        self.assertEqual((values['quick_backup_7d'], values['resuming_60d']), (1.0, 0.0))
        self.assertAlmostEqual(values['distance_change_km'], 0.2)
        self.assertEqual((values['up_200m'], values['down_200m']), (1.0, 0.0))
        self.assertEqual(values['benchmark_class_change'], 7.0)
        # Career line excludes the same-day run here (12 starts, 5 listed before cutoff).
        self.assertAlmostEqual(values['observed_win_rate'], (3 + .5) / (12 + 5))
        self.assertAlmostEqual(values['last3_win_rate'], (2 + .3) / 6)   # FR win, E FM 6th, SCST win
        self.assertAlmostEqual(values['last5_win_rate'], (2 + .5) / 10)
        self.assertNotIn('year_starts_log', values)  # five listed, all inside a year: count unknown

    def test_debut_matches_v6_empty_history(self):
        values, _ = rq_form.features('2026-12-03', self.race, self.race['runners']['2'])
        self.assertEqual(values['observed_starts_log'], 0.0)
        self.assertAlmostEqual(values['observed_win_rate'], .1)
        self.assertNotIn('days_since_run_log', values)

    def test_inconsistent_career_blocks_history_only(self):
        runner = dict(self.race['runners']['1'], career=(3, 1, 0, 0))
        values, audit = rq_form.features('2026-12-03', self.race, runner)
        self.assertIn('blocked', audit)
        self.assertIn('days_since_run_log', values)
        self.assertNotIn('observed_win_rate', values)

    def test_trial_guides_detected(self):
        self.assertTrue(rq_form.is_race_meeting(GUIDE))
        self.assertFalse(rq_form.is_race_meeting(GUIDE.replace('1st: $20000', '')))


class Enrichment(unittest.TestCase):
    def snapshot(self, name='Alpha Star', distance=1.4):
        rows = [dict(meeting='Example Park', race='1', number='1', horse=name, odds=3.0, distance_km=distance),
                dict(meeting='Example Park', race='1', number='2', horse='Debut Dancer', odds=2.0, distance_km=distance,
                     benchmark_class=99.0)]
        return dict(runners=rows)

    def fetch(self, day):
        return [dict(code='expk', url='https://example.invalid/frm.pdf', pdf_sha256='0' * 64, text=GUIDE)]

    def test_disabled_by_default(self):
        snap = self.snapshot()
        with patch.dict('os.environ', {}, clear=False):
            self.assertEqual(rq_enrichment.enrich(snap, '2026-12-03', fetch=self.fetch)['status'], 'DISABLED')
        self.assertNotIn('days_since_run_log', snap['runners'][0])

    def test_matched_race_enriched_without_overwriting(self):
        snap = self.snapshot()
        with patch.dict('os.environ', {'MONTY_RQ_FORM': 'on'}):
            audit = rq_enrichment.enrich(snap, '2026-12-03', fetch=self.fetch)
        self.assertEqual(audit['status'], 'ENRICHED')
        self.assertAlmostEqual(snap['runners'][0]['days_since_run_log'], math.log1p(7))
        self.assertEqual(snap['runners'][1]['benchmark_class'], 99.0)  # existing input kept

    def test_name_or_distance_mismatch_leaves_race_unchanged(self):
        for snap in (self.snapshot(name='Someone Else'), self.snapshot(distance=1.2)):
            with patch.dict('os.environ', {'MONTY_RQ_FORM': 'on'}):
                audit = rq_enrichment.enrich(snap, '2026-12-03', fetch=self.fetch)
            self.assertEqual(audit['status'], 'NO_MATCHING_QLD_RACES')
            self.assertNotIn('days_since_run_log', snap['runners'][0])

    def test_fetch_failure_never_raises(self):
        def broken(day):
            raise OSError('network down')
        snap = self.snapshot()
        with patch.dict('os.environ', {'MONTY_RQ_FORM': 'on'}):
            self.assertEqual(rq_enrichment.enrich(snap, '2026-12-03', fetch=broken)['status'], 'RQ_FORM_UNAVAILABLE')
        self.assertNotIn('days_since_run_log', snap['runners'][0])


if __name__ == '__main__':
    unittest.main()
