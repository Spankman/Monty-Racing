"""Resolve RQ sectional/official roster identity candidates without outcomes.

Only three pinned 2023 meetings; exact name/ID sets (no fuzzy matching).
Attribute/element key coverage is aggregate; names and IDs never leave memory.
A unique match is not final-starter certification; scratchings still separate.
"""
import argparse
from collections import Counter
from pathlib import Path
from datetime import date
import gzip,hashlib,io,json,re,zipfile
from research.pace_roster_probe import xml,positive_id,exact_value,canonical,BASE
from research.rq_sectionals import QueenslandFiles
from research.pace_position_pilot import extract

RACE_KEYS=('RaceNumber','RaceNo','RaceNum','Number','RaceCode','RaceId','RaceID','RaceName','Name','EventCode','EventName')
HORSE_KEYS=('HorseName','Name','RegisteredName','RunnerName','HorseCode','HorseId','HorseID','Id','Bib','ClothNumber')

def names_for(horses,key):
    vals=[canonical(exact_value(h,key)) for h in horses]
    return frozenset(vals) if len(vals)>=3 and all(vals) and len(set(vals))==len(vals) else None

def source(row,root,c):
    path=root/row['path']
    with gzip.open(path,'rb') as f: raw=f.read(row['bytes']+1)
    if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
        raise ValueError('source pin')
    out=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000:
            raise ValueError('archive bounds')
        for item in z.infolist():
            if item.is_dir() or not item.filename.lower().endswith('.xml'):continue
            body=z.read(item)
            r=xml(body,'RaceSummary')
            if r is None or r.get('EventDate','')[:10]!=row['day']:continue
            horses=r.findall('./Horses/HorseSummary')
            if len(horses)<3:continue
            c['source_races']+=1
            for key in r.attrib:
                if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,39}',key):c['race_attribute_schema_'+key]+=1
            for key in set(k for h in horses for k in h.attrib):
                if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,39}',key):c['horse_attribute_schema_'+key]+=1
            for k in RACE_KEYS:
                if exact_value(r,k):c['race_key_'+k]+=1
            sets={}
            for k in HORSE_KEYS:
                v=names_for(horses,k)
                if v:
                    c['complete_horse_key_'+k]+=1
                    sets[k]=v
            try:good=extract(body,date.fromisoformat(row['day'])) is not None
            except ValueError:good=False
            out.append(dict(race=r,sets=sets,early_complete=good))
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args()
    m=json.loads(a.manifest.read_text())
    if m['pin']!='aae370ded1e15d5339a3c33b6d5fcb2b9fd947fd':raise ValueError('pin')
    selected=[('2023-08-05','Eagle_Farm'),('2023-09-23','Toowoomba'),('2023-12-02','Doomben')]
    rows=[r for r in m['files'] if r['kind']=='zip' and (r['day'],r['venue']) in selected]
    if len(rows)!=3:raise ValueError('sample mismatch')
    c=Counter()
    http=QueenslandFiles()
    def get(fn,key,value,tag):
        if fn not in ('GetMeetingsForDate','GetRacesForMeeting','GetHorsesForRace') or not re.fullmatch(r'[0-9-]+',value):
            raise ValueError('request')
        status,b=http.get(BASE+fn+'?'+key+'='+value)
        c[fn+'_status_'+str(status)]+=1
        return xml(b,tag) if status==200 else None
    for row in sorted(rows,key=lambda r:r['day']):
        c['sample_meetings']+=1
        src=source(row,Path.cwd()/'rq',c)
        meeting=get('GetMeetingsForDate','MeetingDate',row['day'],'Meetings')
        if meeting is None:continue
        ms=[x for x in meeting.findall('Meeting') if x.findtext('MeetingDate')==row['day'] and canonical(x.findtext('TrackName'))==canonical(row['venue']) and x.findtext('IsBarrierTrial','').lower()=='false' and positive_id(x)]
        if len(ms)!=1:continue
        c['unique_meeting_matches']+=1
        rr=get('GetRacesForMeeting','MeetingId',positive_id(ms[0]),'Races')
        if rr is None:continue
        races=[e for e in rr.findall('Race') if positive_id(e) and re.fullmatch(r'[1-9][0-9]?',e.findtext('RaceNumber',''))]
        if len({e.findtext('RaceNumber') for e in races})!=len(races):continue
        c['official_race_lists']+=1
        # Bound 10 official rosters per meeting; never query result endpoints.
        for e in sorted(races,key=lambda x:int(x.findtext('RaceNumber')))[:10]:
            h=get('GetHorsesForRace','RaceId',positive_id(e),'Horses')
            if h is None:continue
            hs=h.findall('Horse')
            names=names_for(hs,'HorseName')
            ids=frozenset(positive_id(x) for x in hs)
            if not names or None in ids or len(ids)!=len(hs):continue
            c['official_name_rosters']+=1
            full=[];sub=[];idmatch=[]
            for idx,s in enumerate(src):
                for k in ('HorseName','Name','RegisteredName','RunnerName'):
                    v=s['sets'].get(k)
                    if not v:continue
                    if v==names:
                        c['exact_name_set_'+k]+=1
                        full.append(idx)
                    elif v<names:
                        c['strict_subset_name_set_'+k]+=1
                        sub.append(idx)
                for k in ('HorseCode','HorseId','HorseID','Id'):
                    if s['sets'].get(k)==ids:
                        c['exact_id_set_'+k]+=1
                        idmatch.append(idx)
            full=set(full);sub=set(sub);idmatch=set(idmatch)
            for label,matched in [('name',full),('subset',sub),('id',idmatch)]:
                if len(matched)!=1:continue
                idx=next(iter(matched))
                c['unique_'+label+'_candidate']+=1
                if src[idx]['early_complete']:c['unique_'+label+'_early_complete']+=1
                # Explicit race fields only; report number/code agreement as
                # candidate corroboration, never invent an identifier.
                sr=src[idx]['race']
                for k in ('RaceNumber','RaceNo','RaceNum','Number'):
                    if exact_value(sr,k)==e.findtext('RaceNumber'):
                        c[label+'_number_agreement_'+k]+=1
                if exact_value(sr,'RaceCode')==positive_id(e):
                    c[label+'_race_code_id_agreement']+=1
    print(json.dumps(dict(c,independently_verified_starter_rosters=0),sort_keys=True))

if __name__=='__main__':main()
