"""Study 3. Existing Study 1 archive readers, price normalisation and settlement."""
import hashlib
import json
import os
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from research.hidden_form_revision import (
    LimitedKrok, month, krok_race, horse_name, grade, get, num, normal,
    fair, record, fit, gain, metrics, decryptor
)

LOCK = "323e5ae66c493272a063df5d1deb8c8c2d0dc98b"
TESTS = ["T1","T2","T3","T4","T5","T6a","T6b"]
BANDS = ["<4","4-<10","10-30",">30"]


def band(price):
    return BANDS[0 if price<4 else 1 if price<10 else 2 if price<=30 else 3]


def moves(cur,p,rates,trainer,history):
    flags=set()
    if not p:
        return flags
    a,b=p["grade"],cur["grade"]
    if p["close"]:
        if a and b and a[0]==b[0] and a[1]>b[1]:
            flags.add("T1")
        if p["return"] and 0<cur["day"]-p["day"]<90:
            flags.add("T3")
        if p["dist"] and cur["dist"] and abs(cur["dist"]-p["dist"])>=400:
            flags.add("T4")
    old,new=p["rider"],cur["rider"]
    if old in rates and new in rates and rates[new]-rates[old]>=.05-1e-12:
        flags.add("T2")
    if trainer:
        for f in sorted(flags):
            n,w,e=history.get((trainer,f),(0,0,0))
            if n>=30 and (w+5)/(e+5)>=1.10:
                flags.add("T5")
                break
    if "T2" in flags:
        if "T1" in flags:
            flags.add("T6a")
        if "T3" in flags:
            flags.add("T6b")
    return flags


