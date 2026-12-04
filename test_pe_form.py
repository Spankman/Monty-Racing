"""PuntersEdge race-form enrichment with synthetic responses (no licensed data)."""
import math
import unittest
from unittest.mock import patch

from operations import pe_form_enrichment as pe


def run(day, pos, dist, cls='BenchMark 64', status='ran'):
    return dict(date=day, position=pos, distance_m=dist, race_class=cls, status=status)


FORM = dict(distance_m=1400, source=dict(coverage_from='2025-05-28'), runners=[
    dict(number=1, name='Alpha Star', runs=[run('2026-11-26', 1, 1200), run('2026-11-01', 3, 1200),
                                            run('2026-10-01', 1, 1000), run('2026-09-01', 5, 1100),
                                            run('2026-08-01', 2, 1100), run('2026-12-03', 1, 1400),
                                            run('2026-11-29', None, 1200, status='scratched')]),
    dict(number=2, name='Debut Dancer', runs=[])])


class Cache:
    def __init__(self): self.data = {}
    def get(self, rid): return self.data.get(rid)
    def put(self, rid, form): self.data[rid] = form
    def flush(self): pass


class PEForm(unittest.TestCase):
    def snapshot(self):
        rows = [dict(meeting='Gosford', race='7', number='1', horse='Alpha Star', distance_km=1.4, benchmark_class=70.0),
                dict(meeting='Gosford', race='7', number='2', horse='Debut Dancer', distance_km=1.4)]
        return dict(runners=rows)

    def go(self, snap, cache, calls):
        def fetch(ids, cap):
            calls.extend(ids); return {i: FORM for i in ids}
        with patch.dict('os.environ', {'MONTY_PE_FORM': 'on'}):
            return pe.enrich(snap, '2026-12-03', [dict(meeting='Gosford', race=7, race_id='r7')], fetch=fetch, cache=cache)

    def test_features_use_only_prior_ran_starts(self):
        snap, calls = self.snapshot(), []
        audit = self.go(snap, Cache(), calls)
        row = snap['runners'][0]
        self.assertEqual(audit['status'], 'ENRICHED')
        self.assertAlmostEqual(row['days_since_run_log'], math.log1p(7))   # 26 Nov; same-day and scratched ignored
        self.assertAlmostEqual(row['distance_change_km'], 0.2)
        self.assertEqual(row['benchmark_class_change'], 6.0)
        self.assertAlmostEqual(row['last3_win_rate'], (2 + .3) / 6)
        self.assertAlmostEqual(row['last5_win_rate'], (2 + .5) / 10)
        self.assertNotIn('observed_win_rate', row)   # career totals incomplete: left missing
        self.assertNotIn('days_since_run_log', snap['runners'][1])

    def test_jockey_and_trainer_changed(self):
        runner = dict(jockey='Dylan Caboche', trainer='Brent Hull',
                      runs=[dict(run('2026-11-26', 3, 1200), jockey='Caitlin Tootell', trainer='Hull Brent')])
        out = pe.features('2026-12-03', 1200, None, runner)
        self.assertEqual((out['jockey_changed'], out['trainer_changed']), (1.0, 0.0))   # name order ignored
        runner['jockey'] = 'NOT NOTIFIED'
        self.assertNotIn('jockey_changed', pe.features('2026-12-03', 1200, None, runner))

    def test_beaten_fav_step_up_from_pe_runs(self):
        fav_lost = dict(runs=[dict(run('2026-11-26', 3, 1200), sp=2.6, sp_note='F')])
        fav_won = dict(runs=[dict(run('2026-11-26', 1, 1200), sp=2.6, sp_note='F')])
        not_fav = dict(runs=[dict(run('2026-11-26', 3, 1200), sp=8.0, sp_note=None)])
        no_sp = dict(runs=[run('2026-11-26', 3, 1200)])
        self.assertEqual(pe.beaten_fav_step_up('2026-12-03', 1400, fav_lost), 1.0)
        self.assertEqual(pe.beaten_fav_step_up('2026-12-03', 1300, fav_lost), 0.0)   # only +100 m
        self.assertEqual(pe.beaten_fav_step_up('2026-12-03', 1400, fav_won), 0.0)
        self.assertEqual(pe.beaten_fav_step_up('2026-12-03', 1400, not_fav), 0.0)
        self.assertIsNone(pe.beaten_fav_step_up('2026-12-03', 1400, no_sp))      # unknown stays neutral

    def test_enrich_sets_pi_input_without_overwriting_rq(self):
        snap, calls = self.snapshot(), []
        snap['runners'][1]['pi_beaten_fav_step_up'] = 1.0   # e.g. from RQ
        self.go(snap, Cache(), calls)
        self.assertNotIn('pi_beaten_fav_step_up', snap['runners'][0])   # synthetic runs carry no SP
        self.assertEqual(snap['runners'][1]['pi_beaten_fav_step_up'], 1.0)

    def test_cache_avoids_second_purchase(self):
        cache, calls = Cache(), []
        self.go(self.snapshot(), cache, calls)
        audit = self.go(self.snapshot(), cache, calls)
        self.assertEqual(calls, ['r7'])
        self.assertEqual((audit['fetched'], audit['cached']), (0, 1))

    def test_skips_races_already_enriched_and_disabled_by_default(self):
        snap, calls = self.snapshot(), []
        for row in snap['runners']:
            row['days_since_run_log'] = 1.0
        self.go(snap, Cache(), calls)
        self.assertEqual(calls, [])
        self.assertEqual(pe.enrich(self.snapshot(), '2026-12-03', [])['status'], 'DISABLED')

    def test_failure_never_raises(self):
        def broken(ids, cap): raise OSError('down')
        with patch.dict('os.environ', {'MONTY_PE_FORM': 'on'}):
            audit = pe.enrich(self.snapshot(), '2026-12-03', [dict(meeting='Gosford', race=7, race_id='r7')],
                              fetch=broken, cache=Cache())
        self.assertEqual(audit['status'], 'PE_FORM_UNAVAILABLE')


if __name__ == '__main__':
    unittest.main()
