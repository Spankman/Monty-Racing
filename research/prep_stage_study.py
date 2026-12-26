"""Owner-private prep-stage proxy study, prereg 27 Dec. No provider I/O."""
import argparse
from collections import Counter, defaultdict
import datetime as dt
import glob
import json
import math
import os
import re
import numpy as np
from scipy.optimize import minimize
from research import form_blend_dataset as src
from operations.meeting_names import normal

GAPS = (60, 90)
SEED = 20261227
MIN_RACES, MIN_DAYS = 500, 60

def stage(history, day, gap):
    if not history:
        return 0, 0
    days = day - history[-1][0]
    if days >= gap:
        return 1, days
    prev = history[-1][3]
    return (min(prev + 1, 4) if prev else 0), days

def feature(history, day, gap, trainer, legacy):
    st, days = stage(history, day, gap)
    n = len(history)
    ow = (sum(h[1] for h in history) + 2) / (n + 20)
    known_places = [h[2] for h in history if h[2] is not None]
    op = (sum(known_places) + 6) / (len(known_places) + 20)
    same = [h for h in history if st and h[3] == st]
    sn = len(same)
    sw = (sum(h[1] for h in same) + 30 * ow) / (sn + 30)
    same_places = [h[2] for h in same if h[2] is not None]
    sp = (sum(same_places) + 30 * op) / (len(same_places) + 30)
    tn, tw = trainer
    ln, lw = legacy
    prior = (lw + 5) / (ln + 50)
    tr = (tw + 50 * prior) / (tn + 50)
    # Fixed bounded feature scales, no validation-derived standardization.
    return [float(st == s) for s in (1,2,3,4)] + [
        min(days, 365)/365, ow, op, tr, math.log1p(n)/5,
        math.log1p(sn)/5 if st in (1,2,3) else 0,
        sw-ow if st in (1,2,3) else 0, sp-op if st in (1,2,3) else 0], st

def keep(history, st, third=False, conservative=False):
    if st in (1,2) or (third and st == 3) or len(history) <= 1:
        return True
    last = history[-5:]
    if conservative and any(h[4] is None for h in last):
        return True
    return any(h[4] is not None and 1 <= h[4] <= 4 for h in last)

def position(k, r):
    v = k.get("finish_position") if k else None
    if isinstance(v, bool) or not isinstance(v, (int,float)) or int(v) != v or v < 1:
        return None
    if (v == 1) != (r["result"] == "WINNER"):
        return None
    return int(v)

