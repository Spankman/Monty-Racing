"""Source-internal early positional pilot: no finish, price or settlement reads.
Verified RQ RaceSummary/Horses/HorseSummary/Sections/SectionSummary schema.
Only explicitly cumulative checkpoints within 100-400m from start, never finish.
All source tracked horses must have a valid unique rank at the same checkpoint.
Not independently roster-certified. Prior days only, no future or same-day input.
"""
from collections import Counter, defaultdict
from datetime import date
import gzip,hashlib,io,json,math,re,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from research.astra_recover import inventory

def positive_clock(value):
    return bool(isinstance(value,str) and re.fullmatch(r'\d\d:\d\d:\d\d\.\d{3}',value) and re.search('[1-9]',value))
def extract(raw, day):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('unsafe')
    root=ET.fromstring(raw)
    if root.tag!='RaceSummary' or root.get('EventDate','')[:10]!=str(day):return None
    race=root.get('RaceCode')
    horses=root.findall('./Horses/HorseSummary')
    if not race or len(horses)<3 or len(horses)>40:return None
    ids=[h.get('HorseCode') for h in horses]; bibs=[h.get('Bib') for h in horses]
    if not all(ids+bibs) or len(set(ids))!=len(horses) or len(set(bibs))!=len(horses):return None
    n=len(horses); available=[];draws=[]
    for h in horses:
        ss=h.findall('./Sections/SectionSummary')
        try: ds=[int(q.get('CumulatedDistance','')) for q in ss];draw=int(h.get('DrawNumber',''))
        except ValueError:return None
        # Require genuinely increasing cumulative checkpoints; last section never read.
        if len(ds)<3 or ds!=sorted(set(ds)) or draw<1:return None
        draws.append(draw); early={}
        for d,q in zip(ds[:-1],ss[:-1]):
            if not 100<=d<=400:continue
            rank=q.findtext('Rank','').strip()
            clock=q.find('IntermediateTime')
            if rank.isdigit() and 1<=int(rank)<=n and clock is not None and positive_clock(clock.get('Time')):
                early[d]=int(rank)
        available.append(early)
    if len(set(draws))!=n:return None
    common=set.intersection(*(set(x) for x in available))
    for d in sorted(common):
        ranks=[a[d] for a in available]
        if set(ranks)==set(range(1,n+1)):
            dr={v:i/(n-1) for i,v in enumerate(sorted(draws))}
            return race,d,[(h,(rank-1)/(n-1),dr[draw]) for h,rank,draw in zip(ids,ranks,draws)]
    return None
def evaluate(fields, evaluation_start=None):
    history=defaultdict(list);counts=Counter(); errs=defaultdict(lambda:[0.,0.,0.]);days=defaultdict(set)
    for day, group in sorted(fields.items()):
        update=[]; present=Counter(h for _,_,rows in group for h,_,_ in rows)
        for race,dist,rows in group:
            if evaluation_start is not None and day<evaluation_start:
                update.extend((h,y) for h,y,_ in rows if present[h]==1)
                continue
            counts['source_complete_fields']+=1; counts['checkpoint_'+str(dist)+'m']+=1
            known=[]
            for h,y,bar in rows:
                if present[h]!=1:counts['duplicate_day_runner']+=1;continue
                prior=history[h][-4:]
                if prior:
                    values=[v for _,v in prior]
                    pred=sum(i*v for i,v in enumerate(values,1))/sum(range(1,len(values)+1))
                    for mode in ['one_prior']+(['two_prior'] if len(prior)>=2 else []):
                        counts[mode+'_runners']+=1;days[mode].add(day)
                        for i,p in enumerate([pred,.5,bar]):errs[mode][i]+=abs(p-y)
                    if len(prior)>=2:known.append((pred,y,bar))
                update.append((h,y))
            if len(known)==len(rows):
                counts['complete_two_prior_fields']+=1;days['complete_fields'].add(day)
                for i in range(len(known)):
                    for j in range(i):
                        a,b=known[i],known[j]
                        for k,name in [(0,'history'),(2,'barrier')]:
                            counts['pairs_'+name]+=1
                            counts['correct_'+name]+= (1 if (a[k]-b[k])*(a[1]-b[1])>0 else .5 if a[k]==b[k] else 0)
        for h,y in update:history[h].append((day,y))
    out=dict(counts)
    for mode,vals in errs.items():
        n=counts[mode+'_runners'];out[mode+'_mae']=dict(zip(['history','uniform','barrier'],[round(v/n,6) for v in vals]))
    out.update({k+'_dates':len(v) for k,v in days.items()})
    return out
def run(root, jobs=None, evaluation_start=None, evaluator=evaluate, extractor=extract):
    jobs=inventory(root) if jobs is None else jobs; fields=defaultdict(list);c=Counter();seen=set()
    for day,items in sorted(jobs.items()):
        for path,venue,size,digest in items:
            with gzip.open(path,'rb') as f: raw=f.read(size+1)
            if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('pin')
            c['verified_archives']+=1
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000:raise ValueError('bound')
                for item in z.infolist():
                    if item.is_dir() or not item.filename.lower().endswith('.xml'):continue
                    c['xml_members']+=1
                    try: row=extractor(z.read(item),day)
                    except (ValueError,ET.ParseError,RecursionError): c['rejected_xml']+=1;continue
                    if row is None:c['incomplete_source_fields']+=1;continue
                    k=(day,row[0])
                    if k in seen:raise ValueError('duplicate race code')
                    seen.add(k);fields[day].append(row)
    assert c['verified_archives']==sum(len(v) for v in jobs.values())
    return dict(c,**evaluator(fields,evaluation_start),source_complete_dates=sum(evaluation_start is None or d>=evaluation_start for d in fields),independently_verified_roster_fields=0)
if __name__=='__main__':
    print(json.dumps(run(Path.cwd()/'rq'),sort_keys=True))
