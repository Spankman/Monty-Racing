"""Aggregate-only native pace semantics and AU roster gate; no model fitting."""
import argparse, datetime as dt, json, os, re, math
from pathlib import Path
from collections import Counter, defaultdict
from research import form_blend_dataset as bf
from research.pace_win_proxy import source_roots, venue_match
from research.pace_position_pilot import positive_clock
from research.pace_roster_probe import exact_value

RANK={'position','rank','pos','place','placing','runningposition','settlingposition','inrunningposition','order'}
REMAIN={'distancetogo','distanceremaining','remainingdistance','distancefromfinish','metrestogo','metrestofinish','distancetofinish'}
TRAVEL={'distancecovered','cumulateddistance','cumulativedistance','distancefromstart','metrescovered','travelleddistance'}
GENERIC={'distance','distancem','marker','metres','meters','label','name','section','splitdistance','distancepoint','point','distanceinmetres'}
SAFE=RANK|REMAIN|TRAVEL|GENERIC|{'splits','split','sectionals','sectional','time','elapsedtime','cumulativetime','intermediatetime','sectionaltime','speed','data','items','positions','inrunning','lengths','margin','barrier','sectional400','sectional800','position800','position800m','position400','position400m','rank800','rank800m','rank400','rank400m','distance','label','status','value','duration','splitnumber','splitposition','splitrank','splitname','splitid','splitdistance','splittime','timing'}
def norm(s):return re.sub(r'[^a-z0-9]','',str(s).lower())
def pop(x):return x is not None and x!='' and x!=[] and x!={}
def number(v):
    if isinstance(v,bool):return None
    try:
        z=float(v)
        return z if math.isfinite(z) else None
    except (TypeError,ValueError):return None
def marker(v):
    if isinstance(v,bool):return None
    z=number(v)
    if z is None and isinstance(v,str):
        m=re.fullmatch(r'\s*(\d{2,4})\s*m(?:etres|eters)?\s*',v,re.I)
        z=float(m[1]) if m else None
    return int(z) if z is not None and z==int(z) and 0<z<=5000 else None
def typ(x):return 'null' if x is None else 'dict' if isinstance(x,dict) else 'list' if isinstance(x,list) else 'bool' if isinstance(x,bool) else 'number' if isinstance(x,(int,float)) else 'str' if isinstance(x,str) else 'other'
def shape(x,c,path='root',depth=0):
    if depth>5:return
    c[path+':'+typ(x)]+=1
    if isinstance(x,list):
        for v in x[:100]:shape(v,c,path+'.[]',depth+1)
    elif isinstance(x,dict):
        for k,v in x.items():
            nk=norm(k); label=nk if nk in SAFE else ('distance_marker' if marker(k) is not None else 'other_key')
            shape(v,c,path+'.'+label,depth+1)

def candidates(r,d):
    """Values are potential position ranks, direction never inferred from a time field."""
    out=defaultdict(set)
    def put(mode,dist,x):
        z=number(x)
        if dist in (400,800) and z is not None and z==int(z) and z>=1:
            out[(mode,dist)].add(int(z))
    def add(mode,m,x):
        if m is None:return
        if mode=='explicit_remaining':put(mode,m,x)
        elif mode=='explicit_travelled':put(mode,d-m,x)
        else:
            put(mode+'_remaining',m,x);put(mode+'_travelled',d-m,x)
    def walk(v,depth=0):
        if depth>6:return
        if isinstance(v,list):
            for x in v[:100]:walk(x,depth+1)
        elif isinstance(v,dict):
            ranks=[x for k,x in v.items() if norm(k) in RANK or norm(k) in {'splitposition','splitrank'}]
            for k,x in v.items():
                nk=norm(k)
                for rank in ranks:
                    if nk in REMAIN:add('explicit_remaining',marker(x),rank)
                    elif nk in TRAVEL:add('explicit_travelled',marker(x),rank)
                    elif nk in GENERIC:add('named_marker_rank',marker(x),rank)
                m=marker(k)
                if m is not None:
                    if isinstance(x,dict):
                        for rk,rv in x.items():
                            if norm(rk) in RANK:add('keyed_marker_rank',m,rv)
                    elif not isinstance(x,list):add('keyed_marker_scalar',m,x)
                direct=re.fullmatch(r'(?:position|rank|pos|runningposition)(400|800)m?',nk)
                if direct:add('direct_named_rank',int(direct[1]),x)
                if isinstance(x,(dict,list)):walk(x,depth+1)
    for k,v in r.items():
        if norm(k) in {'inrunning','positions','runningpositions','sectionals','sectional','settlingpositions'}:walk(v)
        m=re.fullmatch(r'(?:position|rank|pos|runningposition)(400|800)m?',norm(k))
        if m:add('direct_named_rank',int(m[1]),v)
    return {k:next(iter(v)) for k,v in out.items() if len(v)==1}

