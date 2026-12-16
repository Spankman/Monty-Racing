"""Study 7 pure analysis functions. No archive access, scheduler or production entry point.

Input: chronological verified AU markets with day, meeting (canonical RQ code),
race, state, complete and runners. Runner keys include stable id, horse, tab,
verified, continuous (from prior start), declared_class, prior-result margin,
and Study 1 Betfair market columns. Missing starts must break continuity.
Reports keyed by (day, meeting) use #802 JSON plus independently verified
metadata: complete, parser role and outcome-blind reviewed incident codes.
Publication timing is approximated by the preregistered meeting gap.
"""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import numpy as np
from research.hidden_form_revision import horse_name, grade, record, fit, gain, get, metrics

LOCK = "646799e0feba461f64a923a6505d69ba63072d7c"
PRIMARY = 7
GAPS = (PRIMARY, 3, 14)
OWN = {"slow_or_awkward_begin", "wide_without_cover"}
ARMS = tuple("S"+str(i) for i in range(1,8))
TROUBLE = {"held_up","checked","hampered","crowded","blocked_for_run"}
CODES = TROUBLE | {"slow_or_awkward_begin","wide_without_cover","adverse_vet"}


def attributed(market, runner, doc):
    """None means unknown. An empty set means a verified no-comment starter."""
    if not doc or not doc.get("complete"):
        return None
    day = market["day"]
    if (doc.get("date"),doc.get("meeting")) != (day,market["meeting"]):
        return None
    rows = doc.get("races",{}).get(str(market["race"]))
    if not isinstance(rows,list) or not rows or not market.get("complete"):
        return None
    roster = {horse_name(r["horse"]):str(r["tab"]) for r in market["runners"]}
    if not all(roster) or len(roster)!=len(market["runners"]) or len(set(roster.values()))!=len(roster):
        return None
    seen = set()
    found = set()
    for row in rows:
        name = horse_name(row.get("horse"))
        if name not in roster or name in seen or not str(row.get("comment") or "").strip():
            return None
        if any(row.get(k) is not None and str(row[k])!=roster[name]
               for k in ("tab","saddlecloth","tab_number")):
            return None
        seen.add(name)
        if name == horse_name(runner["horse"]):
            # Mentions alone may describe a different horse or a negative examination.
            if not isinstance(row.get("reviewed"),list):
                return None
            role = row.get("role")
            if role not in ("victim", "own", "own_action", None):
                return None
            found = set(row["reviewed"])
            if role != "victim":
                found &= OWN
            if not found or not found <= CODES:
                return None
    return found


def exposure(market, runner, doc, target_day, minimum=PRIMARY):
    if minimum not in GAPS:
        raise ValueError("unregistered gap")
    if (date.fromisoformat(target_day)-date.fromisoformat(market["day"])).days < minimum:
        return None
    return attributed(market,runner,doc)


