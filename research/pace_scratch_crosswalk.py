"""Test whether extra source declarations are official scratchings.
Only exact named saddlecloth hashes. Filter only independently published
scratchings; no inference from missing telemetry or finishing position.
"""
import copy,hashlib,json
from datetime import date
from pathlib import Path
import xml.etree.ElementTree as ET
from collections import Counter
from research.pace_identity_crosswalk import source
from research.pace_identity_diagnose import source_name
from research.pace_roster_probe import exact_value
from research.pace_position_pilot import extract

def as_set(rows):
    result={r['bib']:r['identity_sha256'] for r in rows}
    if len(result)!=len(rows):raise ValueError('duplicate bib')
    return result

def compare(active,scratched,source):
    if set(active)&set(scratched):return False
    if any(source.get(n)!=h for n,h in active.items()):return False
    return all(scratched.get(n)==h for n,h in source.items() if n not in active)

def main():
    root=Path.cwd()/'rq'
    p=json.loads((root/'research/pace-fields/eagle-farm-20230805-hashes.json').read_text())
    s=json.loads((root/'research/pace-fields/eagle-farm-20230805-scratch-hashes.json').read_text())
    if (p['day'],p['venue'])!=('2023-08-05','Eagle_Farm') or (s['day'],s['venue'])!=(p['day'],p['venue']):
        raise ValueError('projection scope')
    if set(p['races'])!=set(s['scratchings']) or sum(map(len,p['races'].values()))!=77 or sum(map(len,s['scratchings'].values()))!=23:
        raise ValueError('projection counts')
    manifest=json.loads(Path('research/PACE_RQ_FINAL_MANIFEST_20261221.json').read_text())
    rows=[r for r in manifest['files'] if r['day']==p['day'] and r['venue']==p['venue'] and r['kind']=='zip']
    if len(rows)!=1:raise ValueError('source')
    c=Counter()
    src=source(rows[0],root,c)
    candidates=[]
    for row in src:
        hs=row['race'].findall('./Horses/HorseSummary')
        vals={}
        for h in hs:
            bib=exact_value(h,'Bib')
            name=source_name(h)
            if not bib or not bib.isdigit() or not name or int(bib) in vals:break
            vals[int(bib)]=hashlib.sha256(f'{int(bib)}|{name}'.encode()).hexdigest()
        if len(vals)==len(hs):
            candidates.append((row,vals))
            c['source_declarations']+=len(vals)
    used=set()
    for race,rows in p['races'].items():
        active=as_set(rows);scratch=as_set(s['scratchings'][race])
        matches=[(i,row,vals) for i,(row,vals) in enumerate(candidates) if compare(active,scratch,vals)]
        c['official_active_runners']+=len(active)
        c['official_scratchings']+=len(scratch)
        if len(matches)!=1 or matches[0][0] in used:continue
        i,row,vals=matches[0]
        used.add(i)
        c['published_roster_matches']+=1
        c['matched_active_runners']+=len(active)
        c['confirmed_source_extra_scratchings']+=len(vals)-len(active)
        if row['early_complete']:c['early_complete_before_filter']+=1
        # Remove only matched source declarations independently listed as scratched.
        race_xml=copy.deepcopy(row['race'])
        container=race_xml.find('Horses')
        for h in list(container.findall('HorseSummary')):
            if int(exact_value(h,'Bib')) not in active:container.remove(h)
        try:valid=extract(ET.tostring(race_xml),date.fromisoformat(p['day']))
        except ValueError:valid=None
        if valid is not None:
            c['early_complete_after_verified_scratch_filter']+=1
            c['active_runners_in_complete_early_fields']+=len(valid[2])
    print(json.dumps(dict(c,independently_verified_final_starter_rosters=0),sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print(json.dumps(dict(error_class=type(e).__name__)))
        raise SystemExit(1)
