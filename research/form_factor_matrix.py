"""Owner 21 Dec: bounded DEVELOPMENT-only factor matrix, not independent confirmation.
Reuse exact previously inspected 2020-23 data and original transformations.
Seven independently fitted form-group residuals, each multiplier 0, .5, 1.
All 3**7 combinations; calibrated market = zero vector. No sealed rows.
"""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize
from research import form_blend_fit as f

GROUPS = {
    "horse_form_fitness": ["h_win","h_place","debut","first_up","second_up","third_up","log_days","l3_win","l3_place","l3_margin","margin_missing","horse_missing"],
    "distance": ["dist_win","dist_place"],
    "track": ["trk_win","trk_place"],
    "jockey": ["j_win","j15_win"],
    "trainer": ["t_win","t15_win"],
    "connection": ["jt_win"],
    "weight": ["weight_rel"],
}
LEVELS = (0., .5, 1.)
GRID = tuple(itertools.product(LEVELS, repeat=len(GROUPS)))
YEARS=(2020,2021,2022,2023)
FOLDS=((("2021",),"2022"),(("2021","2022"),"2023"))

def guard():
    assert sorted(x for v in GROUPS.values() for x in v)==sorted(f.FEATURES)
    assert len(GRID)==2187 and len(set(GRID))==len(GRID)

def fit(X, off, g, y, bounds=None):
    n=int(g[-1])+1
    def obj(b):
        eta=off+X@b
        p,lse=f.softmax(eta,g)
        return (float(lse.sum()-eta@y+b@b)/n, (X.T@(p-y)+2*b)/n)
    r=minimize(obj,np.zeros(X.shape[1]),jac=True,method="L-BFGS-B",bounds=bounds,options={"maxiter":120,"ftol":1e-10})
    if not r.success or not np.all(np.isfinite(r.x)):
        raise RuntimeError("FIT_NOT_CONVERGED")
    return r.x

def validate(d):
    assert len(d)>0 and d.date.str[:4].isin([str(x) for x in YEARS]).all()
    assert ((d.y==0)|(d.y==1)).all()
    assert d.groupby("market_id").y.sum().eq(1).all()
    assert d.groupby("market_id").date.nunique().eq(1).all()
    assert not d.duplicated(["market_id","tab"]).any()
    assert np.isfinite(d.market_prob).all() and (d.market_prob>0).all()
    assert np.isfinite(d.back).all() and (d.back>1).all()
    assert np.allclose(d.groupby("market_id").market_prob.sum(),1,rtol=1e-5,atol=1e-5)

def bands(score, starts, g, y, odds, eligible):
    vals=np.where(eligible,score,-np.inf)
    maxima=np.maximum.reduceat(vals,starts)
    ix=np.arange(len(score))
    first=np.minimum.reduceat(np.where(eligible&(vals==maxima[g]),ix,len(ix)),starts)
    first=first[first<len(ix)]
    if not len(first): return {"n":0,"wins":0,"net":0.0}
    return {"n":int(len(first)),"wins":int(y[first].sum()),"net":round(float(np.where(y[first]==1,(odds[first]-1)*.95,-1).sum()),6)}

def summarize(d, score, market, g, y):
    p,_=f.softmax(score,g)
    p=np.maximum(p,1e-300)
    starts=np.flatnonzero(np.r_[True,g[1:]!=g[:-1]])
    odds=d.back.to_numpy(float)
    win=y==1
    loss=-np.log(p[win])
    mloss=-np.log(market[win])
    tier=d.tier.to_numpy()[win]
    result={"races":int(win.sum()),"days":int(d.date.nunique()),"logloss":round(float(loss.mean()),8),
          "gain_vs_calibrated_market":round(float((mloss-loss).mean()),8),
          "brier":round(float(np.sum((p-y)**2)/win.sum()),8),
          "top":bands(score,starts,g,y,odds,np.ones(len(y),bool)),
          "sweet":bands(score,starts,g,y,odds,(odds>=4)&(odds<=10)),
          "roughie":bands(score,starts,g,y,odds,odds>10),
          "tiers":{t:{"n":int((tier==t).sum()),"gain":round(float((mloss-loss)[tier==t].mean()),8)}
                   for t in f.TIERS if (tier==t).any()}}
    return result