class AuditedKrok(bf.Krok):
    def __init__(self,root,decrypt):
        super().__init__(str(root),decrypt);self.audited=set();self.native=defaultdict(Counter);self.shapes=defaultdict(Counter)
    def folder(self,day):
        rows=super().folder(day)
        if day not in self.audited and day[:4] in ('2022','2023'):
            self.audited.add(day);c=self.native[day[:4]]
            for race in rows:
                for rr in race.get('runners') or []:
                    value=next((v for k,v in rr.items() if norm(k)=='inrunning'),None)
                    if pop(value):c['inrunning']+=1;shape(value,self.shapes[day[:4]])
                    if number(next((v for k,v in rr.items() if norm(k)=='sectional400'),None)) is not None:c['numeric_sectional400']+=1
                    if number(next((v for k,v in rr.items() if norm(k)=='sectional800'),None)) is not None:c['numeric_sectional800']+=1
        return rows

def roster(race,kr,c):
    live,country,by=bf.admit(race,kr,c)
    if live is None:return None
    actual=[r for r in kr.get('runners') or [] if not r.get('is_scratched')]
    tabs=[str(r.get('tab_number')) for r in actual]
    if len(live)<3 or len(actual)!=len(live) or len(set(tabs))!=len(tabs) or len({r['tab'] for r in live})!=len(live) or len({r['name'] for r in live})!=len(live):return None
    if any(not r['name'] or bf.horse_name(by.get(r['tab'],{}).get('name'))!=r['name'] for r in live):return None
    return live,by

def full_candidates(live,by,d):
    fields=[candidates(by[r['tab']],d) for r in live]
    common=set.intersection(*(set(x) for x in fields))
    return {k:tuple(x[k] for x in fields) for k in common if {x[k] for x in fields}==set(range(1,len(live)+1))}
def reference(race,live,roots,d):
    active={r['tab']:r['name'] for r in live}
    removed={r['tab']:r['name'] for r in race['runners'] if r['result']=='REMOVED'}
    hits=[]
    for venue,root,by in roots:
        if not venue_match(venue,race['track']):continue
        rn=exact_value(root,'RaceNumber')
        if rn and rn!=race['race_no']:continue
        names={tab:v[0] for tab,v in by.items()}
        if all(names.get(tab)==name for tab,name in active.items()) and all(tab in active or removed.get(tab)==name for tab,name in names.items()):hits.append(by)
    if len(hits)!=1:return {}
    by=hits[0];out={}
    for m in (400,800):
        vals=[]
        for r in live:
            ss=by[r['tab']][2].findall('./Sections/SectionSummary')
            try:pts=[int(s.get('CumulatedDistance','')) for s in ss]
            except ValueError:break
            if not pts or pts[-1]!=d or pts!=sorted(set(pts)) or d-m not in pts:break
            s=ss[pts.index(d-m)];rank=s.findtext('Rank','').strip();clock=s.find('IntermediateTime')
            if not rank.isdigit() or clock is None or not positive_clock(clock.get('Time')):break
            vals.append(int(rank))
        if len(vals)==len(live) and set(vals)==set(range(1,len(live)+1)):out[m]=tuple(vals)
    return out

