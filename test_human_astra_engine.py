"""Synthetic end-to-end check of the parallel engine (build → shards → cells → combine)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from research import human_astra_engine as eng
from research import human_astra_sweep_20261230 as sw
from test_human_astra_mar_20261230 import write_ledger


class EngineTests(unittest.TestCase):
    def test_parallel_pipeline_matches_shape(self):
        with tempfile.TemporaryDirectory() as root, patch.object(sw, 'RANDOM_MIXES', 100), patch.object(sw, 'REPS', 100):
            write_ledger(root, signal=1.2)
            feats = Path(root) / 'f.npz'
            eng.build(root, feats)
            shards, cells = Path(root) / 'shards', Path(root) / 'cells'
            shards.mkdir(), cells.mkdir()
            for i in range(3):
                eng.shard(feats, i, 3, shards / f'{i}.json')
            for label in ('season:winter', 'venue:metro', 'type:maiden'):
                eng.cell(feats, label, cells / f"{label.replace(':', '_')}.json")
            summary, report = Path(root) / 's.md', Path(root) / 'r.json'
            eng.combine(feats, shards, cells, summary, report)
            r = json.loads(report.read_text())
            text = summary.read_text()
        self.assertEqual(r['shards'], 3)
        self.assertLess(r['candidate_A']['d2021'], 0)
        self.assertLess(r['candidate_A']['boot2022'][0], 0)
        self.assertEqual(set(r['categories']), set(eng.CELLS))
        self.assertIn('skipped', r['categories']['going:wet'])
        self.assertIn('parallel engine', text)
        self.assertIn('season:winter', text)

    def test_stage3_runs_on_synthetic(self):
        with tempfile.TemporaryDirectory() as root, patch.object(sw, 'REPS', 50):
            write_ledger(root, signal=1.2)
            feats = Path(root) / 'f.npz'
            eng.build(root, feats)
            eng.stage3(feats, Path(root) / 's.md', Path(root) / 'r.json')
            r = json.loads((Path(root) / 'r.json').read_text())
            text = (Path(root) / 's.md').read_text()
        self.assertEqual(len(r['cells']), 8)
        self.assertIn('Stage 3', text)
        self.assertIn('2022', r['combined'])

    def test_every_cell_label_has_a_mask(self):
        import numpy as np
        m = dict(season=np.array(['winter']), saturday=np.array([True]), metro=np.array([True]),
                 going=np.array(['good']), cat=np.array(['benchmark']), field=np.array([10]), dist=np.array([1400.]))
        for label in eng.CELLS:
            self.assertEqual(eng.cell_mask(label, m).shape, (1,))


if __name__ == '__main__':
    unittest.main()
