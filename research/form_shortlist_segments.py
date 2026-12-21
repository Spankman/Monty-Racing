"""Monty IDEA-006: fixed previously exposed development shortlist segment diagnostics.
No independent confirmation, new providers, sealed rows or live rule changes.
Same-race, same-band comparison with calibrated market. Day-clustered 95% intervals.
"""
import argparse, json
from pathlib import Path
import numpy as np
from research import form_factor_matrix as m
from research import form_blend_fit as f

BANDS = {'top': (1, float('inf')), 'sweet': (4,10), 'roughie': (10,float('inf'))}
def picks(score, g, odds, lo, hi):
    starts = np.flatnonzero(np.r_[True,g[1:] != g[:-1]])
    eligible = (odds >= lo) & (odds <= hi)
    maxima = np.maximum.reduceat(np.where(eligible,score,-np.inf),starts)
    ix = np.arange(len(score))
    return np.minimum.reduceat(np.where(eligible & (score == maxima[g]),ix,len(ix)),starts)

def report(ix, base, dates, y, odds, mask):
    ix,base,dates = ix[mask],base[mask],dates[mask]
    if not len(ix): return {'n':0,'days':0}
    r = np.where(y[ix]==1,(odds[ix]-1)*.95,-1.)
    b = np.where(y[base]==1,(odds[base]-1)*.95,-1.)
    days = len(set(dates))
    return dict(n=len(ix), days=days, wins=int(y[ix].sum()), market_wins=int(y[base].sum()),
                roi=float(r.mean()), market_roi=float(b.mean()), delta=float((r-b).mean()),
                delta_ci95=f.boot(dates,r-b,reps=1000), roi_ci95=f.boot(dates,r,reps=1000),
                coverage_gate=bool(len(ix)>=500 and days>=60))

def segments(d,starts,g):
    size = np.bincount(g)
    dist = d.distance.to_numpy(float)[starts]
    tier = d.tier.to_numpy()[starts]
    return {'all':np.ones(len(starts),bool),
            **{'tier:'+t:tier==t for t in f.TIERS},
            'field:2-8':size<=8,'field:9-12':(size>=9)&(size<=12),'field:13+':size>=13,
            'distance:<=1200':(dist>0)&(dist<=1200),
            'distance:1201-1600':(dist>1200)&(dist<=1600),
            'distance:1601-2000':(dist>1600)&(dist<=2000),
            'distance:>2000':dist>2000,'distance:unknown':~np.isfinite(dist)|(dist<=0)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--rows',required=True); ap.add_argument('--out',required=True)
    a=ap.parse_args()
    d,pri=m.load_rows(a.rows)
    dev=d[d.split=='development'].reset_index(drop=True)
    frozen=json.loads(Path('research/V7_FORM_MATRIX_FITTED_20261221.json').read_text())
    profiles=frozen['candidate_multipliers']
    assert len(profiles)==5 and all(set(p)==set(m.GROUPS) for p in profiles.values())
    results={}
    for train_years,year in m.FOLDS:
        tr=dev[dev.date.str[:4].isin(train_years)].reset_index(drop=True)
        va=dev[dev.date.str[:4]==year].reset_index(drop=True)
        X,sc=f.design(tr,pri); V,_=f.design(va,pri,sc)
        off,g,y=f.groups(tr); vo,vg,vy=f.groups(va)
        temp=m.fit(off[:,None],np.zeros_like(off),g,y,[(.1,3.)])[0]
        vb=vo*temp
        S=[]
        for features in m.GROUPS.values():
            ids=[f.FEATURES.index(k) for k in features]
            b=m.fit(X[:,ids],off*temp,g,y)
            S.append(V[:,ids]@b)
        S=np.stack(S,axis=1)
        starts=np.flatnonzero(np.r_[True,vg[1:]!=vg[:-1]])
        odds=va.back.to_numpy(float); dates=va.date.to_numpy()[starts]
        seg=segments(va,starts,vg)
        results[year]={}
        for name,weights in profiles.items():
            score=vb+S@np.asarray([weights[k] for k in m.GROUPS])
            rows={}
            for band,(lo,hi) in BANDS.items():
                ix=picks(score,vg,odds,lo,hi); base=picks(vb,vg,odds,lo,hi)
                assert np.array_equal(ix<len(odds),base<len(odds))
                for label,mask in seg.items():
                    rows[band+'/'+label]=report(ix,base,dates,vy,odds,mask&(ix<len(odds)))
            results[year][name]=rows
        print('SEGMENT_FOLD_COMPLETE',year,len(starts),flush=True)
    output=dict(schema='monty.development.segment_diagnostics.v1',warning='EXPLORATORY previously exposed development years, no independent confirmation; all cells reported; overlapping segments and multiple comparisons; intervals descriptive unadjusted',profiles=profiles,results=results)
    Path(a.out).write_text(json.dumps(output,sort_keys=True,allow_nan=False))
    print('SEGMENT_DIAGNOSTICS_COMPLETE',sum(len(rows) for fold in results.values() for rows in fold.values()))
if __name__=='__main__':
    main()