def run(args):
    manifest=json.loads(args.manifest.read_text())
    if manifest['pin']!='aae370ded1e15d5339a3c33b6d5fcb2b9fd947fd':raise ValueError('pin')
    indexed=defaultdict(list)
    for x in manifest['files']:
        if x['kind']=='zip':
            if not re.fullmatch(r'202[23]-\d\d-\d\d',x['day']):raise ValueError('scope')
            indexed[x['day']].append(x)
    if sum(map(len,indexed.values()))!=283:raise ValueError('RQ coverage')
    months={}
    for p in args.bf.glob('ANZ_Thoroughbreds_*.csv.gz'):
        m=re.search(r'(202[23])[-_]?(0[1-9]|1[0-2])',p.name)
        if not m or '-'.join(m.groups()) in months:raise ValueError('month')
        months['-'.join(m.groups())]=p
    if len(months)!=24:raise ValueError('month coverage')
    from operations.recovery_check import decryptor
    decrypt,cleanup=decryptor(os.environ['MONTY_RECOVERY_KEY'],os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        krok=AuditedKrok(args.krok,decrypt);hist=defaultdict(lambda:defaultdict(list));ids=defaultdict(set)
        for year in (2022,2023):
            c=Counter();stats=defaultdict(Counter);days=defaultdict(set);states=Counter()
            for month in range(1,13):
                key=f'{year}-{month:02d}';rr=bf.betfair_month(str(months[key]))
                dt0=dt.date(year,month,1)
                while dt0.month==month:
                    day=dt0.isoformat();dt0+=dt.timedelta(days=1)
                    index=krok.day(day)
                    races=[r for r in rr.get(day,{}).values() if r['state'] in bf.AU]
                    counts=Counter(r['name'] for race in races for r in race['runners'] if r['result']!='REMOVED')
                    roots=list(source_roots(args.rq,indexed.get(day,[]),c))
                    updates=[]
                    for race in races:
                        kr=bf.krok_race(index,race['track'],race['race_no'])
                        pair=roster(race,kr,c)
                        if not pair:continue
                        live,by=pair;dist=number(race.get('distance'))
                        if not dist or int(dist)!=dist:continue
                        d=int(dist);c['exact_au_roster']+=1;states[race['state']]+=1;days['exact_au'].add(day)
                        if any(pop(next((v for k,v in by[r['tab']].items() if norm(k)=='inrunning'),None)) for r in live):c['au_roster_any_inrunning']+=1;days['au_inrunning'].add(day)
                        if all(pop(next((v for k,v in by[r['tab']].items() if norm(k)=='inrunning'),None)) for r in live):c['au_roster_all_inrunning']+=1
                        if any(counts[r['name']]!=1 for r in live):c['ambiguous_daily_horse']+=1;continue
                        identity=[(r['name'],str(by[r['tab']].get('horse_id') or '')) for r in live]
                        for name,hid in identity:
                            if hid:ids[name].add(hid)
                        fields=full_candidates(live,by,d)
                        ref=reference(race,live,roots,d) if roots else {}
                        for m in ref:c[f'RQ_reference_{m}']+=1
                        for (mode,m),ranks in fields.items():
                            k=mode+':'+str(m);s=stats[k]
                            s['complete_fields']+=1;s['runners']+=len(live);days[k+'fields'].add(day)
                            if m in ref:
                                s['reference_fields']+=1;s['reference_runners']+=len(live);days[k+'ref'].add(day)
                                s['reference_exact_fields']+=int(ranks==ref[m])
                                s['reference_agree_runners']+=sum(a==b for a,b in zip(ranks,ref[m]))
                            updates.append((k,identity,ranks))
                        for k,h in hist.items():
                            n=sum(bool(hid) and len(ids[name])==1 and len(h.get((name,hid),[]))>=2 for name,hid in identity)
                            if n:stats[k]['prior_informative_fields']+=1;stats[k]['prior_runners']+=n;days[k+'prior'].add(day)
                            if n/len(live)>=.7:stats[k]['locked_fields']+=1;days[k+'locked'].add(day)
                    for k,identity,ranks in updates:
                        for (name,hid),rank in zip(identity,ranks):
                            if hid and len(ids[name])==1:
                                h=hist[k][(name,hid)];h.append((day,rank));h[:]=h[-4:]
            out={k:dict(v,complete_dates=len(days[k+'fields']),reference_dates=len(days[k+'ref']),
                        prior_dates=len(days[k+'prior']),locked_dates=len(days[k+'locked'])) for k,v in sorted(stats.items())}
            print(json.dumps(dict(status='PACE_COVERAGE',year=year,counts=dict(c),states=dict(states),
                                  dates={k:len(v) for k,v in days.items() if k in {'exact_au','au_inrunning'}},
                                  candidates=out),sort_keys=True),flush=True)
        print(json.dumps(dict(status='NATIVE_SEMANTICS',native={k:dict(v) for k,v in krok.native.items()},
                              shapes={k:dict(v) for k,v in krok.shapes.items()},no_fit=True,scope='2022-2023 only'),sort_keys=True),flush=True)
    finally:cleanup()

def selftest():
    r={'in_running':{'splits':[{'distance_remaining':800,'position':2},{'distance':600,'rank':3}]}}
    assert candidates(r,1400)[('explicit_remaining',800)]==2
    assert candidates(r,1400)[('named_marker_rank_travelled',800)]==3
    assert not candidates({'sectional800':42.3},1400)
    assert ('keyed_marker_scalar_remaining',800) in candidates({'in_running':{'800':2}},1400)
    c=Counter();shape({'secret-horse-id':{'position':3}},c);assert all('secret' not in k for k in c)
    print('synthetic semantic, time rejection and aggregate privacy checks passed')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--selftest',action='store_true')
    for p in ('krok','bf','rq','manifest'):a.add_argument('--'+p,type=Path)
    args=a.parse_args()
    if args.selftest:selftest()
    else:run(args)
