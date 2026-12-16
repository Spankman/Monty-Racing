"""Study 1 revision. Aggregates only. Execute from repository root."""
import csv, gzip, json, math, re, os
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from research.form_blend_dataset import AU, Krok, iso, horse_name, krok_race, normal
from operations.recovery_check import decryptor

LOCK = "76606f169eefa0360383b6194cb262b7b651609e"
ARMS = ("H2R","H3","short150","small_margin","same_trip_grade","volume2000","control")


def num(x):
    try:
        v = float(str(x).strip().replace(",", ""))
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def get(r,*keys):
    for key in keys:
        if r.get(key) not in (None,""):
            return num(r[key])


def grade(s):
    s = normal(s)
    for family, pattern in (("BM",r"(?:bm|bench\s*mark)\s*(\d{2,3})"),
                            ("CL",r"(?:cl|class)\s*([1-6])"),("G",r"(?:g|group)\s*([123])")):
        m = re.fullmatch(pattern+r"(?:\s+(?:hcp|handicap|stakes))?",s)
        if m:
            n=int(m[1])
            return family, 4-n if family=="G" else n
    if s in ("listed","listed stakes","lr"):
        return "G",0


def going(s):
    return next((k for k in ("good","soft","heavy","synthetic","firm") if normal(s).startswith(k)), "unknown").replace("firm","good")


def flags(p,g,d):
    if not p:
        return set()
    out=set()
    prev=p.get("grade")
    near=0 < (p.get("margin") or 0) <= 2
    if prev and g and prev[0]==g[0] and p.get("poor") and near:
        if prev[1]-g[1] >= (5 if g[0]=="BM" else 1):
            out.add("H2R")
    v,m,b=(p.get(k) or 0 for k in ("vol","min","bsp"))
    if p.get("lost") and v>=500 and 1.01<=m<=1000 and 1.01<=b<=1000:
        if m<=2 or m<=b*.25:
            out.add("H3")
            if m<=1.5: out.add("short150")
            if near: out.add("small_margin")
            if g and prev==g and d and d==p.get("distance"): out.add("same_trip_grade")
            if v>=2000: out.add("volume2000")
        else:
            out.add("control")
    return out


def fair(prices,k=1):
    q=1/np.array(prices,float)
    free=np.ones(len(q),bool)
    while free.any():
        q[free] *= (k-(~free).sum())/q[free].sum()
        if q.max()<=1: break
        free &= q<1
        q[~free]=1
    return q


def settle(prices,labels,mask,k):
    if not 0<k<len(mask) or any(not x or not 1.01<=x<=1000 for x in prices):
        return None
    q=fair(prices,k)
    gross=sum(x*y-1 for x,y,z in zip(prices,labels,mask) if z)
    return [sum(y for y,z in zip(labels,mask) if z),float(q[mask].sum()),gross-.07*max(0,gross)]


