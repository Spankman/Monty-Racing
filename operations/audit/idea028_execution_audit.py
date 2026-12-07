"""IDEA-028 final-BSP retrospective commission and price sensitivity audit."""
import argparse
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd


def harville(p, k):
    """Rows are races of equal field size, k is number of paid places."""
    out = p.copy()
    for i in range(p.shape[1]):
        second = p[:, i, None] * p / (1 - p[:, i, None])
        second[:, i] = 0
        out += second
        if k == 3:
            for j in range(p.shape[1]):
                if j == i:
                    continue
                third = second[:, j, None] * p / (1 - p[:, i, None] - p[:, j, None])
                third[:, [i, j]] = 0
                out += third
    return out


def roi(rows, haircut, n_boot=2000):
    prices = np.maximum(1, rows.pbsp * (1 - haircut))
    gross = prices * rows.paid - 1
    x = rows.assign(gross=gross, n=1).groupby(['day','place_market'])[['gross','n']].sum()
    x['net'] = x.gross - .05 * x.gross.clip(lower=0)
    daily = x.groupby(level='day')[['net','n']].sum().to_numpy()
    rng = np.random.default_rng(28008)
    out = []
    for _ in range(n_boot // 100):
        resampled = daily[rng.integers(len(daily), size=(100,len(daily)))].sum(axis=1)
        out.extend(resampled[:,0]/resampled[:,1])
    return dict(stakes=len(rows),places=int(rows.paid.sum()),markets=len(x),days=len(daily),
                roi=float(x.net.sum()/len(rows)),ci=np.quantile(out,[.025,.975]).tolist(),
                roi_per_winner_commission=float((gross-.05*gross.clip(lower=0)).mean()))


def run(db):
    with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as conn:
        d = pd.read_sql_query("""SELECT date AS day, WIN_MARKET_ID market, PLACE_MARKET_ID place_market,
            RACE_TYPE AS kind, SELECTION_ID AS runner, WIN_BSP wbsp, PLACE_BSP pbsp,
            WIN_RESULT wr, PLACE_RESULT pr
            FROM exchange_runner WHERE country='AU' AND RACING_TYPE='Thoroughbred'
            AND date BETWEEN '2020-01-01' AND '2026-10-31'""",conn)
    d['won'] = d.wr.eq('WINNER')
    d['paid'] = d.pr.eq('WINNER')
    bad = (~d.wr.isin(['WINNER','LOSER']) | ~d.pr.isin(['WINNER','LOSER']) | ~np.isfinite(d.wbsp)
           | ~d.wbsp.gt(1) | ~np.isfinite(d.pbsp) | ~d.pbsp.between(1,1000,inclusive='neither')
           | d.place_market.isna() | d.runner.isna() | (d.won & ~d.paid)
           | d.duplicated(['market','runner'],keep=False)
           | d.kind.fillna('').str.strip().str.upper().isin({'HRD','HRDL','HDL','STPL','HURDLE','STEEPLECHASE'}))
    grouped = d.groupby('market')
    d['size'] = grouped.runner.transform('size')
    d['k'] = grouped.paid.transform('sum')
    ok = (~bad.groupby(d.market).transform('any') & d['size'].between(5,14) & d.k.isin([2,3])
          & grouped.won.transform('sum').eq(1) & grouped.place_market.transform('nunique').eq(1)
          & grouped.day.transform('nunique').eq(1) & grouped.kind.transform('nunique').le(1))
    d=d[ok].copy()
    # Place identity must belong to exactly one eligible win market.
    d=d[d.groupby('place_market').market.transform('nunique').eq(1)]
    for (size,k), g in d.groupby(['size','k']):
        g=g.sort_values(['market','runner'])
        p=(1/g.wbsp.to_numpy()).reshape(-1,int(size))
        p /= p.sum(axis=1)[:,None]
        pp=harville(p,int(k))
        assert np.allclose(pp.sum(axis=1),k) and np.all((pp>0)&(pp<1))
        d.loc[g.index,'ratio']=pp.ravel()*g.pbsp.to_numpy()
    result={}
    for name, mask in [('2020–23',d.day.lt('2024-01-01')),('2024–Oct 2026',d.day.ge('2024-01-01'))]:
        cohort=d[mask]
        overlay=cohort[cohort.ratio.gt(1.20)]
        strata={'all':overlay,'maiden':overlay[overlay.kind.str.upper().eq('MDN')],
                'handicap':overlay[overlay.kind.str.upper().isin(['HCAP','HCP'])],
                'class':overlay[overlay.kind.str.upper().str.fullmatch('CL[1-6]',na=False)],
                'listed':overlay[overlay.kind.str.upper().eq('LISTED')],
                'group':overlay[overlay.kind.str.upper().str.fullmatch('GRP[1-3]',na=False)]}
        result[name]=dict(eligible_markets=cohort.market.nunique(),eligible_runners=len(cohort),
            all_runner_baseline=roi(cohort,0),
            strata={k:{str(h):roi(v,h) for h in ([0,.05,.10] if k=='all' else [0])} for k,v in strata.items()})
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.database),indent=2,allow_nan=False))
