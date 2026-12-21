"""Bounded official roster service probe. No results endpoint, no outcomes.
Names and IDs used only in memory; output counters only. A list of horses is
not certified final starters without separately verified scratching semantics.
"""
import argparse
from collections import Counter
from datetime import date
import gzip,hashlib,io,json,re,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from research.rq_sectionals import QueenslandFiles

BASE='/opendatawebservices/meetings.asmx/'
def canonical(s):
    return ' '.join(str(s or '').replace('_',' ').split()).casefold()

def xml(body,tag):
    if len(body)>5_000_000 or b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper():
        return None
    try:
        root=ET.fromstring(body)
        if root.tag.split('}')[-1]=='string' and root.text:
            raw=root.text.encode()
            if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): return None
            root=ET.fromstring(raw)
        return root if root.tag==tag else None
    except ET.ParseError:
        return None

def positive_id(e):
    s=e.get('Id',e.get('id',''))
    return s if re.fullmatch(r'[0-9]{1,12}',s) and int(s)>0 else None

def exact_value(e,key):
    vals=[v for v in (e.get(key),e.findtext(key)) if v and v.strip()]
    return vals[0].strip() if vals and len(set(v.strip() for v in vals))==1 else None

def source_fields(row,root):
    path=root/row['path']
    with gzip.open(path,'rb') as f: raw=f.read(row['bytes']+1)
    if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
        raise ValueError('source pin')
    out={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000:
            raise ValueError('archive bounds')
        for item in z.infolist():
            if item.is_dir() or not item.filename.lower().endswith('.xml'):continue
            r=xml(z.read(item),'RaceSummary')
            if r is None or r.get('EventDate','')[:10]!=row['day']:continue
            n=exact_value(r,'RaceNumber')
            if not n or not re.fullmatch(r'[1-9][0-9]?',n):continue
            hs=r.findall('./Horses/HorseSummary')
            names=[canonical(exact_value(h,'HorseName')) for h in hs]
            if len(names)>=3 and all(names) and len(set(names))==len(names):
                if n in out:raise ValueError('duplicate race number')
                out[n]=set(names)
    return out

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--manifest',type=Path,required=True)
    ns=a.parse_args()
    rows=[r for r in json.loads(ns.manifest.read_text())['files'] if r['kind']=='zip' and r['day'].startswith('2023-')]
    rows.sort(key=lambda r:(r['day'],r['venue']))
    selected=[rows[0],rows[len(rows)//2],rows[-1]]
    http=QueenslandFiles()
    counts=Counter()
    def get(function,key,value,tag):
        if function not in ('GetMeetingsForDate','GetRacesForMeeting','GetHorsesForRace'):
            raise ValueError('unexpected endpoint')
        if not re.fullmatch(r'[0-9-]+',value):raise ValueError('request')
        status,body=http.get(BASE+function+'?'+key+'='+value)
        counts[function+'_status_'+str(status)]+=1
        return xml(body,tag) if status==200 else None
    for row in selected:
        day=row['day']
        if not date(2023,1,1)<=date.fromisoformat(day)<=date(2023,12,31):
            raise ValueError('sealed date')
        counts['sample_meetings']+=1
        source=source_fields(row,Path.cwd()/'rq')
        counts['source_races_with_race_number_and_names']+=len(source)
        m=get('GetMeetingsForDate','MeetingDate',day,'Meetings')
        if m is None:continue
        matches=[e for e in m.findall('Meeting') if e.findtext('MeetingDate')==day
                 and canonical(e.findtext('TrackName'))==canonical(row['venue'])
                 and e.findtext('IsBarrierTrial','').lower()=='false' and positive_id(e)]
        if len(matches)!=1:continue
        counts['unique_meeting_matches']+=1
        rr=get('GetRacesForMeeting','MeetingId',positive_id(matches[0]),'Races')
        if rr is None:continue
        races=[e for e in rr.findall('Race') if positive_id(e) and re.fullmatch(r'[1-9][0-9]?',e.findtext('RaceNumber',''))]
        if len({e.findtext('RaceNumber') for e in races})!=len(races):continue
        counts['official_race_lists']+=1
        # At most two deterministic races per meeting, even when source number unavailable.
        for e in sorted(races,key=lambda x:int(x.findtext('RaceNumber')))[:2]:
            h=get('GetHorsesForRace','RaceId',positive_id(e),'Horses')
            if h is None:continue
            horses=h.findall('Horse')
            names=[canonical(x.findtext('HorseName')) for x in horses]
            if len(names)<3 or not all(names) or len(set(names))!=len(names) or not all(positive_id(x) for x in horses):continue
            counts['official_name_rosters']+=1
            if all(any(k in x.attrib or x.find(k) is not None for k in ('Scratched','IsScratched','Starter','IsStarter')) for x in horses):
                counts['rosters_with_candidate_status_tags']+=1
            n=e.findtext('RaceNumber')
            if n in source:
                counts['compared_name_rosters']+=1
                if set(names)==source[n]:counts['matching_name_rosters']+=1
    print(json.dumps(dict(counts,independently_verified_starter_rosters=0),sort_keys=True))

if __name__=='__main__':main()