def build(bf, krok, legacy, gap, end="2023-12-31"):
    histories = defaultdict(list)
    trainers = defaultdict(lambda: [0,0])
    rows, report = [], Counter()
    files = sorted(glob.glob(os.path.join(bf, "ANZ_Thoroughbreds_*.csv.gz")))
    expected = {f"{y}-{m:02}" for y in range(2020,2024) for m in range(1,13)}
    indexed = {}
    for f in files:
        match = re.search(r"(202[0-3])[-_]?(0[1-9]|1[0-2])",os.path.basename(f))
        if not match:
            raise ValueError("unadmitted monthly filename")
        key = "-".join(match.groups())
        if key in indexed:
            raise ValueError("duplicate month")
        indexed[key] = f
    if set(indexed) != expected:
        raise ValueError("missing months")
    seen_days = set()
    for month, path in sorted(indexed.items()):
        dd = src.betfair_month(path)
        for day in sorted(dd):
            if not day.startswith(month) or day in seen_days or not "2020-01-01" <= day <= end:
                raise ValueError("date out of partition")
            seen_days.add(day)
            today = src.ordinal(day)
            index = krok.day(day)
            races = [r for r in dd[day].values() if r["state"] in src.AU]
            counts = Counter(r["name"] for race in races for r in race["runners"] if r["result"]!="REMOVED")
            updates = []
            for race in races:
                kr = src.krok_race(index,race["track"],race["race_no"])
                live, _, bytab = src.admit(race,kr,report)
                known = [r for r in race["runners"] if r["result"] in ("WINNER","LOSER")]
                exact = bool(live) and len(bytab)==len(live) and len({r["tab"] for r in live})==len(live) and all(
                    r["name"] and counts[r["name"]]==1 and src.horse_name(bytab.get(r["tab"],{}).get("name"))==r["name"] for r in live)
                if live and not exact: report["rejected_exact_roster"] += 1
                data = []
                for r in known:
                    name = r["name"]
                    if not name or counts[name] != 1:
                        report["ambiguous_runner"] += 1
                        continue
                    k = bytab.get(r["tab"],{})
                    k = k if src.horse_name(k.get("name")) == name else {}
                    tr = normal(k.get("trainer"))
                    h = histories[name]
                    f, st = feature(h,today,gap,trainers[tr] if tr else (0,0),
                                    (legacy[0].get(tr,0),legacy[1].get(tr,0)) if tr else (0,0))
                    y = int(r["result"]=="WINNER")
                    pl = int(r["place"]=="WINNER") if r["place"] in ("WINNER","LOSER") else None
                    # A known completed start remains a start even with an unknown place label.
                    if pl is None:
                        report["missing_place_label"] += 1
                    updates.append((name,(today,y,pl,st,position(k,r)),tr))
                    if exact:
                        data.append((f,st,r["back"],y,keep(h,st),keep(h,st,True),keep(h,st,False,True),keep(h,st,True,True)))
                if exact and len(data)==len(live) and day[:4]!="2020":
                    rows.append((day,data))
                    report["races_"+day[:4]] += 1
                    for d in data: report["stage_"+str(d[1])+"_"+day[:4]] += 1
            for name, rec, tr in updates:
                histories[name].append(rec)
                if tr and rec[3]==1:
                    trainers[tr][0]+=1
                    trainers[tr][1]+=rec[1]
    return rows,dict(report)

def arrays(rows):
    lengths=np.array([len(r[1]) for r in rows])
    starts=np.r_[0,np.cumsum(lengths)[:-1]]
    rid=np.repeat(np.arange(len(rows)),lengths)
    data=[d for _,rr in rows for d in rr]
    x=np.array([d[0] for d in data]); odds=np.array([d[2] for d in data]); y=np.array([d[3] for d in data])
    market=(1/odds)/np.add.reduceat(1/odds,starts)[rid]
    return x,odds,y,market,rid,starts,lengths,np.array([d[4:] for d in data]),np.array([r[0] for r in rows])

def predict(x,m,rid,starts,b):
    z=np.log(m)+np.clip(x@b,-.2,.2)
    z-=np.maximum.reduceat(z,starts)[rid]
    p=np.exp(z);return p/np.add.reduceat(p,starts)[rid]

def fit(a,k):
    x,_,y,m,rid,starts,*_=a
    x=x[:,:k]; n=len(starts)
    def fn(b):
        raw=x@b
        p=predict(x,m,rid,starts,b)
        return -np.dot(y,np.log(p))/n+.001*np.dot(b,b), x.T@((p-y)*(np.abs(raw)<.2))/n+.002*b
    res=minimize(fn,np.zeros(k),jac=True,bounds=[(-.5,.5)]*k,method="L-BFGS-B",options={"maxiter":100})
    if not res.success: raise RuntimeError("fit did not converge")
    return res.x

def aggregate_days(values, days):
    unique, idx=np.unique(days,return_inverse=True)
    out=np.zeros((len(unique),values.shape[1]))
    np.add.at(out,idx,values)
    return out

def ci(values,days,numerator,denominator):
    a=aggregate_days(values,days)
    rng=np.random.default_rng(SEED)
    totals=a.sum(0); den=totals[denominator]
    if den==0:return None
    vals=[]
    for _ in range(2000):
        t=a[rng.integers(0,len(a),len(a))].sum(0)
        if t[denominator]>0: vals.append(t[numerator]/t[denominator])
    return [round(float(totals[numerator]/den),7),*[round(float(v),7) for v in np.quantile(vals,[.025,.975])]]