def load_rows(root):
    frozen=json.loads(Path("research/form_blend_frozen.json").read_text())
    paths=[str(Path(root)/f"rows-{y}.csv.gz.cms") for y in YEARS]
    assert set(frozen["data_sha256"])=={Path(p).name for p in paths}
    from operations.recovery_check import decryptor
    dec, clean=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    pending=iter(paths)
    def checked(b):
        path=next(pending)
        raw=dec(b)
        if hashlib.sha256(raw).hexdigest()!=frozen["data_sha256"][Path(path).name]:
            raise RuntimeError("DATA_HASH_MISMATCH")
        return raw
    try: d=f.read(paths,checked)
    finally: clean()
    validate(d)
    return d, frozen["priors"]

def main(argv=None):
    guard()
    ap=argparse.ArgumentParser()
    ap.add_argument("--rows",required=True)
    ap.add_argument("--out",required=True)
    a=ap.parse_args(argv)
    d,pri=load_rows(a.rows)
    dev=d[d.split=="development"].reset_index(drop=True)
    assert set(dev.date.str[:4])=={"2021","2022","2023"}
    results={}
    for train_years, val_year in FOLDS:
        tr=dev[dev.date.str[:4].isin(train_years)].reset_index(drop=True)
        va=dev[dev.date.str[:4]==val_year].reset_index(drop=True)
        X,sc=f.design(tr,pri)
        V,_=f.design(va,pri,sc)
        off,g,y=f.groups(tr)
        vo,vg,vy=f.groups(va)
        temp=fit(off[:,None],np.zeros_like(off),g,y,[(.1,3.)])[0]
        base=off*temp
        vb=vo*temp
        market,_=f.softmax(vb,vg)
        scores=[]
        for features in GROUPS.values():
            ids=[f.FEATURES.index(k) for k in features]
            b=fit(X[:,ids],base,g,y)
            scores.append(V[:,ids]@b)
        S=np.stack(scores,axis=1)
        blind=fit(X,np.zeros_like(off),g,y)
        records={"raw_market":summarize(va,vo,market,vg,vy),
                 "form_only":summarize(va,V@blind,market,vg,vy)}
        for i,w in enumerate(GRID):
            records["".join(str(int(v*2)) for v in w)]=summarize(va,vb+S@np.asarray(w),market,vg,vy)
        results[val_year]=records
        print("COMPLETED_DEV_FOLD",val_year,"CANDIDATES",len(records),flush=True)
    ids=["".join(str(int(v*2)) for v in w) for w in GRID]
    ordered=sorted(ids,key=lambda i:sum(results[y][i]["gain_vs_calibrated_market"]*results[y][i]["races"] for y in results),reverse=True)
    summary={"schema":"monty.factor_matrix.exploratory.v1","groups":GROUPS,"levels":LEVELS,
             "warning":"Previously exposed development only; selected winners are not confirmed edges; no holdout or production use.",
             "ranking":ordered,"results":results}
    Path(a.out).write_text(json.dumps(summary,sort_keys=True),encoding="utf-8")
    for k in ["0000000","raw_market","form_only"]+ordered[:10]:
        print(json.dumps({"candidate":k,"folds":{y:results[y][k] for y in results}},sort_keys=True))
    print("FACTOR_MATRIX_COMPLETE",len(ids))

def self_test():
    guard()
    score=np.array([0.,1.,2.,3.,4.])
    g=np.array([0,0,1,1,1]); starts=np.array([0,2]); y=np.array([0,1,0,0,1]); odds=np.array([5.,3.,7.,11.,2.])
    assert bands(score,starts,g,y,odds,np.ones(5,bool))=={"n":2,"wins":2,"net":2.85}
    assert bands(score,starts,g,y,odds,odds>=10)=={"n":1,"wins":0,"net":-1.0}
    b=fit(np.array([[0.],[1.],[0.],[1.],[2.]]),np.zeros(5),g,y)
    assert np.isfinite(b).all()
    print("FACTOR_MATRIX_SYNTHETIC_PASS")

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]: self_test()
    else: main()
