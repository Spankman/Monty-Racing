"""Betfair Kash audit. Only aggregate output. Requires pinned FORM-01 field helper."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp

from betfair_form01 import field


def archive_ids(values):
    return values.astype('string').str.strip().str.replace(r'^1\.(?=\d+$)', '', regex=True).str.replace(r'\.0$', '', regex=True)


def ratings(directory):
    csvs = []
    for path in sorted(directory.glob('*.csv')):
        z = pd.read_csv(path, usecols=['Date', 'Market', 'Selection', 'RP'], dtype='string')
        z.columns = ['date', 'race', 'horse', 'rated']
        z.date = z.date.str.strip()
        iso = z.date.str.fullmatch(r'\d{4}-\d{2}-\d{2}').fillna(False)
        z.loc[iso, 'date'] = pd.to_datetime(z.loc[iso, 'date'], format='%Y-%m-%d', errors='coerce').dt.strftime('%Y-%m-%d')
        z.loc[~iso, 'date'] = pd.to_datetime(z.loc[~iso, 'date'], format='%d/%m/%Y', errors='coerce').dt.strftime('%Y-%m-%d')
        csvs.append(z.assign(source='annual_monthly'))
    old = []
    for path in sorted(directory.glob('old_*.json')):
        stem = re.search(r'(\d{8})$', path.stem).group(1)
        day = f'{stem[:4]}-{stem[4:6]}-{stem[6:]}'
        for meeting in json.loads(path.read_text(encoding='utf-8-sig')).get('meetings', []):
            for race in meeting.get('races', []):
                for runner in race.get('runners', []):
                    old.append((day, race.get('bfExchangeMarketId'), runner.get('bfExchangeSelectionId'),
                                runner.get('ratedPrice'), 'older_dump'))
    csvs.append(pd.DataFrame(old, columns=['date', 'race', 'horse', 'rated', 'source']))
    z = pd.concat(csvs, ignore_index=True)
    z.race = archive_ids(z.race)
    z.horse = archive_ids(z.horse)
    z.rated = pd.to_numeric(z.rated, errors='coerce')
    invalid = z.date.isna() | ~z.race.str.fullmatch(r'\d+', na=False) | ~z.horse.str.fullmatch(r'\d+', na=False) | ~z.rated.gt(1) | ~np.isfinite(z.rated)
    counts = {str(k):int(v) for k,v in z.groupby('source').size().items()}
    z = z.loc[~invalid & z.date.between('2020-01-01', '2026-10-31')].drop_duplicates()
    conflict = z.duplicated(['race', 'horse'], keep=False)
    return z.loc[~conflict], dict(raw_rows=counts, invalid_rows=int(invalid.sum()), conflicting_rows=int(conflict.sum()))


def ci(data, days, denom=None):
    denom = np.ones(len(data)) if denom is None else denom
    by = pd.DataFrame(dict(day=np.asarray(days), num=np.asarray(data), den=np.asarray(denom)))
    by = by.groupby('day')[['num','den']].sum().to_numpy()
    if len(by) < 2:
        return None
    rng = np.random.default_rng(23007)
    out = []
    for _ in range(20):
        draws = by[rng.integers(0,len(by),size=(500,len(by)))].sum(axis=1)
        out.extend(draws[:,0]/draws[:,1])
    return np.quantile(out,[.025,.975]).tolist()


def run(db,directory):
    z, audit = ratings(directory)
    d, raw = field(db,end_date='2026-11-01')
    d=d[~d.kind.fillna('').str.upper().isin(['HRDL','HDL'])].copy()
    d.race=archive_ids(d.race)
    d.horse=archive_ids(d.horse)
    out=d.merge(z,on=['race','horse','date'],how='left',validate='one_to_one')
    coverage={}
    for year, sub in out.groupby(out.date.str[:4]):
        for era, rated in z.loc[z.date.str.startswith(year)].groupby('source'):
            matches = sub.source.eq(era)
            coverage[f'{year}/{era}']=dict(publisher_valid_rows_all_countries=len(rated),publisher_markets_all_countries=rated.race.nunique(),
                eligible_au_archive_runners=len(sub),eligible_au_archive_races=sub.race.nunique(),matching_au_runners=int(matches.sum()),
                matching_au_races=sub.loc[matches,'race'].nunique())
    ok=out.rated.notna().groupby(out.race).transform('all') & out.groupby('race').source.transform('nunique').eq(1)
    d=out.loc[ok].copy()
    for (year,era), g in d.groupby([d.date.str[:4],'source']):
        coverage[f'{year}/{era}'].update(complete_races=g.race.nunique(),complete_runners=len(g))
    d['slot']=d.groupby('race').cumcount()
    idx=d.set_index(['race','slot'])
    rating=idx.rated.unstack()
    bsp=idx.bsp.unstack().reindex(rating.index)
    win=idx.win.unstack().reindex(rating.index).fillna(0).to_numpy()
    meta=d.drop_duplicates('race').set_index('race').reindex(rating.index)
    rlog=np.where(rating.notna(),-np.log(rating),0.)
    mlog=np.where(bsp.notna(),-np.log(bsp),0.)
    valid=bsp.notna().to_numpy()
    winner=win.argmax(axis=1)
    rr=np.arange(len(rating))
    def logits(a,b):
        return np.where(valid, a*mlog+b*rlog, -np.inf)
    def compare(a,b):
        logit=logits(a,b)
        p= np.exp(logit-logsumexp(logit,axis=1)[:,None])
        return -np.log(p[rr,winner]), (p*p).sum(axis=1)+1-2*p[rr,winner]
    dev=meta.source.eq('annual_monthly') & meta.date.lt('2024-01-01')
    if dev.sum()<100:raise ValueError('insufficient development races')
    a=minimize_scalar(lambda x:compare(x,0)[0][dev].mean(),bounds=(.25,4),method='bounded').x
    b=minimize_scalar(lambda x:compare(a,x)[0][dev].mean(),bounds=(0,4),method='bounded').x
    base,base_b=compare(a,0)
    metrics={}
    roi={}
    labels={'development_2021_23':dev,'older_dump':meta.source.eq('older_dump'),
            'retrospective_2024_plus':meta.date.ge('2024-01-01')}
    labels.update({y:meta.date.str.startswith(y) for y in ['2024','2025','2026']})
    for label,mask in labels.items():
        if not mask.any():continue
        days=meta.date[mask]
        metrics[label]={'races':int(mask.sum()),'runners':int(valid[mask].sum()),'market_log_loss':float(base[mask].mean()),'market_brier':float(base_b[mask].mean())}
        for name,x,y in [('ratings',0,1),('blend',a,b)]:
            ll,bs=compare(x,y)
            dl,db=(ll-base)[mask],(bs-base_b)[mask]
            metrics[label][name]=dict(log_loss=float(ll[mask].mean()),brier=float(bs[mask].mean()),
                delta_log_loss=float(dl.mean()),delta_log_loss_ci=ci(dl,days),delta_brier=float(db.mean()),delta_brier_ci=ci(db,days))
        subset=d[d.race.isin(meta.index[mask])]
        roi[label]={}
        overlay=subset.bsp/subset.rated
        for cut in [0,.05,.1,.2]:
            for band in ['all','10+']:
                accepted=(overlay.gt(1) if cut==0 else overlay.ge(1+cut-1e-12)) & (subset.bsp.ge(10) if band=='10+' else True)
                bet=subset[accepted]
                if bet.empty:continue
                race=bet.assign(net=bet.bsp*bet.win-1,n=1).groupby(['date','race'])[['net','n']].sum()
                race.net-=.05*race.net.clip(lower=0)
                roi[label][f'{cut:.0%}/{band}']=dict(stakes=len(bet),wins=int(bet.win.sum()),net_roi=float(race.net.sum()/len(bet)),
                    ci=ci(race.net,race.index.get_level_values('date'),race.n))
    april=int(out.date.str.startswith('2025-04').sum())
    return dict(ingest=audit,au_archive_raw_races=raw,april_2025_eligible_archive_runners=april,
        alpha=float(a),rating_exponent=float(b),coverage=coverage,metrics=metrics,roi=roi)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('db',type=Path);p.add_argument('directory',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.db,a.directory),indent=2,allow_nan=False))
