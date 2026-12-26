"""Job3 diagnostic, locked 22-Dec feature spec plus preregistered partial contrast.
Only pinned 2022/23 source input, private compute, aggregate outputs.
"""
import argparse, collections, datetime, gzip, hashlib, io, json, math, os, re, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from scipy.optimize import minimize
from research import form_blend_dataset as bf
from research.pace_position_pilot import positive_clock
from research.pace_identity_diagnose import source_name
from research.pace_roster_probe import exact_value
from operations.meeting_names import normal, same_meeting, course_venue
C=collections.Counter
D=collections.defaultdict
SEED=20261222

def venue_match(a,b):
    return same_meeting(a,b) or (course_venue(a) or normal(a))==(course_venue(b) or normal(b))

def source_roots(archive, rows, counts):
    for row in rows:
        path=Path(row["path"])
        if path.parent!=Path("raw/rq-sectionals")/row["day"] or not path.name.endswith(".zip.gz"):
            raise ValueError("source scope")
        raw=gzip.decompress((archive/path).read_bytes())
        if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
            raise ValueError("archive hash")
        counts["verified_zip"]+=1
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000:
                raise ValueError("archive bound")
            for info in z.infolist():
                if not info.filename.lower().endswith(".xml") or info.is_dir():continue
                raw=z.read(info)
                if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():continue
                try:root=ET.fromstring(raw)
                except ET.ParseError:
                    counts["invalid_xml"]+=1;continue
                if root.tag!="RaceSummary" or root.get("EventDate","")[:10]!=row["day"]:continue
                horses=root.findall("./Horses/HorseSummary"); by={}
                for h in horses:
                    tab=exact_value(h,"Bib"); name=bf.horse_name(source_name(h)); code=exact_value(h,"HorseCode")
                    if not tab or not tab.isdigit() or not name or not code or str(int(tab)) in by:break
                    by[str(int(tab))]=(name,code,h)
                if len(by)!=len(horses) or len(by)<3:
                    counts["source_identity_missing"]+=1;continue
                yield row["venue"],root,by

def telemetry(root, by, live, distance):
    n=len(live); d=int(distance)
    if d!=distance or n<3:return None
    vals=[]
    for r in live:
        name,code,h=by[r["tab"]]
        ss=h.findall("./Sections/SectionSummary")
        try: ds=[int(x.get("CumulatedDistance","")) for x in ss]
        except ValueError:return None
        if len(ds)<3 or ds!=sorted(set(ds)) or ds[-1]!=d:return None
        rr={}
        for x,v in zip(ds[:-1],ss[:-1]):
            if not 100<=x<=200 and x!=d-800:continue
            rank=v.findtext("Rank","").strip();cl=v.find("IntermediateTime")
            if rank.isdigit() and 1<=int(rank)<=n and cl is not None and positive_clock(cl.get("Time")):rr[x]=int(rank)
        vals.append((name,code,rr))
    if len({v[1] for v in vals})!=n or len({v[0] for v in vals})!=n:return None
    common=set.intersection(*(set(v[2]) for v in vals))
    valid={x for x in common if {v[2][x] for v in vals}==set(range(1,n+1))}
    early=min((x for x in valid if 100<=x<=200),default=None)
    eight=d-800 if d-800 in valid else None
    if early is None and eight is None:return None
    return [(name,code,None if early is None else (ranks[early]-1)/(n-1),
        None if eight is None else (ranks[eight]-1)/(n-1)) for name,code,ranks in vals]

def features(live,hist,ids):
    f=[]; available=[]; front=[]
    for r in live:
        h=hist.get(r["name"],[]) if len(ids.get(r["name"],set()))==1 else []
        x=[]
        for j in (1,2):
            vals=[v[j] for v in h if v[j] is not None][-4:]
            x.append(.5-sum((i+1)*v for i,v in enumerate(vals))/sum(range(1,len(vals)+1)) if len(vals)>=2 else None)
        available.append(any(v is not None for v in x))
        front.append(x[0] if x[0] is not None else x[1])
        f.append([v if v is not None else 0. for v in x])
    count=sum(available); enough=count/len(live)>=.7
    lead=sum(v is not None and v>=.3-1e-12 for v in front)
    pressure=min(1,max(0,lead-1)/3)
    partial=np.array([x+[0 if not enough or v is None else v*pressure,
        0 if not enough or v is None or v<.3-1e-12 else (lead-1)/max(1,count)] for x,v in zip(f,front)])
    return partial if enough else np.zeros_like(partial),partial,count,enough

