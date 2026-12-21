"""Development-only portable recent-form candidate. Never opens sealed rows."""
import argparse,json
from pathlib import Path
import numpy as np
from research import form_factor_matrix as m
from research import form_blend_fit as f

def eligible(d):
    good=(d.l3_n==3)&d.l3_wins.between(0,3)&(d.l3_wins%1==0)&d.days_since.gt(0)&np.isfinite(d.days_since)
    return d[good.groupby(d.market_id).transform('all')].reset_index(drop=True)

def design(d):
    return np.column_stack([d.l3_wins.to_numpy(float)/3,np.log1p(np.minimum(d.days_since.to_numpy(float),730))])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--rows',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
    data,_=m.load_rows(a.rows)
    dev=eligible(data[data.split=='development'])
    profiles={'last3_wins':[0],'days_since':[1],'combined':[0,1]}
    report={}
    for train,year in m.FOLDS:
        tr=dev[dev.date.str[:4].isin(train)].reset_index(drop=True)
        va=dev[dev.date.str[:4]==year].reset_index(drop=True)
        X,V=design(tr),design(va)
        off,g,y=f.groups(tr); vo,vg,vy=f.groups(va)
        t=m.fit(off[:,None],np.zeros_like(off),g,y,[(.1,3.)])[0]
        vb=vo*t; market,_=f.softmax(vb,vg)
        baseline=m.summarize(va,vb,market,vg,vy)
        results={'market':baseline}
        for name,cols in profiles.items():
            beta=m.fit(X[:,cols],off*t,g,y)
            score=vb+V[:,cols]@beta
            p,_=f.softmax(score,vg)
            winners=vy==1
            gain=np.log(p[winners]/market[winners])
            out=m.summarize(va,score,market,vg,vy)
            out.update(coefficients=beta.tolist(),gain_ci95=f.boot(va.date.to_numpy()[winners],gain,reps=2000))
            results[name]=out
        report[year]=results
        print('PORTABLE_FOLD',year,'races',baseline['races'],'days',baseline['days'],flush=True)
    X=design(dev); off,g,y=f.groups(dev)
    t=m.fit(off[:,None],np.zeros_like(off),g,y,[(.1,3.)])[0]
    fitted={name:dict(columns=cols,coefficients=m.fit(X[:,cols],off*t,g,y).tolist()) for name,cols in profiles.items()}
    result=dict(schema='monty.portable_recent_form.exploratory.v1',warning='Previously exposed folds; exchange-price trained, bookmaker transfer unverified; no production deployment. Eligible complete-field only; source history match requires verification.',features=['last3_win_fraction','log_days_since_capped_730'],folds=report,market_temperature=float(t),final_fits=fitted,development_races=int(y.sum()),development_days=int(dev.date.nunique()))
    Path(a.out).write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print('PORTABLE_RECENT_FORM_COMPLETE')
if __name__=='__main__': main()
