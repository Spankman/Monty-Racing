"""Rider/trainer ride table and connections inputs (synthetic data only)."""
import gzip
import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from operations import connections_rides as cr  # first: puts the frozen monty package on the path
from history_features import residual


def o(d):
    return date.fromisoformat(d).toordinal()


STORE = {'ALPHASTAR': [(o('2026-11-10'), 'doomben', 3, 1, 0.25)], 'BETA': [(o('2026-11-10'), 'doomben', 3, 0, 0.10)],
         'GAMMA': [(o('2026-09-01'), 'ascot', 3, 1, 0.40)]}


class Connections(unittest.TestCase):
    def table(self):
        sources = [[('2026-11-10', 'Doomben', 'Alpha Star (NZ)', 'Ms Jane Rider', 'Bob Trainer'),
                    ('2026-11-10', 'Doomben', 'Beta', 'Rider Jane', 'Bob Trainer'),
                    ('2026-11-10', 'Doomben', 'Not In Betfair', 'Jane Rider', 'Bob Trainer')],
                   [('2026-11-10', 'DOOM', 'Alpha Star', 'Someone Else', None),      # later source: duplicate ride ignored
                    ('2026-09-01', 'ASCOT', 'Gamma', 'Jane Rider', None)]]
        raw, n = cr.build(STORE, sources)
        self.assertEqual(n, 3)
        return cr.load(raw)

    def test_values_follow_frozen_formulas(self):
        t = self.table()
        day = '2026-12-05'
        rides = sorted([(o('2026-09-01'), 1, .40), (o('2026-11-10'), 1, .25), (o('2026-11-10'), 0, .10)])
        out = cr.features(day, t, 'Jane Rider', 'Bob Trainer')
        self.assertAlmostEqual(out['jockey_year_residual'], residual(rides, o(day), 365, 20))
        self.assertAlmostEqual(out['jockey_90d_residual'], residual(rides, o(day), 90, 20))
        pair = [(o('2026-11-10'), 1, .25), (o('2026-11-10'), 0, .10)]
        self.assertAlmostEqual(out['trainer_year_residual'], residual(pair, o(day), 365, 20))
        self.assertAlmostEqual(out['jockey_trainer_residual'], residual(pair, o(day), 365, 10))
        self.assertEqual(cr.features(day, t, 'NOT NOTIFIED', ''), {})

    def test_enrich_fills_missing_only(self):
        t = self.table()
        rows = [dict(horse='X', _jockey='Jane Rider', _trainer='Bob Trainer', jockey_year_residual=0.5),
                dict(horse='Y')]
        audit = cr.enrich(dict(runners=rows), '2026-12-05', table=t)
        self.assertEqual(rows[0]['jockey_year_residual'], 0.5)
        self.assertIn('trainer_90d_residual', rows[0])
        self.assertNotIn('jockey_year_residual', rows[1])
        self.assertEqual(audit['runners_with_rider'], 1)

    def test_rq_wrapped_rider_rejoined(self):
        text = ('1st: $10,000\n1 1:00PM MAIDEN PLATE 1200M\n01. Alpha Star  (3) 58\n'
                '1-8 DOOM 1200 Good4 10/11/2026 MDN (Race 1)        Ms Georgina   (3) 58     $20,000 $1 $3 $3 $3\n'
                '                                                    Cartwright\n')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'rq/form/2026-11-20'); p.mkdir(parents=True)
            (p / 'DOOM.txt.gz').write_bytes(gzip.compress(text.encode()))
            rides = list(cr.rq_rides(d))
        self.assertEqual(cr.key(rides[0][3]), 'cartwright georgina')

    def test_disabled_by_default_and_never_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(cr.enrich(dict(runners=[]), '2026-12-05')['status'], 'DISABLED')
        with patch.dict(os.environ, {'MONTY_CONNECTIONS': 'on', 'MONTY_CONNECTIONS_PATH': '/nonexistent'}):
            self.assertEqual(cr.enrich(dict(runners=[]), '2026-12-05')['status'], 'CONNECTIONS_UNAVAILABLE')


if __name__ == '__main__':
    unittest.main()