def build_year(year, files, source_rows, archive,krok,hist,ids):
    result=[];cnt=C(); days=D(set)
    indexed=D(list)
    for r in source_rows:
        if r["day"].startswith(str(year)):indexed[r["day"]].append(r)
    for month in range(1,13):
        key=f"{year}-{month:02d}"
        for day,races in sorted(bf.betfair_month(str(files[key])).items()):
            if not day.startswith(key):raise ValueError("date boundary")
            q=[r for r in races.values() if r["state"]=="QLD"]
            if not q:continue
            index=krok.day(day); counts=C(r["name"] for race in q for r in race["runners"] if r["result"]!="REMOVED")
            candidates=list(source_roots(archive,indexed.get(day,[]),cnt)); proposals=[]
            for race in q:
                if not race.get("distance"):continue
                kr=bf.krok_race(index,race["track"],race["race_no"])
                live,_,bytab=bf.admit(race,kr,cnt)
                if not live:continue
                if len(live)<3 or len(bytab)!=len(live) or len({r["tab"] for r in live})!=len(live) or any(
                    not r["name"] or counts[r["name"]]!=1 or bf.horse_name(bytab.get(r["tab"],{}).get("name"))!=r["name"] for r in live):
                    cnt["exact_roster_reject"]+=1;continue
                a,p,n,enough=features(live,hist,ids)
                odds=np.array([r["back"] for r in live]); m=1/odds;m/=m.sum()
                y=np.array([int(r["result"]=="WINNER") for r in live])
                result.append((day,float(race["distance"]),m,y,odds,a,p))
                cnt["eligible_market_roster"]+=1;days["eligible"].add(day)
                cnt["two_prior_runners"]+=n
                if np.any(a):
                    cnt["locked_informative_races"]+=1;days["locked"].add(day)
                if np.any(p):
                    cnt["partial_informative_races"]+=1;days["partial"].add(day)
                active={r["tab"]:r["name"] for r in live}
                removed={r["tab"]:r["name"] for r in race["runners"] if r["result"]=="REMOVED"}
                hits=[]
                for i,(venue,root,by) in enumerate(candidates):
                    if not venue_match(venue,race["track"]):continue
                    rn=exact_value(root,"RaceNumber")
                    if rn and rn!=race["race_no"]:continue
                    roster={tab:v[0] for tab,v in by.items()}
                    if not all(roster.get(tab)==name for tab,name in active.items()):continue
                    if any(removed.get(tab)!=name for tab,name in roster.items() if tab not in active):continue
                    hits.append((i,root,by))
                if len(hits)==1:
                    i,root,by=hits[0];v=telemetry(root,by,live,race["distance"])
                    if v is not None:proposals.append((i,v))
                elif hits:cnt["nonunique_source_match"]+=1
            source_uses=C(i for i,_ in proposals)
            name_uses=C(name for _,v in proposals for name,*_ in v)
            for i,v in proposals:
                if source_uses[i]!=1:continue
                cnt["matched_prior_telemetry_fields"]+=1;days["prior_telemetry"].add(day)
                for name,code,e,b in v:
                    if name_uses[name]!=1:continue
                    ids[name].add(code)
                    if len(ids[name])==1:hist[name].append((day,e,b))
            # Histories updated only after all predictions on this date.
    return result,{**dict(cnt),**{k+"_dates":len(v) for k,v in days.items()}}

def predict(row,b,col):
    m=row[2]; z=np.log(m)+row[col]@b; z-=z.max();p=np.exp(z);return p/p.sum()

def fit(rows,col):
    train=[r for r in rows if np.any(r[col])]
    if len(train)<10 or len({r[0] for r in train})<5:return None
    def f(b):
        loss=float(b@b);grad=2*b
        for r in train:
            p=predict(r,b,col);y=r[3]
            loss-=float(y@np.log(p));grad+=r[col].T@(p-y)
        return loss,grad
    res=minimize(f,np.zeros(4),jac=True,method="L-BFGS-B",bounds=[(-1,1)]*4)
    if not res.success:raise ValueError("fit failed")
    return res.x

def boot(rows,values):
    days=sorted({r[0] for r in rows}); idx={d:i for i,d in enumerate(days)}
    a=np.zeros((len(days),values.shape[1]));np.add.at(a,[idx[r[0]] for r in rows],values)
    rng=np.random.default_rng(SEED); total=a.sum(0)
    t=np.array([a[rng.integers(0,len(a),len(a))].sum(0) for _ in range(5000)])
    def ratio(i,j):
        if total[j]<=0:return None
        v=t[t[:,j]>0];q=v[:,i]/v[:,j]
        return [round(float(total[i]/total[j]),8),*[round(float(x),8) for x in np.quantile(q,[.025,.975])]]
    return ratio

