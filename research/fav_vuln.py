"""Study 2. Existing Study 1 archive readers, price normalisation and settlement."""
import hashlib
import json
import os
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from research.hidden_form_revision import (
    LimitedKrok, month, krok_race, horse_name, grade, get, num, normal,
    record, fit, gain, metrics, decryptor
)

LOCK = "cd19471faccdfb44116de319bf0612447a5ce06e"
TESTS = ["F"+str(n) for n in range(1,7)]
GROUPS = ["fav","pair","band","second","third"]
OPEN = ("WIN_OPENING_PRICE","WIN_PREPLAY_OPENING_PRICE")


def portfolios(prices):
    order = sorted(range(len(prices)), key=prices.__getitem__)
    if len(order)<2 or prices[order[0]]==prices[order[1]]:
        return {}
    fav=order[0]
    out={"fav":[fav],"band":[i for i in order[1:] if 10<=prices[i]<=30]}
    if len(order)>=3 and (len(order)==3 or prices[order[2]]<prices[order[3]]):
        out["pair"]=order[1:3]
    for j,label in [(1,"second"),(2,"third")]:
        if len(order)>j and prices.count(prices[order[j]])==1:
            out[label]=[order[j]]
    return out


def tests(cur,prev,n,price,opening,rates):
    flags={"base"}
    if cur["return"] or (prev and prev["return"] and cur["day"]-prev["day"]<90):
        flags.add("F1")
    if prev:
        a,b=prev["grade"],cur["grade"]
        rise=a and b and a[0]==b[0] and b[1]>a[1]
        drop=cur["dist"] and prev["dist"] and prev["dist"]-cur["dist"]>=200
        if rise or drop:
            flags.add("F2")
        old,new=prev["rider"],cur["rider"]
        if old in rates and new in rates and rates[new]<rates[old]:
            flags.add("F5")
    if n>=12 and cur["draw"]>=10:
        flags.add("F3")
    if n>=12 and price<=2:
        flags.add("F4")
    if opening and 1.01<=opening<=1000 and price>=1.2*opening:
        flags.add("F6")
    return flags