def evaluate(year,kr,hist,rides,history):
    if not 2020<=year<=kr.ceiling<=2023:
        raise ValueError("period")
    rows=defaultdict(list)
    audit=Counter()
    for m in range(1,13):
        path=Path(f"bf/betfair/ANZ_Thoroughbreds_{year}_{m:02}.csv.gz")
        if not path.exists():
            hist.clear()
            rides.clear()
            history.clear()
            audit["missing_month"]+=1
            continue
        days=month(path,audit)
        today=date(year,m,1)
        while today.month==m:
            day=today.isoformat()
            t=today.toordinal()
            today+=timedelta(days=1)
            index=kr.day(day)
            markets=days.get(day,{})
            known=Counter(horse_name(k.get("name")) for races in index.values() for race in races
                          for k in race.get("runners",[]) if not k.get("is_scratched"))
            names=Counter(horse_name(r.get("SELECTION_NAME")) for field in markets.values() for r in field)
            updates={key:None for key in known}
            pending=[]
            rates={}
            for rider,q in rides.items():
                while q and q[0][0]<t-365:
                    q.popleft()
                if len(q)>=30 and t-date(2020,1,1).toordinal()>=365:
                    rates[rider]=sum(v for _,v in q)/len(q)
            for _,field in sorted(markets.items()):
                r=field[0]
                race=krok_race(index,r["TRACK"],r["RACE_NO"].split(".")[0]) or {}
                active=[k for k in race.get("runners",[]) if not k.get("is_scratched")]
                links=defaultdict(list)
                for k in active:
                    links[str(k.get("tab_number")),horse_name(k.get("name"))].append(k)
                horses=[horse_name(x.get("SELECTION_NAME")) for x in field]
                matched=[]
                for x,h in zip(field,horses):
                    hit=links[x.get("TAB_NUMBER","").split(".")[0],h]
                    matched.append(hit[0] if h and len(hit)==1 and names[h]==known[h]==1 else None)
                n=len(field)
                audit["starters"]+=n
                audit["linked"]+=sum(k is not None for k in matched)
                full=all(matched) and len(active)==n
                audit["full_fields"]+=int(full)
                audit["fields"]+=1
                g=grade(race.get("race_class")) if full else None
                riders=[normal(k.get("jockey")) for k in matched] if full else []
                if not all(riders) or len(set(riders))!=n:
                    riders=[""]*n
                trainers=[normal(k.get("trainer")) for k in matched] if full else []
                if not all(trainers) or not full:
                    trainers=[""]*n
                signals=[]
                for i,(x,h) in enumerate(zip(field,horses)):
                    p=hist.get(h) if h and names[h]==1 and known[h]<=1 else None
                    k=matched[i] or {}
                    identity=k.get("horse_id")
                    if p and identity and p["id"] and p["id"]!=identity:
                        p=None
                        audit["conflict"]+=1
                    cur=dict(day=t,grade=g,rider=riders[i],dist=num(r.get("DISTANCE")),id=identity)
                    cur["return"]=bool(p and t-p["day"]>=90)
                    signals.append(moves(cur,p,rates,trainers[i],history))
                    # This margin can enter only a later local date.
                    margin=num(k.get("margin"))
                    cur["close"]=x["WIN_RESULT"]=="WINNER" or (x["WIN_RESULT"]=="LOSER" and margin is not None and 0<margin<=3)
                    updates[h]=cur if h and names[h]==1 and known[h]<=1 else None
                prices=[get(x,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE") for x in field]
                valid=all(v and 1.01<=v<=1000 for v in prices)
                if valid and year==2023:
                    for i,fs in enumerate(signals):
                        fs.update((f,band(prices[i])) for f in list(fs))
                record(rows,day,field,g,"<=9" if n<=9 else "10-11" if n<12 else "12+",signals,audit)
                labels=[x["WIN_RESULT"] for x in field]
                if n>=2 and labels.count("WINNER")==1 and set(labels)<={"WINNER","LOSER"}:
                    if all(riders):
                        for rider,label in zip(riders,labels):
                            rides[rider].append((t,int(label=="WINNER")))
                    if valid and all(trainers):
                        for trainer,fs,y,q in zip(trainers,signals,labels,fair(prices)):
                            for f in fs.intersection(TESTS[:4]):
                                pending.append(((trainer,f),int(y=="WINNER"),float(q)))
            for key,w,q in pending:
                count,wins,expected=history.get(key,(0,0,0))
                history[key]=(count+1,wins+w,expected+q)
            hist.update(updates)
    out=dict(audit)
    out["link_rate"]=audit["linked"]/audit["starters"] if audit["starters"] else None
    return rows,out
 
def describe(rows,m):
    if not rows:
        return dict(win_n=0,place_n=0,days=0,place_days=0,races=0)
    x=np.array([r[-1] for r in rows],float)
    x=np.column_stack((x,gain(x,m),np.ones(len(x))))
    days,ix=np.unique([r[0] for r in rows],return_index=True)
    daily=np.add.reduceat(x,ix,axis=0)
    n=len(days)
    out=dict(win_n=int(x[:,0].sum()),place_n=int(x[:,5].sum()),days=n,
             place_days=int((daily[:,5]>0).sum()),races=len(x))
    rng=np.random.default_rng(20261216)
    totals=rng.multinomial(n,np.full(n,1/n),size=5000)@daily
    draws=metrics(totals[:,None,:])
    for key,value in metrics(x[None]).items():
        if not np.isfinite(value[0]):
            out[key]=None
            continue
        item={"value":float(value[0])}
        if not key.endswith("drawdown"):
            v=draws[key][np.isfinite(draws[key])]
            item["ci95"]=np.percentile(v,[2.5,97.5]).tolist()
            if key.endswith("_ae") or key.endswith("roi"):
                tail=2.5/14
                item["adjusted"]=np.percentile(v,[tail,100-tail]).tolist()
        out[key]=item
    return out


def decide(dev,v,m):
    bounds=[]
    for t in ("win","place"):
        if dev[t+"_n"]<500 or v[t+"_n"]<200 or v["days" if t=="win" else "place_days"]<60:
            continue
        a=v[t+"_ae"]["adjusted"]
        r=v[t+"_roi"]["adjusted"]
        if a[0]>1 and r[0]>0 and (t=="place" or (m>1 and v["gain"]["ci95"][0]>0)):
            return "KEEP"
        bounds.append((a[1],r[1]))
    if len(bounds)==2 and (max(a for a,r in bounds)<=1 or max(r for a,r in bounds)<=0):
        return "KILL"
    return "NEEDS DATA"


def save(result):
    root=Path("out")
    root.mkdir(exist_ok=True)
    path=root/"PREDICTIVE_TRAINER_INTENT_20261216"
    path.with_suffix(".json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    lines=["# Trainer intent · 2023 validation","", "Run "+result["run"]+" · freeze "+result["freeze"],"",
           "Prior local dates only. Archived declarations are proxies. Place A/E may use settled place counts. Exact links and full-field requirements restrict coverage. These are associations, not evidence of deliberate placement.",
           "", "## Betfair–Krok links",""]
    for y,a in result["audit"].items():
        lines.append(f"- {y} · {a.get('linked',0)} / {a.get('starters',0)} ({100*(a['link_rate'] or 0):.2f}%), complete fields {a.get('full_fields',0)} / {a.get('fields',0)}")
    lines+=["","T1 class relief, T2 rider upgrade, T3 close first-up, T4 distance change, T5 prior trainer advantage, T6a T2 with T1, T6b T2 with T3.",
            "", "95% day bootstrap intervals. Net ROI includes 7% commission. Adjusted bounds, development and strata in JSON.","",
            "|Test|Win / place n|Win A/E|Win ROI|Place A/E|Place ROI|Market loss|Adjusted loss|Gain|Verdict|","|---|---|---|---|---|---|---|---|---|---|"]
    for f,obj in result["tests"].items():
        v=obj["validation"]
        def fmt(k):
            if not v.get(k):
                return "—"
            a,b=v[k]["ci95"]
            spec=".1%" if k.endswith("roi") else ".3f" if k.endswith("ae") else ".6f"
            return format(v[k]["value"],spec)+" ["+format(a,spec)+", "+format(b,spec)+"]"
        lines.append(f"|{f}|{v['win_n']} / {v['place_n']}|"+
                     "|".join(fmt(k) for k in ("win_ae","win_roi","place_ae","place_roi","market_loss","adjusted_loss","gain"))+"|"+obj["decision"]+"|")
    lines+=["","T6 overall · "+result["T6"]]
    path.with_suffix(".md").write_text("\n".join(lines)+"\n")


def main():
    result=dict(run=os.environ["GITHUB_RUN_ID"],lock=LOCK,audit={},tests={},
                archive={key:os.environ[key] for key in ("KR_SHA","BF_SHA","GITHUB_SHA")})
    history={}
    hist,rides,train={},defaultdict(deque),defaultdict(list)
    decrypt,cleanup=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        kr=LimitedKrok("kr/krok",decrypt)
        for year in (2020,2021,2022):
            data,result["audit"][year]=evaluate(year,kr,hist,rides,history)
            for key,rows in data.items():
                train[key].extend(rows)
        if not any(train.values()) or kr.stats["unreadable_files"]:
            raise ValueError("development failed")
        frozen={f:fit(train[f]) for f in TESTS}
        result["freeze"]=hashlib.sha256(json.dumps(sorted(frozen.items())).encode()).hexdigest()
        print("Development frozen",result["freeze"],flush=True)
        kr.cache.clear()
        kr.ceiling=2023
        val,result["audit"][2023]=evaluate(2023,kr,hist,rides,history)
        result["unreadable"]=kr.stats["unreadable_files"]
    finally:
        cleanup()
    incomplete=result["unreadable"] or any(a.get("missing_month") or not a.get("scored_markets") for a in result["audit"].values())
    for f in TESTS:
        m=frozen[f]
        dev=describe(train[f],m)
        v=describe(val[f],m)
        segments={"price_band":{k:describe(val[f,k],m) for k in BANDS}}
        for i,label in ((1,"class"),(3,"field_size")):
            segments[label]={k:describe([r for r in val[f] if r[i]==k],m) for k in sorted({r[i] for r in val[f]})}
        result["tests"][f]=dict(multiplier=m,development=dev,validation=v,segments=segments,
                                 decision="NEEDS DATA" if incomplete else decide(dev,v,m))
    joint=[result["tests"][f]["decision"] for f in ("T6a","T6b")]
    result["T6"]="KEEP" if "KEEP" in joint else "KILL" if joint==["KILL","KILL"] else "NEEDS DATA"
    save(result)


if __name__=="__main__":
    main()