def score(rows,b,col):
    if not rows:return None
    vals=[]
    for r in rows:
        p=predict(r,b,col);m,y,odds=r[2:5]
        l0=-y@np.log(m);l1=-y@np.log(p);b0=np.sum((m-y)**2);b1=np.sum((p-y)**2)
        line=[l0,l1,b0,b1,l0-l1,b0-b1,1]
        for eligible in (np.ones(len(m),bool),odds>=10):
            for q in (m,p):
                ix=np.flatnonzero(eligible)
                if len(ix):
                    k=ix[np.argmax(q[ix])];line += [y[k],m[k],.95*(odds[k]-1) if y[k] else -1,1]
                else:line += [0,0,0,0]
        vals.append(line)
    vals=np.array(vals);rat=boot(rows,vals)
    out={"races":len(rows),"dates":len({r[0] for r in rows}),"runners":sum(len(r[2]) for r in rows),
         "sparse":len(rows)<30 or len({r[0] for r in rows})<10}
    for i,k in enumerate(("market_LL","pace_LL","market_Brier","pace_Brier","LL_gain","Brier_gain")):out[k]=rat(i,6)
    for i,k in enumerate(("market_all","pace_all","market_10plus","pace_10plus")):
        j=7+4*i;out[k]={"bets":int(vals[:,j+3].sum()),"AE":rat(j,j+1),"ROI":rat(j+2,j+3)}
    return out

def sections(rows,b,col):
    informative=[r for r in rows if np.any(r[col])]
    groups={"all":rows,"informative":informative}
    for lower,upper,label in ((0,1200,"<=1200"),(1200,1600,"1201-1600"),(1600,2000,"1601-2000"),(2000,10000,">2000")):
        groups["distance_"+label]=[r for r in informative if lower<r[1]<=upper]
    for lo,hi,label in ((3,7,"3-7"),(8,11,"8-11"),(12,50,"12+")):
        groups["field_"+label]=[r for r in informative if lo<=len(r[2])<=hi]
    return {k:score(v,b,col) for k,v in groups.items()}

def main():
    a=argparse.ArgumentParser();a.add_argument("--rq",type=Path,required=True);a.add_argument("--bf",type=Path,required=True);a.add_argument("--krok",required=True);a.add_argument("--manifest",type=Path,required=True);a=a.parse_args()
    manifest=json.loads(a.manifest.read_text())
    if manifest["pin"]!="aae370ded1e15d5339a3c33b6d5fcb2b9fd947fd":raise ValueError("pin")
    rows=[r for r in manifest["files"] if r["kind"]=="zip"]
    if len(rows)!=283 or any(not re.fullmatch(r"202[23]-\d{2}-\d{2}",r["day"]) for r in rows):raise ValueError("manifest zone")
    files={}
    for p in a.bf.glob("ANZ_Thoroughbreds_*.csv.gz"):
        z=re.search(r"(202[23])[-_]?(0[1-9]|1[0-2])",p.name)
        if not z or "-".join(z.groups()) in files:raise ValueError("month")
        files["-".join(z.groups())]=p
    if set(files)!={f"{y}-{m:02d}" for y in (2022,2023) for m in range(1,13)}:raise ValueError("month coverage")
    from operations.recovery_check import decryptor
    decrypt,cleanup=decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        krok=bf.Krok(a.krok,decrypt);hist=D(list);ids=D(set)
        develop,dev=build_year(2022,files,rows,a.rq,krok,hist,ids)
        fit_= {k:fit(develop,col) for k,col in (("locked",5),("partial",6))}
        print(json.dumps({"development":dev,"coefficients":{k:None if v is None else v.tolist() for k,v in fit_.items()},"validation_not_yet_read":True},sort_keys=True),flush=True)
        valid,va=build_year(2023,files,rows,a.rq,krok,hist,ids)
        out={"validation":va,"v6":"BLOCKED_NO_EXACT_INPUTS","horizon":"scheduled_off_proxy","attribution":"Data provided by Krok Odds; source: Racing Queensland","metrics":{}}
        for k,col in (("locked",5),("partial",6)):
            out["metrics"][k]=None if fit_[k] is None else sections(valid,fit_[k],col)
        print(json.dumps(out,sort_keys=True),flush=True)
    finally:cleanup()
if __name__=="__main__":main()
