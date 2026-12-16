"""Development matching sensitivity. Existing Study 1 archive readers, price normalisation and settlement."""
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

from research.trainer_intent import moves, describe, TESTS
from research.fav_vuln import portfolios

KEYS=TESTS+[f+"_"+g for f in ("F3","F5") for g in ("fav","pair","band","second","third")]


def opposition(prices,draws,linked,lower,strict):
    groups=portfolios(prices)
    hits=[set() for _ in prices]
    if not groups:
        return hits
    fav=groups["fav"][0]
    if strict and not linked[fav]:
        return hits
    for flag,ok in (("F3",len(prices)>=12 and draws[fav]>=10),("F5",lower[fav])):
        if ok:
            for group,indices in groups.items():
                for i in indices:
                    if not strict or linked[i]:
                        hits[i].add(flag+"_"+group)
    return hits


def evaluate(year,kr,hist,rides,history,individual,selected):
    if not 2020<=year<=kr.ceiling<=2022:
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
            for market,field in sorted(markets.items()):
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
                for x,k in zip(field,matched):
                    label="winner" if x["WIN_RESULT"]=="WINNER" else "other"
                    audit[label]+=1
                    audit[label+"_linked"]+=int(bool(k))
                audit["starters"]+=n
                audit["linked"]+=sum(k is not None for k in matched)
                full=all(matched) and len(active)==n
                audit["full_fields"]+=int(full)
                audit["fields"]+=1
                g=grade(race.get("race_class")) if full or individual else None
                riders=[normal((k or {}).get("jockey")) for k in matched]
                trainers=[normal((k or {}).get("trainer")) for k in matched]
                draws=[num((k or {}).get("barrier")) or 0 for k in matched]
                if individual:
                    rc,dc=Counter(riders),Counter(draws)
                    riders=[r if rc[r]==1 else "" for r in riders]
                    draws=[d if dc[d]==1 else 0 for d in draws]
                else:
                    if not full or not all(riders) or len(set(riders))!=n:
                        riders=[""]*n
                    if not full or not all(trainers):
                        trainers=[""]*n
                    if not full or len(set(draws))!=n or min(draws)<=0:
                        draws=[0]*n
                signals=[]
                lower=[]
                for i,(x,h) in enumerate(zip(field,horses)):
                    p=hist.get(h) if h and names[h]==1 and known[h]<=1 else None
                    k=matched[i] or {}
                    identity=k.get("horse_id")
                    if p and identity and p["id"] and p["id"]!=identity:
                        p=None
                        audit["conflict"]+=1
                    cur=dict(day=t,grade=g if k else None,rider=riders[i],dist=num(r.get("DISTANCE")),id=identity)
                    cur["return"]=bool(p and t-p["day"]>=90)
                    lower.append(bool(p and p["rider"] in rates and riders[i] in rates and rates[riders[i]]<rates[p["rider"]]))
                    signals.append(moves(cur,p,rates,trainers[i],history))
                    # This margin can enter only a later local date.
                    margin=num(k.get("margin"))
                    cur["close"]=x["WIN_RESULT"]=="WINNER" or (x["WIN_RESULT"]=="LOSER" and margin is not None and 0<margin<=3)
                    updates[h]=cur if h and names[h]==1 and known[h]<=1 else None
                prices=[get(x,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE") for x in field]
                valid=all(v and 1.01<=v<=1000 for v in prices)
                if valid:
                    groups=opposition(prices,draws,matched,lower,individual)
                    for fs,extra in zip(signals,groups):
                        fs.update(extra)
                record(rows,day,field,g,"<=9" if n<=9 else "10-11" if n<12 else "12+",signals,audit)
                labels=[x["WIN_RESULT"] for x in field]
                if n>=2 and labels.count("WINNER")==1 and set(labels)<={"WINNER","LOSER"}:
                    if valid:
                        for i,fs in enumerate(signals):
                            for f in fs:
                                selected[f].add((day,market[1],i))
                    if individual or all(riders):
                        for rider,label in zip(riders,labels):
                            if rider:
                                rides[rider].append((t,int(label=="WINNER")))
                    if valid and (individual or all(trainers)):
                        for trainer,fs,y,q in zip(trainers,signals,labels,fair(prices)):
                            if not trainer:
                                continue
                            for f in fs.intersection(TESTS[:4]):
                                pending.append(((trainer,f),int(y=="WINNER"),float(q)))
            for key,w,q in pending:
                count,wins,expected=history.get(key,(0,0,0))
                history[key]=(count+1,wins+w,expected+q)
            hist.update(updates)
    out=dict(audit)
    out["link_rate"]=audit["linked"]/audit["starters"] if audit["starters"] else None
    return rows,out
 

PUBLISHED={"T1":5330,"T2":15212,"T3":12421,"T4":7234,"T5":1848,"T6a":398,"T6b":727,"F3_fav":97,"F3_pair":192,"F3_band":442,"F3_second":96,"F3_third":95,"F5_fav":3215,"F5_pair":6372,"F5_band":10281,"F5_second":3189,"F5_third":3162}


def replay(decrypt,individual):
    kr=LimitedKrok("kr/krok",decrypt)
    hist,rides,history={},defaultdict(deque),{}
    samples,selected=defaultdict(list),defaultdict(set)
    audits={}
    for year in (2020,2021,2022):
        data,a=evaluate(year,kr,hist,rides,history,individual,selected)
        if a.get("missing_month") or not a.get("scored_markets") or kr.stats["unreadable_files"]:
            raise ValueError("Incomplete development coverage")
        audits[year]=a
        for k,v in data.items():
            samples[k].extend(v)
    summaries={}
    for key in KEYS:
        if sum(r[-1][0] for r in samples[key])!=len(selected[key]):
            raise ValueError("selection accounting")
        summaries[key]=describe(samples[key],fit(samples[key]))
    return summaries,selected,audits


def main():
    result={k:os.getenv(k) for k in ("GITHUB_RUN_ID","GITHUB_SHA","KR_SHA","BF_SHA")}
    decrypt,cleanup=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        before,old,a=replay(decrypt,False)
        after,new,b=replay(decrypt,True)
    finally:
        cleanup()
    assert a==b
    result.update(audit=a,tests={})
    lines=["# Development matching sensitivity · 2020–22","",
           "Run "+result["GITHUB_RUN_ID"]+". Same archive for both methods. Prior published F counts used an earlier Krok snapshot. New and lost are individual win selections. Recomputed histories can change membership in both directions. No 2023 or later race files used.","",
           "Runner-level estimates with 95% day intervals on net returns. Descriptive only. Place slots may use realised counts. JSON includes both methods and in-sample losses.","",
           "|Rule|Published|Old|New|Added|Lost|Net|Win A/E|Win ROI|Place n|Place A/E|Place ROI|",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for key in KEYS:
        x,y=old[key],new[key]
        v=after[key]
        result["tests"][key]=dict(published=PUBLISHED[key],old=before[key],new=v,
            added=len(y-x),lost=len(x-y),retained=len(x&y),net=len(y)-len(x))
        def show(t):
            if not v.get(t+"_ae"):
                return "—|—"
            r=v[t+"_roi"]
            l,h=r["ci95"]
            return f"{v[t+'_ae']['value']:.3f}|{r['value']:.1%} [{l:.1%}, {h:.1%}]"
        lines.append(f"|{key}|{PUBLISHED[key]}|{len(x)}|{len(y)}|{len(y-x)}|{len(x-y)}|{len(y)-len(x):+d}|{show('win')}|{v['place_n']}|{show('place')}|")
    lines+=["","## Linkage diagnostic",""]
    for year,s in a.items():
        lines.append(f"- {year} · overall {s['link_rate']:.2%}, winners {s.get('winner_linked',0)/s['winner']:.2%}, other starters {s.get('other_linked',0)/s['other']:.2%}")
    lines+=["","Different match rates by result may bias estimates. T3 and T4 are controls. No production change or promotion."]
    path=Path("out/MATCHING_DEV_20261216")
    path.parent.mkdir(exist_ok=True)
    path.with_suffix(".md").write_text("\n".join(lines)+"\n")
    path.with_suffix(".json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