def evaluate(a, probs):
    x,odds,y,m,rid,starts,lengths,filters,days=a
    out={}
    for name,p in probs.items():
        ll=np.add.reduceat(-y*np.log(p),starts)
        br=np.add.reduceat((p-y)**2,starts)
        ml=np.add.reduceat(-y*np.log(m),starts)
        mb=np.add.reduceat((m-y)**2,starts)
        cp=probs["control"]
        cl=np.add.reduceat(-y*np.log(cp),starts);cb=np.add.reduceat((cp-y)**2,starts)
        vals=np.column_stack([ll,br,ml-ll,mb-br,cl-ll,cb-br,np.ones(len(days))])
        mont={"full":{k:ci(vals,days,i,6) for i,k in enumerate(("logloss","brier","gain_ll_vs_market","gain_brier_vs_market","gain_ll_vs_control","gain_brier_vs_control"))},"selections":{}}
        for band,eligible in (("all",np.ones(len(y),bool)),("4_to_10",(odds>=4)&(odds<10)),("10_plus",odds>=10)):
            if band=="10_plus":
                q=np.clip(p,1e-12,1-1e-12)
                q0=np.clip(m,1e-12,1-1e-12)
                v=np.column_stack([(-y*np.log(q)-(1-y)*np.log1p(-q))*eligible,(p-y)**2*eligible,
                    (y*np.log(q/q0)+(1-y)*np.log((1-q)/(1-q0)))*eligible,((m-y)**2-(p-y)**2)*eligible,eligible])
                v=np.add.reduceat(v,starts,axis=0)
                mont["10_plus_runner"]={k:ci(v,days,i,4) for i,k in enumerate(("logloss","brier","gain_ll","gain_brier"))}
            for policy,f in [("no_filter",np.ones(len(y),bool)),("live",filters[:,0]),("third",filters[:,1]),("unknown_pass",filters[:,2]),("third_unknown_pass",filters[:,3])]:
                v=np.zeros((len(days),4))
                for j,(s,n) in enumerate(zip(starts,lengths)):
                    choices=np.flatnonzero(eligible[s:s+n]&f[s:s+n])+s
                    if len(choices):
                        k=choices[np.argmax(p[choices])]
                        v[j]=[y[k],m[k],.95*(odds[k]-1) if y[k] else -1,1]
                mont["selections"][band+"_"+policy]={"bets":int(v[:,3].sum()),"wins":int(v[:,0].sum()),"ae":ci(v,days,0,1),"roi":ci(v,days,2,3)}
        out[name]=mont
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--krok",required=True);ap.add_argument("--betfair",required=True)
    a=ap.parse_args()
    from operations.recovery_check import decryptor
    decrypt,cleanup=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        _, legacy=src.priors_2015(a.krok,decrypt)
        for gap in GAPS:
            krok=src.Krok(a.krok,decrypt)
            rows,counts=build(a.betfair,krok,legacy,gap)
            train=[r for r in rows if r[0][:4] in ("2021","2022")]; val=[r for r in rows if r[0][:4]=="2023"]
            summary={"gap":gap,"coverage":counts,"krok":dict(krok.stats),"train_races":len(train),"validation_races":len(val),"validation_days":len({r[0] for r in val}),"v6":"BLOCKED_NO_EXACT_INPUTS","horizon":"scheduled_off_proxy","attribution":"Data provided by Krok Odds"}
            if len(val)>=MIN_RACES and summary["validation_days"]>=MIN_DAYS and train:
                a0=arrays(train);a1=arrays(val)
                coef={name:fit(a0,k) for name,k in (("control",9),("own_stage",12))}
                x,_,_,m,rid,starts,*_=a1
                probs={"market":m,**{name:predict(x[:,:len(b)],m,rid,starts,b) for name,b in coef.items()}}
                summary.update(coefficients={k:v.tolist() for k,v in coef.items()},metrics=evaluate(a1,probs))
            print(json.dumps(summary,sort_keys=True),flush=True)
    finally:cleanup()
if __name__=="__main__":main()