def evaluate(year,kr,hist,rides):
    if not 2020<=year<=kr.ceiling<=2023:
        raise ValueError("period")
    rows=defaultdict(list)
    audit=Counter()
    for m in range(1,13):
        path=Path(f"bf/betfair/ANZ_Thoroughbreds_{year}_{m:02}.csv.gz")
        if not path.exists():
            hist.clear()
            rides.clear()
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
                draws=[num(k.get("barrier")) for k in matched] if full else []
                if len(set(draws))!=n or not all(v and v>0 for v in draws):
                    draws=[0]*n
                prices=[get(x,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE") for x in field]
                groups=portfolios(prices) if all(v and 1.01<=v<=1000 for v in prices) else {}
                flags=set()
                for i,(x,h) in enumerate(zip(field,horses)):
                    p=hist.get(h)
                    identity=(matched[i] or {}).get("horse_id")
                    if p and identity and p["id"] and p["id"]!=identity:
                        p=None
                        audit["conflict"]+=1
                    cur=dict(day=t,grade=g,rider=riders[i],draw=draws[i],dist=num(r.get("DISTANCE")),id=identity)
                    cur["return"]=bool(p and t-p["day"]>=90)
                    updates[h]=cur if h and names[h]==1 and known[h]<=1 else None
                    if groups and i==groups["fav"][0]:
                        opening=get(x,*OPEN)
                        audit["opening_fields"]+=int(any(key in x for key in OPEN))
                        audit["opening_valid"]+=int(bool(opening and 1.01<=opening<=1000))
                        audit["draw_available"]+=int(bool(cur["draw"]))
                        audit["riders_comparable"]+=int(bool(p and p["rider"] in rates and cur["rider"] in rates))
                        flags=tests(cur,p,n,prices[i],opening,rates)
                if groups:
                    signals=[set() for x in field]
                    for group,indices in groups.items():
                        for i in indices:
                            signals[i].update((f,group) for f in flags)
                    record(rows,day,field,g,"<=9" if n<=9 else "10-11" if n<12 else "12+",signals,audit)
                labels=[x["WIN_RESULT"] for x in field]
                if all(riders) and labels.count("WINNER")==1 and set(labels)<={"WINNER","LOSER"}:
                    for rider,label in zip(riders,labels):
                        rides[rider].append((t,int(label=="WINNER")))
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
            if key=="win_ae" or key.endswith("roi"):
                tail=2.5/(6 if key=="win_ae" else 24)
                item["adjusted"]=np.percentile(v,[tail,100-tail]).tolist()
        out[key]=item
    return out


def decide(groups):
    def supported(g,t):
        v=g["validation"]
        return (g["development"][t+"_n"]>=500 and v[t+"_n"]>=200
                and v["days" if t=="win" else "place_days"]>=60)
    fav=groups["fav"]
    if not supported(fav,"win"):
        return "NEEDS DATA"
    v=fav["validation"]
    lo,hi=v["win_ae"]["adjusted"]
    rois=[groups[g]["validation"][t+"_roi"]["adjusted"] for g in ("pair","band")
          for t in ("win","place") if supported(groups[g],t)]
    if hi<1 and fav["multiplier"]<1 and v["gain"]["ci95"][0]>0 and any(a>0 for a,b in rois):
        return "KEEP"
    if lo>=1 or (len(rois)==4 and all(b<=0 for a,b in rois)):
        return "KILL"
    return "NEEDS DATA"


def save(result):
    out=Path("out")
    out.mkdir(exist_ok=True)
    path=out/"PREDICTIVE_FAV_VULN_20261216"
    path.with_suffix(".json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    lines=["# Favourite vulnerability · 2023 validation", "",
           "Betfair BSP at the off. Historical declaration fields are proxies. Place A/E uses settlement counts when paid slots are unavailable. Observed AU starts and complete rider records can be incomplete. No morning execution claim.",
           "", "Run "+result["run"]+" · freeze "+result["freeze"],"",
           "## Betfair–Krok starter links",""]
    lines+=["F1 first or second up after 90 days. F2 class rise or trip down 200m+. F3 barrier 10+ in 12+. F4 BSP ≤2 in 12+. F5 lower trailing rider strike. F6 drift ≥20%.",""]
    for year,a in result["audit"].items():
        lines.append(f"- {year} · {a.get('linked',0)} / {a.get('starters',0)} · {100*(a['link_rate'] or 0):.2f}%")
    lines+=["", "Intervals below are 95% day bootstrap bounds. JSON includes adjusted decision bounds, strike, drawdown, market loss, development and descriptive class and field-size slices. Pair backs both second and third. Band backs all non-favourites at $10–$30. Overlapping strategies are separate. Net ROI includes 7% commission.",""]
    for f,obj in result["tests"].items():
        lines.extend(["## "+f+" · "+obj["decision"],"",obj.get("note",""),"",
                      "|Group|Win / place n|Win A/E|Win ROI|Place A/E|Place ROI|Log loss gain|",
                      "|---|---|---|---|---|---|---|"])
        for group,g in obj["groups"].items():
            v=g["validation"]
            def fmt(k):
                if not v.get(k):
                    return "—"
                a,b=v[k]["ci95"]
                pattern=".1%" if k.endswith("roi") else ".6f" if k=="gain" else ".3f"
                return " ".join(format(t,pattern) for t in (v[k]["value"],a,b))
            lines.append(f"|{group}|{v['win_n']} / {v['place_n']}|"+
                         "|".join(fmt(k) for k in ("win_ae","win_roi","place_ae","place_roi","gain"))+"|")
        lines.append("")
    lines+=["## Decisions",""]+[f"- {f} · {result['tests'][f]['decision']}" for f in TESTS]
    path.with_suffix(".md").write_text("\n".join(lines)+"\n")


def main():
    result=dict(run=os.environ["GITHUB_RUN_ID"],lock=LOCK,audit={},tests={},
                archive={key:os.environ[key] for key in ("KR_SHA","BF_SHA","GITHUB_SHA")})
    hist,rides,train={},defaultdict(deque),defaultdict(list)
    decrypt,cleanup=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        kr=LimitedKrok("kr/krok",decrypt)
        for year in (2020,2021,2022):
            data,result["audit"][year]=evaluate(year,kr,hist,rides)
            for key,rows in data.items():
                train[key].extend(rows)
        if not train["base","fav"] or kr.stats["unreadable_files"]:
            raise ValueError("development failed")
        frozen={(f,g):fit(train[f,g]) for f in ["base"]+TESTS for g in GROUPS}
        result["freeze"]=hashlib.sha256(json.dumps(sorted(frozen.items())).encode()).hexdigest()
        print("Development frozen",result["freeze"],flush=True)
        kr.cache.clear()
        kr.ceiling=2023
        val,result["audit"][2023]=evaluate(2023,kr,hist,rides)
        result["unreadable"]=kr.stats["unreadable_files"]
    finally:
        cleanup()
    incomplete=result["unreadable"] or any(a.get("missing_month") or not a.get("scored_markets") for a in result["audit"].values())
    for f in ["base"]+TESTS:
        obj=result["tests"][f]={"groups":{}}
        for group in GROUPS:
            m=frozen[f,group]
            rows=val[f,group]
            segments={}
            for i,label in ((1,"class"),(3,"field_size")):
                segments[label]={k:describe([r for r in rows if r[i]==k],m) for k in sorted({r[i] for r in rows})}
            obj["groups"][group]=dict(development=describe(train[f,group],m),validation=describe(rows,m),
                                      multiplier=m,segments=segments)
        obj["decision"]="reference" if f=="base" else decide(obj["groups"])
        if incomplete and f!="base":
            obj.update(decision="NEEDS DATA",note="Incomplete archive.")
        if f=="F6" and not result["audit"][2023].get("opening_valid"):
            obj.update(decision="NEEDS DATA",note="Skipped. No usable explicit opening quote.")
    save(result)


if __name__=="__main__":
    main()
