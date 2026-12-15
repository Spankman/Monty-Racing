"""Synthetic check: the development fit runs end to end, reads no holdout year, and finds a planted signal."""
import gzip
import json

import numpy as np
import pandas as pd

from research import form_blend_dataset as ds
from research import form_blend_fit as ff


def fake(year, races, rng):
    rows = []
    for r in range(races):
        day = f'{year}-{1 + r % 12:02d}-{1 + r % 28:02d}'
        n = 8
        skill = rng.normal(size=n)
        mk = np.exp(rng.normal(size=n)); mk /= mk.sum()
        true = mk * np.exp(0.8 * skill); true /= true.sum()
        win = rng.choice(n, p=true)
        for i in range(n):
            starts = int(rng.integers(0, 12))
            rows.append(dict(split='burnin' if year == 2020 else 'development', date=day, market_id=f'{year}-{r}',
                             track=['Randwick', 'Newcastle', 'Dubbo', 'Darwin'][r % 4],
                             state=['NSW', 'NSW', 'NSW', 'NT'][r % 4], country='AU', race_no=1, distance=1200,
                             field_size=n, market_pct=110, tab=str(i + 1), back=round(1.1 / mk[i], 2),
                             market_prob=mk[i], y=int(i == win), placed=0, h_starts=starts,
                             h_wins=int(min(starts, max(0, round(starts * 0.1 * np.exp(skill[i]))))),
                             h_places=0, dist_starts=0, dist_wins=0, dist_places=0, trk_starts=0, trk_wins=0,
                             trk_places=0, days_since=21, prep_run=2, l3_n=3, l3_wins=0, l3_places=1, l3_unplaced=2,
                             l3_margin_n=0, l3_margin_mean=None, weight=57, weight_rel=0, j_rides=10, j_wins=1,
                             t_runs=10, t_wins=1, jt_runs=2, jt_wins=0, j15_rides=0, j15_wins=0, t15_runs=0,
                             t15_wins=0, going=None, barrier=None, horse_missing=0))
    return rows


def test_fit_end_to_end(tmp_path, monkeypatch):
    rng = np.random.default_rng(1)
    for y in (2020, 2021, 2022, 2023):
        (tmp_path / f'rows-{y}.csv.gz.cms').write_bytes(gzip.compress(ds.to_csv(fake(y, 400, rng))))
    monkeypatch.setattr(ff, 'TIER_GRID', [100.0]); monkeypatch.setattr(ff, 'TRACK_GRID', [1000.0])
    monkeypatch.setattr(ff, 'REPS', 200)
    out = tmp_path / 'frozen.json'
    ff.main(['--rows', str(tmp_path), '--out', str(out)])
    frozen = json.loads(out.read_text())
    assert frozen['coef']['global']['h_win'] > 0
    assert frozen['tracks'] == []          # no track has 1,000 development races here
    assert set(frozen['data_sha256']) == {f'rows-{y}.csv.gz.cms' for y in (2020, 2021, 2022, 2023)}
