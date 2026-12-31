"""Synthetic checks for the always-on edge hunter (research/edge_hunter.py)."""
from datetime import date
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from research import edge_hunter as eh
from research import human_astra_engine as eng
from research import human_astra_sweep_20261230 as sw
from test_human_astra_mar_20261230 import write_ledger


class TierTests(unittest.TestCase):
    def test_class_tiers(self):
        self.assertEqual(eh.tier('Group 1'), 'group1')
        self.assertEqual(eh.tier('G3'), 'group2_3')
        self.assertEqual(eh.tier('Listed'), 'listed')
        self.assertEqual(eh.tier('Maiden'), 'maiden')
        self.assertEqual(eh.tier('BM58'), 'bm63_down')
        self.assertEqual(eh.tier('Benchmark 70'), 'bm64_77')
        self.assertEqual(eh.tier('BM84'), 'bm78plus')
        self.assertEqual(eh.tier('Class 3'), 'class_restricted')

    def test_schedule_new_pass_nightly(self):
        self.assertEqual(eh.schedule(date(2027, 1, 1)), (0, 0))
        self.assertEqual(eh.schedule(date(2027, 1, 2)), (1, 0))
        self.assertEqual(eh.schedule(date(2027, 1, 10)), (9, 0))

    def test_new_pass_tries_new_combinations(self):
        a = {tuple(w) for w in eh.mixes(0, 'season=winter')}
        b = {tuple(w) for w in eh.mixes(1, 'season=winter')}
        self.assertFalse(a & b)


class PipelineTests(unittest.TestCase):
    def test_night_and_board(self):
        with tempfile.TemporaryDirectory() as root, patch.object(eh, 'RANDOM_PER_CELL', 50), \
                patch.object(eh, 'MIN_RACES', {2021: 100, 2022: 100}), patch.object(eh, 'NIGHTS', 1):
            write_ledger(root, signal=1.2)
            feats = Path(root) / 'f.npz'
            eng.build(root, feats)
            f = dict(np.load(feats, allow_pickle=False))
            cells = eh.catalogue(f)
            self.assertIn('class=maiden', cells)
            self.assertTrue(any('&' in c for c in cells))
            out = Path(root) / 'n.json'
            eh.night(feats, out, '2027-01-01', workers=2)
            r = json.loads(out.read_text())
            ledger = Path(root) / 'ledger.jsonl'
            ledger.write_text(json.dumps(r) + '\n')
            md = Path(root) / 'board.md'
            eh.board(ledger, md, feats)
            text = md.read_text()
        self.assertEqual(r['catalogue'], len(r['cells']))
        done = [c for c in r['cells'] if c['verdict'] != 'skipped']
        self.assertTrue(done)
        self.assertTrue(all('z2022' in c and c['tried'] > 0 for c in done))
        self.assertIn('edge hunter', text)


if __name__ == '__main__':
    unittest.main()
