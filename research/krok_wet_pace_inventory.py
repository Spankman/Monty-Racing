"""Native Krok metadata inventory only; no race outcomes or raw values emitted."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

FIRST, LAST = date(2015,1,1), date(2023,12,31)
TB = {'t','thoroughbred','gallops','r','horse'}
AU = {'au','aus','australia'}
ENDPOINTS = ('results','meetings')
FORMATS = ('.json.gz.cms','.json.gz','.json')
# Static whitelist: no arbitrary source keys, names, IDs or values in logs.
GROUPS = {
 'going': 'going goingrating trackcondition trackrating trackconditionrating trackconditioncode trackconditionname trackconditiondescription trackstate ground groundcondition groundrating condition conditionrating surface goingdescription trackstatus',
 'going_clock': 'goingupdatedat goingtime goingtimestamp trackconditionupdatedat trackratingupdatedat trackconditiontime trackratingtime ratingupdatedat conditionupdatedat conditionsupdatedat trackconditiontimestamp trackratingtimestamp trackconditionchangedat trackratingchangedat trackconditioneffectiveat trackratingeffectiveat trackconditionsetat trackratingsetat goingsetat trackconditionsettime trackratingsettime trackconditionasof trackratingasof',
 'pace_position': 'settlingposition settledposition settleposition settled settling earlyposition earlyrank position800m position400m position600m position200m pos800m pos400m pos800 pos400 position800 position400 positionat800m positionat400m inrunning inrunningposition inrunningpositions runningposition runningpositions runningrank positions settlingpositions earlyspeed earlypace earlyspeedrank leader leadercount pace pacepressure speedmap speedmaps sectionalpositions sectionalspos rank800m rank400m rank800 rank400',
 'sectional': 'sectional sectionals sectionaldata sectionaltimes sectionalrank sectionaltime sectional800m sectional400m sectional800 sectional400 last600m last400m last800m last600 last400 last800 time800m time400m time600m time200m time800 time400 time600 time200 split splits splittimes speed earlyspeed racetime racetimes timeat800m timeat400m',
 'finish': 'finishposition finishingposition position placing finish rank resultposition finalposition',
 'margin': 'margin beatenmargin winningmargin beatenlengths lengthsmargin marginlengths',
 'sp': 'sp startingprice startingodds finalodds bsp betfairsp',
 'distance': 'distance dist distancem racelength racedistance racedistancem',
 'field_size': 'fieldsize starters runnercount numberofrunners numberofstarters fieldcount runnerscount actualstarters',
 'identity': 'id raceid runnerid horseid horse name horsename number tabnumber tab race_no raceno racenumber track venue venueid trackid jockey jockeyid trainer trainerid sire sireid sire_name sirename dam damsire pedigree breeder country state racetype type racestatus status is_scratched isscratched scratched localdate date',
 'race_clock': 'starttime scheduledstart advertisedstart racetime actualoff actualstart actualofftime resulttime updatedat timestamp racestarttime startdatetime',
}
GROUPS = {k:{re.sub(r'[^a-z0-9]','',x) for x in vals.split()} for k,vals in GROUPS.items()}
CONTAINERS = {'track','conditions','trackinfo','trackconditions','raceconditions','going','condition','rating','raceinfo','sectional','sectionals','sectionaldata','splits','split','positions','inrunning','inrunningpositions','runningpositions','settlingpositions','timing','result','horse','pedigree','sire','trainer','jockey','speedmap','speedmaps','formdata','statistics'}

def norm(k):
    return re.sub(r'[^a-z0-9]', '', str(k).lower())

def available(v):
    return v is not None and (not isinstance(v,(str,list,dict)) or bool(v.strip() if isinstance(v,str) else v)) and not (isinstance(v,str) and v.strip().lower() in {'n/a','na','null','none','unknown','-','not available'})

def rating(v):
    # Categories only, not inferred exact grade. Numeric candidate must be explicit.
    if isinstance(v,bool): return None
    if isinstance(v,(int,float)) and math.isfinite(v) and int(v)==v and 1<=v<=10: return ('number',int(v))
    if isinstance(v,str):
        s=v.strip().lower()
        m=re.fullmatch(r'(firm|good|soft|heavy)\s*[\(\-]?\s*(10|[1-9])\s*\)?',s)
        if m:
            n=int(m.group(2))
            valid={'firm':(1,2),'good':(3,4),'soft':(5,6,7),'heavy':(8,9,10)}
            return ('number',n) if n in valid[m.group(1)] else None
        if re.fullmatch(r'10|[1-9]',s): return ('number',int(s))
        if s in {'firm','good','soft','heavy','synthetic','polytrack'}: return ('class',s)
    return None

def fields(obj):
    """One feature occurrence per object/path, irrespective of nested list lengths."""
    out = defaultdict(list)
    def walk(x, prefix=(), depth=0):
        if depth>4 or not isinstance(x,dict): return
        for raw,value in x.items():
            k=norm(raw)
            # Never traverse runner/race lists here; separately counted.
            if k in {'runners','races','meetings','form','runs','history','data'}: continue
            path=prefix+(k,)
            for group, keys in GROUPS.items():
                if k in keys or (group=='pace_position' and k in {'200','400','600','800','1000','200m','400m','600m','800m','1000m'} and any(p in {'positions','inrunning','inrunningpositions','runningpositions','settlingpositions'} for p in prefix)) or (group=='sectional' and k in {'200','400','600','800','1000','200m','400m','600m','800m','1000m'} and any(p in {'sectional','sectionals','sectionaldata','split','splits'} for p in prefix)) or (group=='going' and k=='rating' and any(p in {'track','trackinfo','conditions','trackconditions','raceconditions','going','condition'} for p in prefix)):
                    # finish "position" under sectionals/positions is a pace candidate, not finish
                    g='pace_position' if group=='finish' and any(p in {'sectional','sectionals','positions','inrunning','runningpositions','splits'} for p in prefix) else group
                    out[g+'.'+'.'.join(path)].append(value)
            if k in CONTAINERS:
                if isinstance(value,dict): walk(value,path,depth+1)
                elif isinstance(value,list):
                    for v in value:
                        if isinstance(v,dict): walk(v,path,depth+1)
    walk(obj)
    return out

def numeric_candidate(v):
    if isinstance(v,bool):return False
    if isinstance(v,(int,float)): return v==v and abs(v)<1e20
    if isinstance(v,str): return bool(re.fullmatch(r'[+-]?\d+(?:\.\d+)?',v.strip()))
    return False

def count_obj(obj, bucket, label):
    bucket['objects'][label]+=1
    seen=fields(obj); exacts=set()
    for key, values in seen.items():
        g=key.split('.')[0]
        p=bucket['fields'][label][key]
        p['present']+=1
        if any(available(v) for v in values): p['populated']+=1
        if any(numeric_candidate(v) for v in values): p['numeric_candidate']+=1
        if g=='going':
            ratings=[r for v in values if (r:=rating(v)) is not None]
            if ratings:p['rating_or_class_candidate']+=1
            numbers={r[1] for r in ratings if r[0]=='number'}
            if numbers:p['exact_number_candidate']+=1
            exacts.update(numbers)
    for group in GROUPS:
        items=[(k,vs) for k,vs in seen.items() if k.startswith(group+'.')]
        if any(any(available(v) for v in vs) for _,vs in items):
            bucket['populated_groups'][label][group]+=1
    return exacts

def newbucket():
    return dict(objects=Counter(),files=Counter(),fields=defaultdict(lambda:defaultdict(Counter)),
                populated_groups=defaultdict(Counter),dates=set(),race_dates=set(),rated_dates=set(),
                numeric_rated_dates=set(),pace_dates=set(),meeting_day_ratings=defaultdict(set))

def parse_day(s):
    if not isinstance(s,str):return None
    try:return date.fromisoformat(s[:10])
    except ValueError:return None

def scope_day(obj,inherited,folder,strict=False):
    ds=[parse_day(obj.get(k)) for k in ('local_date','date','race_date','meeting_date')]
    actual=next((x for x in ds if x is not None),None) or inherited
    if actual is not None:
        return actual if FIRST<=actual<=LAST else None
    if strict or folder==LAST:return None
    return folder

def geo(obj, parent=None):
    c=str(obj.get('country') or (parent or {}).get('country') or '').strip().lower()
    return 'au' if c in AU else ('unknown' if not c else 'other')

def tb(obj,parent=None):
    x=str(obj.get('race_type') or obj.get('type') or (parent or {}).get('race_type') or (parent or {}).get('type') or '').strip().lower()
    return 'tb' if x in TB else ('unknown' if not x else 'other')

def raw_payload(path,decrypt):
    raw=path.read_bytes()
    if path.name.endswith('.cms'): raw=decrypt(raw)
    if '.gz' in path.name: raw=gzip.decompress(raw)
    return raw

def hashes(folder, endpoint):
    out=set()
    for p in sorted(folder.glob('manifest-*.json')):
        try: doc=json.loads(p.read_bytes())
        except (OSError,ValueError):continue
        if doc.get('schema')!='monty.krok-research-manifest.v1' or doc.get('date')!=folder.name:continue
        for item in doc.get('items') or []:
            if item.get('name')==endpoint and re.fullmatch(r'[a-fA-F0-9]{64}',str(item.get('sha256',''))):
                out.add(item['sha256'].lower())
    return out

def audit_doc(doc, ep, folder_day, b):
    data=doc.get('data') if isinstance(doc,dict) else None
    if not isinstance(data,list):
        b['files']['unexpected_data_schema']+=1
        return
    seen=set()
    def race(r,parent=None,inherited=None):
        if not isinstance(r,dict):return
        when=scope_day(r,inherited,folder_day)
        if when is None:
            b['objects']['out_of_scope_or_unknown_boundary_race']+=1
            return
        typ=tb(r,parent); country=geo(r,parent)
        b['objects']['race_type_'+typ+'_geo_'+country]+=1
        if typ=='other' or country=='other':return
        rid=r.get('id') or r.get('race_id')
        if rid is not None:
            if str(rid) in seen:
                b['objects']['duplicate_race_id_in_file']+=1;return
            seen.add(str(rid))
        label='race_'+country+('_unknown_type' if typ=='unknown' else '')
        b['race_dates'].add(when.isoformat())
        ratings=count_obj(r,b,label)
        if ratings:
            b['numeric_rated_dates'].add(when.isoformat())
            meeting=str((parent or {}).get('id') or (parent or {}).get('venue') or r.get('track') or r.get('venue') or '')
            if meeting:b['meeting_day_ratings'][(when.isoformat(),meeting)].update(ratings)
        f=fields(r)
        if any(k.startswith('going.') and any(rating(v) for v in vs) for k,vs in f.items()):
            b['rated_dates'].add(when.isoformat())
        runners=r.get('runners')
        if isinstance(runners,list) and runners:
            b['objects'][label+'_nonempty_runner_list']+=1
            for rr in runners:
                if not isinstance(rr,dict):continue
                count_obj(rr,b,'runner_'+country+('_unknown_type' if typ=='unknown' else ''))
                if any(k.startswith('pace_position.') and any(available(v) for v in vs) for k,vs in fields(rr).items()):
                    b['pace_dates'].add(when.isoformat())
    for item in data:
        if not isinstance(item,dict):continue
        if ep=='meetings':
            when=scope_day(item,None,folder_day)
            if when is None:
                b['objects']['out_of_scope_or_unknown_boundary_meeting']+=1
                continue
            typ,country=tb(item),geo(item)
            b['objects']['meeting_type_'+typ+'_geo_'+country]+=1
            if typ not in ('tb','unknown') or country=='other':continue
            count_obj(item,b,'meeting_'+country)
            rr=item.get('races')
            if isinstance(rr,list):
                for r in rr:race(r,item,when)
            else:b['objects']['meeting_missing_race_list']+=1
        else:
            race(item)

def finalize(b):
    m=b.pop('meeting_day_ratings')
    b['objects']['meeting_days_with_numeric_race_rating']=len(m)
    b['objects']['meeting_days_with_multiple_numeric_rating_candidates']=sum(len(v)>1 for v in m.values())
    for k in ('dates','race_dates','rated_dates','numeric_rated_dates','pace_dates'):
        b[k]=len(b[k])
    return b

def inventory(root,decrypt):
    bins={}
    for y in range(FIRST.year,LAST.year+1):
        year=str(y)
        for ep in ENDPOINTS:
            bins[(year,ep)]=newbucket()
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():continue
        d=parse_day(folder.name)
        if d is None or d.isoformat()!=folder.name or not FIRST<=d<=LAST:
            raise ValueError('unexpected folder outside approved scope')
        for ep in ENDPOINTS:
            b=bins[(str(d.year),ep)]
            options=[folder/(ep+ext) for ext in FORMATS if (folder/(ep+ext)).is_file()]
            b['files']['folders_seen']+=1
            if not options:
                b['files']['missing_endpoint']+=1;continue
            b['dates'].add(folder.name)
            b['files']['multiple_formats']+=int(len(options)>1)
            p=options[0]
            b['files']['cms' if p.name.endswith('.cms') else 'retained_legacy']+=1
            try:
                raw=raw_payload(p,decrypt)
                expected=hashes(folder,ep)
                if expected:
                    if hashlib.sha256(raw).hexdigest() not in expected:
                        b['files']['hash_mismatch_excluded']+=1;continue
                    b['files']['manifest_hash_verified']+=1
                else:b['files']['no_matching_manifest_digest']+=1
                doc=json.loads(raw)
                b['files']['parsed']+=1
                audit_doc(doc,ep,d,b)
            except (ValueError,OSError,TypeError,OverflowError,EOFError):
                b['files']['unreadable_or_invalid']+=1
            finally:
                # raw and parsed payload never written; delete in-memory references per file.
                raw=None;doc=None
    for (y,ep),b in sorted(bins.items()):
        print(json.dumps(dict(status='KROK_SCHEMA_ONLY',year=y,endpoint=ep,**finalize(b)),sort_keys=True),flush=True)
    print(json.dumps(dict(status='INVENTORY_COMPLETE',scope='2015-2023 only',outcome_metrics=False,
                          paid_calls=0,attribution='Data provided by Krok Odds')),flush=True)

def selftest():
    b=newbucket();d=date(2022,1,1)
    audit_doc({'data':[{'id':'x','race_type':'T','country':'AU','date':'2022-01-01','going':'Soft 6','distance':1400,
                       'runners':[{'finish_position':2,'margin':1.3,'sp':5,'sectionals':[{'position':3,'time400m':24}],'sire':'X'}]},
                      {'id':'y','race_type':'T','country':'AU','date':'2024-01-01','going':'Heavy 9'}]},'results',d,b)
    assert b['objects']['race_au']==1 and b['objects']['runner_au']==1
    assert b['objects']['out_of_scope_or_unknown_boundary_race']==1
    assert b['fields']['race_au']['going.going']['exact_number_candidate']==1
    assert b['fields']['runner_au']['pace_position.sectionals.position']['populated']==1
    assert b['fields']['runner_au']['finish.finishposition']['present']==1
    assert rating('Soft')==('class','soft') and rating('Heavy 4') is None
    assert scope_day({},None,LAST) is None
    b=newbucket()
    audit_doc({'data':[{'country':'AU','type':'T','date':'2023-01-01','races':[{'id':'a','track_condition':'GOOD (4)'},{'id':'b','track_condition':'Soft5'}]}]},'meetings',date(2023,1,1),b)
    assert b['objects']['race_au']==2 and b['fields']['race_au']['going.trackcondition']['populated']==2
    print('synthetic schema and sealed-boundary checks passed')

def main():
    p=argparse.ArgumentParser();p.add_argument('--krok',type=Path);p.add_argument('--selftest',action='store_true')
    args=p.parse_args()
    if args.selftest:selftest();return
    from operations.recovery_check import decryptor
    if not args.krok or not args.krok.is_dir():
        raise SystemExit('missing Krok checkout')
    decrypt,cleanup=decryptor(os.environ['MONTY_RECOVERY_KEY'],os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:inventory(args.krok,decrypt)
    finally:cleanup()

if __name__=='__main__':main()