def classify(codes, old, cur):
    if codes is None:
        return set()
    a,b = grade(old.get("declared_class")),grade(cur.get("declared_class"))
    price = get(cur,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE")
    margin = get(old,"margin")
    close = (margin is not None and 0<=margin<=3) or old.get("PLACE_RESULT")=="WINNER"
    gates = [True,True,True,close,bool(a and b and a[0]==b[0] and b[1]<=a[1]),
             True, bool(price and 10<=price<=30)]
    flags = [bool(codes & TROUBLE),"slow_or_awkward_begin" in codes,"wide_without_cover" in codes]
    excuse = any(flags)
    flags += [excuse,excuse,"adverse_vet" in codes,excuse]
    return {s for s,g,f in zip(ARMS,gates,flags) if g and (not codes or f)}


def eligible(field):
    return (len(field)>=2 and sum(r["WIN_RESULT"]=="WINNER" for r in field)==1
            and all(r["WIN_RESULT"] in ("WINNER","LOSER") and
                    1.01 <= (get(r,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE") or 0)<=1000 for r in field))


def cohorts(markets,reports,history,validation=False):
    """One partition per call. Carry history, never matched sets, across splits."""
    audit=defaultdict(Counter)
    pool=defaultdict(lambda: [[],[]])
    events=[]
    last=None
    for day,meetings in markets:
        year=date.fromisoformat(day).year
        if year not in ((2023,) if validation else (2020,2021,2022)) or (last and day<=last):
            raise ValueError("outside partition or unordered day")
        last=day
        a=audit[year]
        for gap in GAPS:
            for metric in ("raw_excluded","eligible","excluded","kept","incident_excluded","control_excluded"):
                a[f"{gap}d_{metric}"]+=0
        names=Counter(horse_name(r["horse"]) for m in meetings for r in m["runners"])
        ids=Counter(r["id"] for m in meetings for r in m["runners"])
        for m in meetings:
            if m["day"]!=day:
                raise ValueError("day mismatch")
            field=m["runners"]
            valid=m.get("complete") and eligible(field)
            idx=len(events)
            events.append((m,[set() for r in field]))
            for i,r in enumerate(field):
                ident=r["id"]
                prev=history.get(ident)
                ok=ident and ids[ident]==1 and names[horse_name(r["horse"])]==1 and r.get("verified")
                history[ident]=(m,r) if ok else None
                if not prev or prev[0]["state"]!="QLD":
                    continue
                a["prior_qld"]+=1
                pm,p=prev
                elapsed=(date.fromisoformat(day)-date.fromisoformat(pm["day"])).days
                for gap in GAPS:
                    a[f"{gap}d_raw_excluded"]+=int(elapsed<gap)
                if not ok or not r.get("continuous") or horse_name(p["horse"])!=horse_name(r["horse"]):
                    a["identity_or_gap"]+=1
                    continue
                key=(pm["day"],pm["meeting"])
                doc=reports.get(key)
                if doc:
                    a["report_found"]+=1
                codes=attributed(pm,p,doc)
                if codes is None:
                    a["unverified"]+=1
                    continue
                a["linked"]+=1
                a["incident" if codes else "no_comment"]+=1
                if not valid:
                    a["invalid_target"]+=1
                    continue
                for gap in GAPS:
                    prefix=f"{gap}d_"
                    a[prefix+"eligible"]+=1
                    if elapsed<gap:
                        a[prefix+"excluded"]+=1
                        a[prefix+("incident_excluded" if codes else "control_excluded")]+=1
                        continue
                    a[prefix+"kept"]+=1
                    for s in classify(codes,p,r):
                        pool[key,(gap,s)][int(not codes)].append((idx,i))
    for (_,s),arms in pool.items():
        if all(arms):
            for j,entries in enumerate(arms):
                for idx,i in entries:
                    events[idx][1][i].add((s,j))
    rows=defaultdict(list)
    for m,signals in events:
        if not any(signals):
            continue
        field=[dict(r) for r in m["runners"]]
        slots=m.get("paid_slots")
        if not slots or sum(r.get("PLACE_RESULT")=="WINNER" for r in field)!=slots:
            for r in field:
                r["PLACE_RESULT"]=None
        field[0]["NUMBER_OF_PLACES"]=slots
        g=grade(m.get("declared_class"))
        record(rows,m["day"],field,g,"all",signals,Counter())
        for band in ("<4","4-<10","10-30",">30"):
            subset=[]
            for r,flags in zip(field,signals):
                v=get(r,"WIN_BSP","BSP","WIN_BETFAIR_STARTING_PRICE")
                price="<4" if v<4 else "4-<10" if v<10 else "10-30" if v<=30 else ">30"
                subset.append({(s,j,band) for s,j in flags} if band==price else set())
            if any(subset):
                record(rows,m["day"],field,g,"all",subset,Counter())
    for a in audit.values():
        a["join_rate"]=a["linked"]/a["prior_qld"] if a["prior_qld"] else None
        for gap in GAPS:
            a[f"{gap}d_join_rate"]=a[f"{gap}d_kept"]/a["prior_qld"] if a["prior_qld"] else None
    grouped={gap:defaultdict(list) for gap in GAPS}
    for ((gap,s),*suffix),values in rows.items():
        grouped[gap][(s,*suffix)]=values
    return grouped,dict(audit)


def cohort(*args,**kwargs):
    grouped,audit=cohorts(*args,**kwargs)
    return grouped[PRIMARY],audit

from research.trainer_intent import describe


def paired(groups,m):
    days=sorted({r[0] for group in groups for r in group})
    if not days or not all(groups):
        return {}
    rng=np.random.default_rng(20261217)
    weights=rng.multinomial(len(days),np.full(len(days),1/len(days)),size=5000)
    draws=[]
    stats=[]
    index={day:i for i,day in enumerate(days)}
    for rows in groups:
        daily=np.zeros((len(days),11))
        x=np.array([r[-1] for r in rows],float)
        np.add.at(daily,[index[r[0]] for r in rows],np.column_stack((x,gain(x,m),np.ones(len(x)))))
        total=weights@daily
        draws.append(metrics(total[total[:,-1]>0,None,:]))
        stats.append(describe(rows,m))
    for obj,samples in zip(stats,draws):
        for k,v in samples.items():
            if obj.get(k) and not k.endswith("drawdown"):
                obj[k].pop("adjusted",None)
                obj[k]["ci95"]=np.nanpercentile(v,[2.5,97.5]).tolist()
                if k in ("win_ae","win_roi"):
                    obj[k]["bonferroni"]=np.nanpercentile(v,[2.5/7,100-2.5/7]).tolist()
    return dict(signal=stats[0],control=stats[1],
                contrast=stats[0]["win_ae"]["value"]-stats[1]["win_ae"]["value"])


def decide(s,dev,v):
    if not dev or not v:
        return "NEEDS DATA"
    x=v["signal"]
    if dev["signal"]["win_n"]<500 or x["win_n"]<200 or x["days"]<60 or v["control"]["win_n"]<100:
        return "NEEDS DATA"
    lo,hi=x["win_ae"]["bonferroni"]
    rlo,rhi=x["win_roi"]["bonferroni"]
    improved=x["gain"]["ci95"][0]>0
    if s=="S6":
        if hi<1 and improved and v["contrast"]<0:
            return "KEEP risk only"
        return "KILL" if lo>=1 else "NEEDS DATA"
    if lo>1 and rlo>0 and improved and v["contrast"]>0:
        return "KEEP"
    return "KILL" if hi<=1 or rhi<=0 else "NEEDS DATA"


def summarise(rows,frozen):
    out={}
    for s in ARMS:
        group=[rows[s,j] for j in (0,1)]
        result=paired(group,frozen[s])
        if result:
            segments={}
            for i,label in ((1,"class"),(2,"field")):
                segments[label]={k:paired([[r for r in g if r[i]==k] for g in group],frozen[s])
                                 for k in sorted({r[i] for g in group for r in g})}
            segments["price"]={k:paired([rows[s,j,k] for j in (0,1)],frozen[s])
                               for k in ("<4","4-<10","10-30",">30")}
            result["segments"]=segments
        out[s]=result
    return out


def study(manifest,load_split,claim_once):
    """Future authorised harness must supply an atomic durable claim and lazy split reader."""
    if not all(manifest.get(k) is True for k in ("backfill_signed_off","metadata_verified","authorised")):
        raise ValueError("backfill or permission missing")
    if set(manifest.get("years",[]))!={2020,2021,2022,2023} or not manifest.get("source_hashes"):
        raise ValueError("incomplete manifest")
    if not claim_once(LOCK):
        raise ValueError("already claimed")
    history={}
    groups,audit=cohorts(*load_split((2020,2021,2022)),history)
    rows=groups[PRIMARY]
    if set(audit)!={2020,2021,2022} or not any(rows.values()):
        raise ValueError("development incomplete")
    frozen={s:fit(rows[s,0]) for s in ARMS}
    digest=hashlib.sha256(json.dumps([LOCK,manifest,frozen],sort_keys=True).encode()).hexdigest()
    dev=summarise(rows,frozen)
    valgroups,vaudit=cohorts(*load_split((2023,)),history,validation=True)
    if 2023 not in vaudit:
        raise ValueError("missing validation")
    val=summarise(valgroups[PRIMARY],frozen)
    sensitivity={g:dict(development=summarise(groups[g],frozen),validation=summarise(valgroups[g],frozen))
                 for g in GAPS if g!=PRIMARY}
    return dict(primary_days=PRIMARY,sensitivity=sensitivity,freeze=digest,multipliers=frozen,development=dev,validation=val,
                join={**audit,**vaudit},decisions={s:decide(s,dev[s],val[s]) for s in ARMS})
