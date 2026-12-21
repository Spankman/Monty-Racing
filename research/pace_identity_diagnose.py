"""One-meeting diagnostic for zero exact roster joins; no finishes or names logged."""
import json,re,unicodedata
from collections import Counter
from pathlib import Path
from research.pace_identity_crosswalk import source
from research.pace_roster_probe import canonical,xml,positive_id,exact_value,BASE
from research.rq_sectionals import QueenslandFiles

COUNTRY=r'\s*\((?:AUS|NZ|GB|IRE|USA|FR|GER|JPN|CAN|SAF|HK|ARG|BRZ|CHI|UAE|ITY|SPA)\)\s*$'

def norm(value):
    return canonical(unicodedata.normalize('NFKC',value or '').replace('’',"'").replace('–','-').replace('—','-'))

def suffix(value):
    return norm(re.sub(COUNTRY,'',value or '',flags=re.I))

def source_name(h):
    value=exact_value(h,'Name') or ''
    bib=exact_value(h,'Bib') or ''
    m=re.match(r'^#?(\d{1,2})[.\s-]+',value)
    if m and m.group(1)==bib:
        value=value[m.end():]
    return suffix(value)

def shape(value):
    value=value or ''
    return dict(country_suffix=bool(re.search(COUNTRY,value,re.I)),numeric_only=value.isdigit(),
                leading_number=bool(re.match(r'^#?\d{1,2}[.\s-]+',value)),
                non_ascii=any(ord(x)>127 for x in value),empty=not value.strip())

def main():
    m=json.loads(Path('research/PACE_RQ_FINAL_MANIFEST_20261221.json').read_text())
    rows=[r for r in m['files'] if r['day']=='2023-08-05' and r['venue']=='Eagle_Farm' and r['kind']=='zip']
    if len(rows)!=1:raise ValueError('sample')
    c=Counter()
    src=source(rows[0],Path.cwd()/'rq',c)
    for s in src:
        # Only source structural identity attributes, never other attributes.
        horses=s['race'].findall('./Horses/HorseSummary')
        s['normalized_names']=frozenset(source_name(h) for h in horses)
        for h in horses:
            for k,v in shape(exact_value(h,'Name')).items():
                c['source_name_'+k]+=int(v)
        code=exact_value(s['race'],'RaceCode') or ''
        c['race_code_numeric_only']+=int(code.isdigit())
        c['race_code_ends_r_number']+=int(bool(re.search(r'[Rr]\d{1,2}$',code)))
    http=QueenslandFiles()
    def get(fn,key,value,tag):
        if fn not in ('GetMeetingsForDate','GetRacesForMeeting','GetHorsesForRace') or not re.fullmatch(r'[0-9-]+',value):raise ValueError('request')
        status,b=http.get(BASE+fn+'?'+key+'='+value)
        c[fn+'_status_'+str(status)]+=1
        return xml(b,tag) if status==200 else None
    meetings=get('GetMeetingsForDate','MeetingDate','2023-08-05','Meetings')
    if meetings is None:raise ValueError('meeting')
    hits=[x for x in meetings.findall('Meeting') if x.findtext('MeetingDate')=='2023-08-05' and canonical(x.findtext('TrackName'))=='eagle farm' and x.findtext('IsBarrierTrial','').lower()=='false' and positive_id(x)]
    if len(hits)!=1:raise ValueError('meeting identity')
    races=get('GetRacesForMeeting','MeetingId',positive_id(hits[0]),'Races')
    if races is None:raise ValueError('race list')
    rr=[x for x in races.findall('Race') if positive_id(x) and re.fullmatch(r'[1-9][0-9]?',x.findtext('RaceNumber',''))]
    for e in sorted(rr,key=lambda x:int(x.findtext('RaceNumber')))[:10]:
        h=get('GetHorsesForRace','RaceId',positive_id(e),'Horses')
        if h is None:continue
        names=[x.findtext('HorseName','') for x in h.findall('Horse')]
        if len(names)<3 or not all(names):continue
        for value in names:
            for k,v in shape(value).items():c['official_name_'+k]+=int(v)
        a=frozenset(canonical(v) for v in names)
        b=frozenset(suffix(v) for v in names)
        if len(a)!=len(names) or len(b)!=len(names):continue
        c['official_rosters']+=1
        plain=[len(a & s['sets'].get('Name',frozenset())) for s in src]
        normalized=[len(b & s['normalized_names']) for s in src]
        if not plain:continue
        c['best_exact_individual_overlap']+=max(plain)
        c['best_normalized_individual_overlap']+=max(normalized)
        c['official_names_total']+=len(a)
        if max(normalized)==0:continue
        c['nonzero_normalized_roster_overlap']+=1
        top=[s for s,n in zip(src,normalized) if n==max(normalized)]
        if len(top)!=1:continue
        s=top[0]
        vals=s['normalized_names']
        c['unique_best_overlap_candidate']+=1
        if vals==b:c['normalized_exact_set']+=1
        if vals<b:c['normalized_proper_subset']+=1
        if norm(exact_value(s['race'],'RaceName'))==norm(e.findtext('RaceName')):
            c['candidate_exact_race_title']+=1
        if exact_value(s['race'],'RaceCode')==positive_id(e):
            c['candidate_race_code_agreement']+=1
        if s['early_complete']:c['candidate_early_complete']+=1
    print(json.dumps(dict(c,independently_verified_starter_rosters=0),sort_keys=True))

if __name__=='__main__':main()
