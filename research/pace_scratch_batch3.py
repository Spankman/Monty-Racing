"""Scale exact published-field + scratching crosswalk to fixed 2023 meetings.
No result fields read, emergency declarations not certified; skip them.
Aggregates only, raw names never logged.
"""
import copy,hashlib,json
from datetime import date
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
from research.pace_identity_crosswalk import source
from research.pace_identity_diagnose import source_name
from research.pace_roster_probe import exact_value
from research.pace_scratch_crosswalk import as_set,compare
from research.pace_position_pilot import extract

def main():
    root=Path.cwd()/'rq'
    p=json.loads((root/'research/pace-fields/2023-batch3-hashes.json').read_text())
    expected=set(["2023-01-01/Sunshine_Coast","2023-01-28/Sunshine_Coast","2023-02-04/Toowoomba","2023-03-03/Sunshine_Coast","2023-03-11/Toowoomba","2023-03-19/Sunshine_Coast","2023-04-05/Ipswich","2023-04-09/Sunshine_Coast","2023-04-23/Sunshine_Coast","2023-04-26/Toowoomba","2023-05-06/Toowoomba","2023-05-17/Ipswich","2023-05-20/Toowoomba","2023-06-03/Toowoomba","2023-07-01/Sunshine_Coast","2023-07-15/Toowoomba","2023-07-23/Sunshine_Coast","2023-07-29/Toowoomba","2023-08-26/Toowoomba","2023-09-15/Ipswich","2023-09-24/Sunshine_Coast","2023-09-30/Toowoomba","2023-11-18/Toowoomba","2023-12-02/Toowoomba"])
    if set(p['meetings'])!=expected:raise ValueError('scope')
    m=json.loads(Path('research/PACE_RQ_FINAL_MANIFEST_20261221.json').read_text())
    c=Counter();by_date={}
    for key,meeting in sorted(p['meetings'].items()):
        d,venue=key.split('/')
        if meeting['day']!=d or meeting['venue']!=venue or not d.startswith('2023-'):raise ValueError('scope')
        rows=[r for r in m['files'] if r['day']==d and r['venue']==venue and r['kind']=='zip']
        if len(rows)!=1:raise ValueError('pin')
        local=Counter()
        src=source(rows[0],root,local)
        candidates=[]
        for row in src:
            hs=row['race'].findall('./Horses/HorseSummary')
            vals={}
            for h in hs:
                bib=exact_value(h,'Bib');name=source_name(h)
                if not bib or not bib.isdigit() or not name or int(bib) in vals:break
                vals[int(bib)]=hashlib.sha256(f'{int(bib)}|{name}'.encode()).hexdigest()
            if len(vals)==len(hs):
                candidates.append((row,vals));local['source_declarations']+=len(vals)
        used=set()
        for race,rows in meeting['races'].items():
            local['published_races']+=1
            active=as_set(rows);scratch=as_set(meeting['scratchings'][race])
            local['published_runners']+=len(active)
            local['published_scratchings']+=len(scratch)
            if meeting['emergency'].get(race):
                local['unresolved_emergency_fields']+=1
                continue
            matches=[(i,row,vals) for i,(row,vals) in enumerate(candidates) if compare(active,scratch,vals)]
            if len(matches)!=1 or matches[0][0] in used:
                local['unmatched_field']+=1
                continue
            i,row,vals=matches[0];used.add(i)
            local['published_roster_matches']+=1
            local['matched_active_runners']+=len(active)
            local['official_extra_scratchings']+=len(vals)-len(active)
            if row['early_complete']:local['early_complete_before_filter']+=1
            race_xml=copy.deepcopy(row['race'])
            container=race_xml.find('Horses')
            for h in list(container.findall('HorseSummary')):
                if int(exact_value(h,'Bib')) not in active:container.remove(h)
            try:result=extract(ET.tostring(race_xml),date.fromisoformat(d))
            except ValueError:result=None
            if result is not None:
                local['early_complete_after_filter']+=1
                local['complete_active_runners']+=len(result[2])
                if not row['early_complete']:local['newly_recovered_fields']+=1
        compact={k:v for k,v in local.items() if not(k.startswith('race_') or k.startswith('horse_') or k.startswith('complete_horse_'))}
        c.update(compact)
        by_date[key]=compact
    print(json.dumps(dict(totals=dict(c),by_date=by_date,independently_verified_final_starter_rosters=0),sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print(json.dumps(dict(error_class=type(e).__name__)))
        raise SystemExit(1)
