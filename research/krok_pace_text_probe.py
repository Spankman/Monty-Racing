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
def text_values(r):
    obj=next((v for k,v in r.items() if norm(k)=='inrunning'),None)
    if not isinstance(obj,dict):return []
    return [(k,v) for k,v in obj.items() if isinstance(v,str) and v.strip()]
def rank_sequence(s):
    s=s.strip()
    if len(s)>180:return None
    if s.startswith('[') and s.endswith(']'):s=s[1:-1].strip()
    if s.startswith('(') and s.endswith(')'):s=s[1:-1].strip()
    atom=r'\d{1,2}(?:st|nd|rd|th)?'
    if not re.fullmatch(atom+r'(?:\s*[-,/;|>]\s*'+atom+r'|\s+'+atom+r')*',s,re.I):return None
    vals=[int(v) for v in re.findall(r'\d{1,2}',s)]
    return vals if vals and len(vals)<=16 and all(1<=n<=40 for n in vals) else None
def labelled(s):
    """Only explicit rank/marker pairs; reject unparsed prose and elapsed time."""
    atom=r'(\d{1,2})(?:st|nd|rd|th)?'
    marker=r'(400|800)\s*m?'
    patterns=[marker+r'(?:\s*[:=@]\s*|\s+)'+atom,atom+r'\s*(?:@|at)\s*'+marker]
    out=[]
    for i,pat in enumerate(patterns):
        matches=list(re.finditer(pat,s,re.I))
        if not matches:continue
        leftover=re.sub(pat,'',s,flags=re.I)
        if not re.fullmatch(r'[\s,;/|()-]*',leftover):continue
        pairs=[(int(m[1]),int(m[2])) if i==0 else (int(m[2]),int(m[1])) for m in matches]
        if all(1<=rank<=40 for _,rank in pairs):out+=pairs
    return out
def shape(x,c,path='root',depth=0):
    """Only schema-key frequencies and structural string classes; never emit values."""
    if not isinstance(x,dict):return
    for k,v in x.items():
        if not isinstance(v,str):continue
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,39}',str(k)):c['schema_key:'+str(k)]+=1
        else:c['non_identifier_key']+=1
        c['string_records']+=1
        seq=rank_sequence(v);pairs=labelled(v) if len(v)<=180 else []
        if seq:
            c['sequence_len_'+str(len(seq))]+=1
        elif pairs:c['explicit_marker_pairs']+=1
        elif not v.strip():c['empty']+=1
        elif re.search(r'\d',v):c['other_with_digit']+=1
        else:c['other_no_digit']+=1
def candidates(r,d):
    out=defaultdict(set)
    for _,v in text_values(r):
        seq=rank_sequence(v)
        if seq:
            for i in range(min(4,len(seq))):
                for m in (400,800):
                    out[('text_first_'+str(i+1),m)].add(seq[i])
                    out[('text_last_'+str(i+1),m)].add(seq[-1-i])
        for m,rank in labelled(v):
            out[('label_remaining',m)].add(rank)
            if d-m in (400,800):out[('label_travelled',d-m)].add(rank)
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
    keys=set().union(*(set(x) for x in fields));out={}
    n=len(live)
    for k in keys:
        vals=tuple(x.get(k,0) for x in fields)
        known=[v for v in vals if v]
        if len(known)/n>=.7 and len(set(known))==len(known) and all(1<=v<=n for v in known):
            out[k]=vals
    return out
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
                            known=sum(bool(v) for v in ranks); full=known==len(live)
                            s['candidate_fields']+=1;s['known_runners']+=known;days[k+'candidate'].add(day)
                            if full:s['complete_fields']+=1;days[k+'fields'].add(day)
                            if m in ref:
                                s['reference_fields']+=1;s['reference_runners']+=known;days[k+'ref'].add(day)
                                s['reference_agree_runners']+=sum(a!=0 and a==b for a,b in zip(ranks,ref[m]))
                                if full:
                                    s['reference_complete_fields']+=1;days[k+'fullref'].add(day)
                                    s['reference_exact_fields']+=int(ranks==ref[m])
                            updates.append((k,identity,ranks))
                        for k,h in hist.items():
                            n=sum(bool(hid) and len(ids[name])==1 and len(h.get((name,hid),[]))>=2 for name,hid in identity)
                            if n:stats[k]['prior_informative_fields']+=1;stats[k]['prior_runners']+=n;days[k+'prior'].add(day)
                            if n/len(live)>=.7:stats[k]['locked_fields']+=1;days[k+'locked'].add(day)
                    for k,identity,ranks in updates:
                        for (name,hid),rank in zip(identity,ranks):
                            if rank and hid and len(ids[name])==1:
                                h=hist[k][(name,hid)];h.append((day,rank));h[:]=h[-4:]
            out={k:dict(v,candidate_dates=len(days[k+'candidate']),complete_dates=len(days[k+'fields']),reference_dates=len(days[k+'ref']),reference_complete_dates=len(days[k+'fullref']),
                        prior_dates=len(days[k+'prior']),locked_dates=len(days[k+'locked'])) for k,v in sorted(stats.items())}
            print(json.dumps(dict(status='PACE_TEXT_COVERAGE',year=year,counts=dict(c),states=dict(states),
                                  dates={k:len(v) for k,v in days.items() if k in {'exact_au','au_inrunning'}},
                                  candidates=out),sort_keys=True),flush=True)
        print(json.dumps(dict(status='PACE_TEXT_SEMANTICS',native={k:dict(v) for k,v in krok.native.items()},
                              shapes={k:{key:n for key,n in v.items() if not key.startswith('schema_key:') or n>=1000} for k,v in krok.shapes.items()},no_fit=True,scope='2022-2023 only'),sort_keys=True),flush=True)
    finally:cleanup()

def selftest():
    assert rank_sequence('3rd-2nd-5th')==[3,2,5]
    assert rank_sequence('3 2 5')==[3,2,5]
    assert rank_sequence('00:24.5') is None
    assert rank_sequence('5.2, 4.0') is None
    assert rank_sequence('settled 5th then 3rd') is None
    assert labelled('800m: 3, 400m: 2')==[(800,3),(400,2)]
    assert candidates({'in_running':{'history':'3-2-5'}},1400)[('text_last_2',800)]==2
    assert not candidates({'sectional800':42.3},1400)
    c=Counter();shape({'shape_field':'3-2-4'},c);assert c['sequence_len_3']==1 and '3-2-4' not in str(c)
    print('synthetic positional text, clock rejection and no-value logging checks passed')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--selftest',action='store_true')
    for p in ('krok','bf','rq','manifest'):a.add_argument('--'+p,type=Path)
    args=a.parse_args()
    if args.selftest:selftest()
    else:run(args)
