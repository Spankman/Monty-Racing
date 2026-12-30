"""Synthetic checks for Study 7 (no real stewards, Betfair or ledger data)."""
import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from research import study7_stewards_20261230 as s7

COLS = ['RACING_TYPE', 'STATE_CODE', 'LOCAL_MEETING_DATE', 'TRACK', 'RACE_NO', 'TAB_NUMBER', 'SELECTION_NAME',
        'WIN_BSP', 'WIN_RESULT', 'PLACE_RESULT', 'WIN_MARKET_ID']


def build(root, boost):
    """Prior QLD meeting each Saturday; horses 1-4 flagged checked (victim), 5-8 no comment; next start a week later.
    Flagged horses win more often than their BSP implies when boost > 1."""
    rng = np.random.default_rng(3)
    bf, st, led = Path(root, 'bf'), Path(root, 'st'), Path(root, 'led')
    for d in (bf, st, led):
        d.mkdir()
    rows_by_file, ledger = {}, {y: [] for y in (2020, 2021, 2022, 2023)}
    from datetime import date, timedelta
    day = date(2020, 1, 4)
    race_id = 0
    while day.year <= 2023:
        nxt = day + timedelta(days=7)
        if nxt.year > 2023:
            break
        names = [f'H{day.isoformat()}-{i}' for i in range(8)]
        doc = dict(date=day.isoformat(), meeting='tstc', races={'1': [
            dict(horse=n.upper(), comment='Was checked.', incidents=[dict(incident='checked_hampered_crowded',
                 role='victim', negated=False)]) for n in names[:4]]})
        Path(st, day.isoformat()).mkdir(exist_ok=True)
        Path(st, day.isoformat(), 'tstc.json').write_text(json.dumps(doc))
        for d_, track, mult in ((day, 'Testville', None), (nxt, 'Otherton', boost)):
            race_id += 1
            bsp = rng.uniform(2.5, 20, 8)
            p = (1 / bsp) / (1 / bsp).sum()
            if mult:
                p = p * np.where(np.arange(8) < 4, mult, 1)
                p /= p.sum()
            winner = rng.choice(8, p=p)
            for i, n in enumerate(names):
                rows_by_file.setdefault((d_.year, d_.month), []).append({
                    'RACING_TYPE': 'Thoroughbred', 'STATE_CODE': 'QLD', 'LOCAL_MEETING_DATE': d_.isoformat(),
                    'TRACK': track, 'RACE_NO': '1', 'TAB_NUMBER': str(i + 1), 'SELECTION_NAME': f'{i + 1}. {n}',
                    'WIN_BSP': f'{bsp[i]:.2f}', 'WIN_RESULT': 'WINNER' if i == winner else 'LOSER',
                    'PLACE_RESULT': 'LOSER', 'WIN_MARKET_ID': str(race_id)})
                ledger[d_.year].append(dict(date=d_.isoformat(), meeting=track, race='1', number=str(i + 1),
                                            finish_margin='1.0', race_class='BM58'))
        day += timedelta(days=7)
    for y in range(2020, 2024):
        for m in range(1, 13):
            with gzip.open(Path(bf, f'ANZ_Thoroughbreds_{y}_{m:02d}.csv.gz'), 'wt', newline='') as fh:
                w = csv.DictWriter(fh, fieldnames=COLS)
                w.writeheader()
                w.writerows(rows_by_file.get((y, m), []))
        with gzip.open(Path(led, f'{y}.csv.gz'), 'wt', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=['date', 'meeting', 'race', 'number', 'finish_margin', 'race_class'])
            w.writeheader()
            w.writerows(ledger[y])
    return bf, st, led


class Study7Tests(unittest.TestCase):
    def test_flags_and_grades(self):
        self.assertIsNone(s7.flags(dict(incidents=[dict(incident='held_up', role='unclear', negated=False)])))
        self.assertTrue(s7.flags(dict(incidents=[dict(incident='held_up', role='victim', negated=False)]))['S1'])
        self.assertFalse(s7.flags(dict(incidents=[dict(incident='held_up', role='victim', negated=True)]))['S1'])
        self.assertEqual(s7.grade('BM64 Handicap'), ('bm', 64))
        self.assertEqual(s7.grade('Group 1'), ('stakes', 4))
        self.assertIsNone(s7.grade('Maiden'))

    def test_pipeline_finds_planted_effect_and_links_meetings(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s7, 'REPS', 300):
            bf, st, led = build(root, boost=1.8)
            report = s7.run(bf, st, led)
            text = s7.render(report)
        self.assertGreater(report['crosswalk']['report_linked'], 150)
        s1 = report['arms']['S1']['gap7']
        self.assertGreater(s1['val']['ae'], 1.2)
        self.assertGreater(s1['val']['ae'], s1['val']['control_ae'])
        self.assertGreater(s1['m'], 1.0)
        self.assertIn('Study 7', text)
        self.assertEqual(report['arms']['S2']['gap7']['val'].get('bets', 0), 0)


if __name__ == '__main__':
    unittest.main()
