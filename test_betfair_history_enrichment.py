"""Betfair horse-history inputs: parity with the canonical V6 builder (synthetic data only)."""
import math
import os
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from operations import betfair_history_enrichment as bh
from history_features import build_features

HISTORY = [  # date, track, distance, won, market probability
    ('2026-06-01', 'Eagle Farm', 1200, 0, 0.20), ('2026-07-10', 'Doomben', 1350, 1, 0.25),
    ('2026-09-02', 'Eagle Farm', 1200, 1, 0.30), ('2026-10-20', 'Gold Coast', 1600, 0, 0.10),
    ('2026-11-15', 'Eagle Farm', 1300, 0, 0.15)]


def canonical(prediction_day):
    rows = []
    for i, (d, track, dist, y, mp) in enumerate(HISTORY + [(prediction_day, 'Eagle Farm', 1200, 0, 0.2)]):
        for sel, name, p, won in (('1', 'Alpha Star', mp, y), ('2', 'Other Horse', 1 - mp, 1 - y)):
            rows.append(dict(date=d, WIN_MARKET_ID=str(i), SELECTION_ID=sel, name_key=name.lower().replace(' ', ''),
                             TRACK=track, DISTANCE=dist, market_probability=p, y=won, enriched_eligible=True,
                             barrier=np.nan, jockey='', trainer='', going='unknown', class_text='',
                             allocated_weight=np.nan, claim_kg=np.nan, age=np.nan, is_gelding=np.nan,
                             first_after_gelding=np.nan, blinkers_first=np.nan, blinkers_off=np.nan,
                             tongue_tie_first=np.nan, winkers_first=np.nan))
    frame = pd.DataFrame(rows)
    rows_out, X, names = build_features(frame, prediction_date=prediction_day)
    target = [i for i, r in enumerate(rows_out.itertuples()) if r.date == prediction_day and r.SELECTION_ID == '1'][0]
    return dict(zip(names, X[target]))


def store_for(history):
    from datetime import date
    return {'ALPHASTAR': [(date.fromisoformat(d).toordinal(), bh.track_key(t), bh.band(dist), y, mp)
                          for d, t, dist, y, mp in history]}