def record(rows,day,field,g,cond,signals,audit):
    n=len(field)
    win=[r["WIN_RESULT"] for r in field]
    if n<2 or win.count("WINNER")!=1 or set(win)-{"WINNER","LOSER"}:
        audit["invalid_result"]+=1
        return
    b=[get(r,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE") for r in field]
    if any(not x or not 1.01<=x<=1000 for x in b):
        audit["invalid_win_bsp"]+=1
        return
    audit["scored_markets"]+=1
    y=[int(x=="WINNER") for x in win]
    pl=[r.get("PLACE_RESULT") for r in field]
    place=[int(x=="WINNER") for x in pl]
    pp=[get(r,"PLACE_BSP","PLACE_BETFAIR_STARTING_PRICE") for r in field]
    k=get(field[0],"NUMBER_OF_PLACES","PLACE_NUMBER_OF_WINNERS","PLACES_PAID")
    if k is None:
        k=sum(place)
        audit["proxy_place_slots"]+=1
    ok=set(pl)<= {"WINNER","LOSER"} and k==sum(place)
    loss=-math.log(fair(b)[y.index(1)])
    for arm in set().union(*signals):
        mask=np.array([arm in s for s in signals])
        w=settle(b,y,mask,1)
        p=settle(pp,place,mask,k) if ok else None
        rows[arm].append((day,g[0] if g else "other","small" if n<=9 else "medium" if n<=13 else "large",cond,
                          [int(mask.sum()),*w,loss,*([int(mask.sum()),*p] if p else [0]*4)]))


def month(path,audit):
    days=defaultdict(lambda:defaultdict(list))
    with gzip.open(path,"rt",encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            day=iso(r.get("LOCAL_MEETING_DATE"))
            if not day or not day.startswith(path.name[-14:-7].replace("_","-")):
                audit["off_month"]+=1
                continue
            if r.get("STATE_CODE","").upper() not in AU or r.get("RACING_TYPE") not in (None,"","Thoroughbred"):
                continue
            if r["WIN_RESULT"]!="REMOVED":
                days[day][(r.get("SCHEDULED_RACE_TIME",""),r["WIN_MARKET_ID"])].append(r)
    return days


class LimitedKrok(Krok):
    ceiling=2022

    def folder(self,day):
        if not 2020<=int(day[:4])<=self.ceiling:
            return []
        return super().folder(day)

    def day(self,day):
        groups=super().day(day)
        for key,races in groups.items():
            groups[key]=list({r["id"]:r for r in races}.values())
        return groups


def replay(year,krok,hist):
    if not 2020<=year<=krok.ceiling<=2023:
        raise ValueError("blocked period")
    rows=defaultdict(list)
    audit=Counter()
    for m in range(1,13):
        path=Path(f"bf/betfair/ANZ_Thoroughbreds_{year}_{m:02}.csv.gz")
        if not path.exists():
            hist.clear()
            audit["missing_months"]+=1
            continue
        days=month(path,audit)
        dt=date(year,m,1)
        while dt.month==m:
            day=dt.isoformat()
            dt+=timedelta(days=1)
            index=krok.day(day)
            markets=days.get(day,{})
            if not index or not markets or not list(Path("kr/krok",day).glob("results*")):
                hist.clear()
                audit["gap_days"]+=1
                continue
            updates={}
            seen=Counter()
            known=Counter()
            kruns={}
            for races in index.values():
                for race in races:
                    rr=[r for r in race.get("runners",[]) if not r.get("is_scratched")]
                    for r in rr:
                        name=horse_name(r.get("name"))
                        known[name]+=1
                        pos=num(r.get("finish_position"))
                        margin=num(re.sub(r"\s*(?:l|len|lengths?)$","",str(r.get("margin")),flags=re.I))
                        poor=bool(pos and len(rr)>=8 and 6<=pos<=len(rr) and pos>len(rr)/2)
                        audit["krok_starters"]+=1
                        audit["missing_raw_margin"]+=int(r.get("margin") in (None,""))
                        audit["position_missing"]+=int(not pos or pos<1)
                        audit["margin_missing"]+=int(margin is None or margin<0 or (margin==0 and (pos or 0)>1))
                        audit["poor"]+=int(poor)
                        audit["poor_margin_missing"]+=int(poor and (margin is None or margin<=0))
                        kruns[name]=dict(grade=grade(race.get("race_class")),poor=poor,margin=margin,
                                         identity=r.get("horse_id"))
            for field in markets.values():
                seen.update(horse_name(r.get("SELECTION_NAME")) for r in field)
            for name in known:
                updates[name]=None  # unmapped start breaks continuity
            for key,field in sorted(markets.items()):
                r=field[0]
                race=krok_race(index,r["TRACK"],r["RACE_NO"].split(".")[0]) or {}
                g=grade(race.get("race_class"))
                audit["comparable_grade"]+=int(g is not None)
                d=num(r.get("DISTANCE"))
                cond=going(race.get("going"))
                links=Counter((str(k.get("tab_number")),horse_name(k.get("name"))) for k in race.get("runners",[]) if not k.get("is_scratched"))
                signals=[]
                for runner in field:
                    name=horse_name(runner.get("SELECTION_NAME"))
                    linked=known[name]==1 and links[(runner.get("TAB_NUMBER","").split(".")[0],name)]==1
                    audit["bf_starters"]+=1
                    audit["unlinked"]+=int(not linked)
                    if not name or seen[name]!=1 or known[name]>1 or (known[name] and not linked):
                        signals.append(set())
                        updates[name]=None
                        audit["ambiguous"]+=1
                        continue
                    cur=kruns[name].copy() if linked else {}
                    prev=hist.get(name)
                    if prev and prev.get("identity") and cur.get("identity") and prev["identity"]!=cur["identity"]:
                        prev=None
                        audit["id_conflict"]+=1
                    signals.append(flags(prev,g if linked else None,d))
                    cur.update(distance=d,lost=runner["WIN_RESULT"]=="LOSER",
                               vol=get(runner,"WIN_INPLAY_VOLUME"),min=get(runner,"WIN_INPLAY_MIN_PRICE_TAKEN"),
                               bsp=get(runner,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE"))
                    audit["has_min_volume"]+=int(cur["vol"] is not None and cur["min"] is not None)
                    updates[name]=cur
                record(rows,day,field,g,cond,signals,audit)
            hist.update(updates)
    for k,den in [("margin_missing","krok_starters"),("poor_margin_missing","poor")]:
        audit[k+"_fraction"]=audit[k]/audit[den] if audit[den] else None
    return rows,dict(audit)

def gain(x,m):
    return x[:,1]*np.log(m)-np.log1p((m-1)*x[:,2])


def fit(rows):
    if not rows: return 1.
    x=np.array([r[-1] for r in rows])
    return max((i/100 for i in range(80,131)),key=lambda m:(gain(x,m).sum(),-abs(m-1)))


def metrics(x):
    def div(a,b):
        return np.divide(a,b,out=np.full_like(a,np.nan),where=b>0)
    n,w,q,profit,loss,pn,pw,pq,pp,g,races=x.sum(axis=1).T
    out=dict(market_loss=loss/races, adjusted_loss=(loss-g)/races, gain=g/races)
    for tag,bets,wins,expected,pl,i in (("win",n,w,q,profit,3),("place",pn,pw,pq,pp,8)):
        totals=np.cumsum(x[:,:,i],axis=1)
        dd=(np.maximum.accumulate(np.maximum(totals,0),axis=1)-totals).max(axis=1)
        out.update({tag+"_ae":div(wins,expected),tag+"_strike":div(wins,bets),
                    tag+"_roi":div(pl,bets),tag+"_drawdown":np.where(bets,dd,np.nan)})
    return out


def summary(rows,m):
    if not rows: return {"races":0,"days":0,"win_n":0,"place_n":0}
    x=np.array([r[-1] for r in rows],float)
    x=np.column_stack((x,gain(x,m),np.ones(len(x))))
    days=np.array([r[0] for r in rows])
    blocks=np.split(np.arange(len(x)),np.where(days[1:]!=days[:-1])[0]+1)
    stats=dict(races=len(x),days=len(blocks),win_n=int(x[:,0].sum()),place_n=int(x[:,5].sum()),
               place_days=len(set(days[x[:,5]>0])))
    rng=np.random.default_rng(20261216)
    draws=defaultdict(list)
    # Preserve each market's order within each resampled day, including drawdowns.
    for _ in range(50):
        sampled=rng.integers(0,len(blocks),(100,len(blocks)))
        indices=[np.concatenate([blocks[i] for i in draw]) for draw in sampled]
        batch=np.zeros((100,max(map(len,indices)),x.shape[1]))
        for i,ix in enumerate(indices):
            batch[i,:len(ix)]=x[ix]
        for k,v in metrics(batch).items():
            draws[k].extend(v)
    for k,v in metrics(x[None]).items():
        vals=np.array(draws[k])
        vals=vals[np.isfinite(vals)]
        stats[k]=None if not len(vals) else dict(value=float(v[0]),ci95=np.percentile(vals,[2.5,97.5]).tolist(),
            **({"simultaneous":np.percentile(vals,[.625,99.375]).tolist()} if k.endswith("_ae") else {}))
    return stats


def verdict(dev,val,m):
    supported=[]
    for t in ("win","place"):
        if dev[t+"_n"]<500 or val[t+"_n"]<200 or val["days" if t=="win" else "place_days"]<60:
            continue
        ae=val[t+"_ae"]["simultaneous"]
        roi=val[t+"_roi"]["ci95"]
        if ae[0]>1 and roi[0]>0 and (t=="place" or (m>1 and val["gain"]["ci95"][0]>0)):
            return "KEEP"
        supported.append((ae[1],roi[1]))
    if len(supported)==2 and (max(x[0] for x in supported)<=1 or max(x[1] for x in supported)<=0):
        return "KILL"
    return "NEEDS NEW DATA"


def save(result):
    base=Path("out/PREDICTIVE_HIDDEN_FORM_H2R_H3_20261216")
    base.parent.mkdir(exist_ok=True)
    base.with_suffix(".json").write_text(json.dumps(result,indent=2,allow_nan=False))
    lines=["# Hidden form · H2R and H3","", "Aggregate estimates only. Place A/E uses paid-slot proxy where declared slots unavailable. Going is descriptive. No verified morning clock. See JSON for sample counts, intervals, strata and missingness.",""]
    for year,a in result["audit"].items():
        lines.append(f"- {year} unusable Krok margins {a.get('margin_missing',0)} / {a.get('krok_starters',0)}, poor finishers {a.get('poor_margin_missing',0)} / {a.get('poor',0)}")
    for arm,obj in result["arms"].items():
        lines.extend(["",f"## {arm}","",json.dumps(obj["validation"]), "",obj["decision"]])
    lines.extend(["","H1 awaits QLD sectionals. Stewards data could separate interference from short-lived price spikes. All variants exploratory. No automatic promotion.","",result["verdict"]])
    base.with_suffix(".md").write_text("\n".join(lines)+"\n")


def main():
    import hashlib
    result=dict(lock=LOCK,run=os.getenv("GITHUB_RUN_ID"),audit={},arms={})
    decrypt,cleanup=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        kr=LimitedKrok("kr/krok",decrypt)
        hist={}
        train=defaultdict(list)
        for year in (2020,2021,2022):
            rows,result["audit"][year]=replay(year,kr,hist)
            for key,values in rows.items():
                train[key].extend(values)
        frozen={a:fit(train[a]) for a in ARMS}
        result["multipliers"]=frozen
        result["archive_refs"]={p:os.environ.get(p) for p in ("KR_SHA","BF_SHA","GITHUB_SHA")}
        result["code_sha256"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        result["freeze"]=hashlib.sha256(json.dumps(frozen,sort_keys=True).encode()).hexdigest()
        print("Development freeze",result["freeze"],frozen,flush=True)
        if kr.stats["unreadable_files"] or not (train["H2R"] or train["H3"]):
            result["verdict"]="NEEDS NEW DATA"
            result["reason"]="Development unreadable or empty. Validation not scored."
            save(result)
            return
        kr.ceiling=2023
        kr.cache.clear()
        val,result["audit"][2023]=replay(2023,kr,hist)
        result["unreadable"]=kr.stats["unreadable_files"]
    finally:
        cleanup()
    for arm,m in frozen.items():
        dev=summary(train[arm],m)
        v=summary(val[arm],m)
        decision=verdict(dev,v,m) if arm in ARMS[:2] else "EXPLORATORY"
        if result["unreadable"]: decision="NEEDS NEW DATA"
        slices={}
        for j,label in enumerate(("class","field","going"),1):
            slices[label]={k:summary([r for r in val[arm] if r[j]==k],m) for k in sorted(set(r[j] for r in val[arm]))}
        result["arms"][arm]=dict(development=dev,validation=v,segments=slices,decision=decision)
    choices=[result["arms"][a]["decision"] for a in ARMS[:2]]
    result["verdict"]="KEEP" if "KEEP" in choices else "KILL" if choices==["KILL","KILL"] else "NEEDS NEW DATA"
    save(result)


if __name__=="__main__":
    main()