class BetfairHistory(unittest.TestCase):
    def test_matches_canonical_builder(self):
        day = '2026-12-05'
        expected = canonical(day)
        got = bh.features(day, store_for(HISTORY)['ALPHASTAR'], 'Eagle Farm', 1200)
        for name in bh.FEATURES:
            self.assertAlmostEqual(got[name], expected[name], places=9, msg=name)

    def test_enrich_fills_only_missing_and_handles_debutants(self):
        rows = [dict(meeting='Eagle Farm', race='1', number='1', horse='Alpha Star (NZ)', distance_km=1.2,
                     last3_win_rate=0.5),
                dict(meeting='Eagle Farm', race='1', number='2', horse='First Timer', distance_km=1.2),
                dict(meeting='Eagle Farm', race='1', number='3', horse='Unknown Name', distance_km=1.2)]
        snap = dict(runners=rows)
        audit = bh.enrich(snap, '2026-12-05', store=store_for(HISTORY), debutants={'FIRSTTIMER'})
        self.assertEqual(rows[0]['last3_win_rate'], 0.5)                 # existing value kept
        self.assertAlmostEqual(rows[0]['observed_starts_log'], math.log1p(5))
        self.assertEqual(rows[1]['observed_starts_log'], 0.0)            # confirmed debutant
        self.assertNotIn('observed_starts_log', rows[2])                 # unmatched name stays missing
        self.assertEqual((audit['runners_matched'], audit['runners_debut'], audit['runners_unmatched']), (1, 1, 1))

    def test_store_round_trip_and_same_day_names_ambiguous(self):
        frame = pd.DataFrame(dict(SELECTION_NAME=['Alpha Star', 'Alpha Star', 'Beta'], date=['2026-01-01'] * 3,
                                  TRACK=['Doomben', 'Ascot', 'Doomben'], DISTANCE=['1200'] * 3, y=[1, 0, 0],
                                  market_probability=[.5, .2, .5]))
        store = bh.load_store(bh.build_store([frame]))
        self.assertNotIn('ALPHASTAR', store)
        self.assertEqual(store['BETA'][0][1:], ('doomben', 3, 0, 0.5))

    def test_name_reuse_gap_keeps_later_record(self):
        frame = pd.DataFrame(dict(SELECTION_NAME=['Gamma'] * 3, date=['2020-01-01', '2020-02-01', '2026-01-01'],
                                  TRACK=['Doomben'] * 3, DISTANCE=['1200'] * 3, y=[1, 1, 0], market_probability=[.5] * 3))
        store = bh.load_store(bh.build_store([frame]))
        self.assertEqual(len(store['GAMMA']), 1)

    def test_going_and_horse_jockey_from_pe_runs(self):
        recent = [('2026-09-02', 'Eagle Farm', 'Soft6', 'J Smith'), ('2026-07-10', 'Doomben', 'Good4', 'Smith J'),
                  ('2026-11-15', 'Eagle Farm', 'Soft5', 'A Other'), ('2026-11-20', 'Nowhere', 'Soft5', 'J Smith')]
        history = store_for(HISTORY)['ALPHASTAR']
        out = bh.context_features('2026-12-05', history, recent, 'soft', 'j smith')
        day = 739590  # 2026-12-05
        from history_features import residual
        from datetime import date
        o = lambda d: date.fromisoformat(d).toordinal()
        self.assertAlmostEqual(out['going_win_residual'], residual([(o('2026-09-02'), 1, .30), (o('2026-11-15'), 0, .15)], o('2026-12-05'), 3650, 3))
        self.assertAlmostEqual(out['horse_jockey_residual'], residual([(o('2026-07-10'), 1, .25), (o('2026-09-02'), 1, .30)], o('2026-12-05'), 3650, 3))
        self.assertEqual(bh.context_features('2026-12-05', history, recent, None, ''), {})   # unknown going/rider: missing
        rq_style = [(d, 'DOOM', g, '') for d, _, g, _ in recent]   # RQ: venue codes, no riders
        out = bh.context_features('2026-12-05', history, rq_style, 'soft', 'j smith')
        self.assertIn('going_win_residual', out)
        self.assertNotIn('horse_jockey_residual', out)

    def test_context_mode_fills_only_going_and_rider_records(self):
        import tempfile
        raw = bh.build_store([pd.DataFrame(dict(SELECTION_NAME=['Alpha Star'], date=['2026-09-02'], TRACK=['Eagle Farm'],
                                                DISTANCE=['1200'], y=[1], market_probability=[.3]))])
        with tempfile.NamedTemporaryFile(suffix='.gz') as f:
            f.write(raw); f.flush()
            row = dict(meeting='Eagle Farm', horse='Alpha Star', distance_km=1.2, going_soft=1.0, _pe_jockey='J Smith',
                       _recent_runs=[('2026-09-02', 'Eagle Farm', 'Soft6', 'J Smith')])
            with patch.dict(os.environ, {'MONTY_BETFAIR_HISTORY': 'context', 'MONTY_BETFAIR_HISTORY_PATH': f.name}):
                audit = bh.enrich(dict(runners=[row]), '2026-12-05')
        self.assertEqual(audit['mode'], 'context')
        self.assertNotIn('observed_starts_log', row)
        self.assertIn('going_win_residual', row)
        self.assertIn('horse_jockey_residual', row)

    def test_disabled_by_default_and_never_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(bh.enrich(dict(runners=[]), '2026-12-05')['status'], 'DISABLED')
        with patch.dict(os.environ, {'MONTY_BETFAIR_HISTORY': 'on', 'MONTY_BETFAIR_HISTORY_PATH': '/nonexistent'}):
            self.assertEqual(bh.enrich(dict(runners=[]), '2026-12-05')['status'], 'BETFAIR_HISTORY_UNAVAILABLE')


if __name__ == '__main__':
    unittest.main()
