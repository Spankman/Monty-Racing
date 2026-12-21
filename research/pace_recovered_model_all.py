"""One-pass expanded early-position model with independently listed scratches.

Existing source-complete baseline fields plus exact published-field/scratch
crosswalk recoveries. No finishing outcomes or sealed dates. Independent
final starter certification and 500/60 gate remain separate.
"""
import copy,hashlib,json,subprocess
from collections import Counter
from datetime import date
from pathlib import Path
import xml.etree.ElementTree as ET
from research.pace_identity_crosswalk import source
from research.pace_identity_diagnose import source_name
from research.pace_roster_probe import exact_value
from research.pace_scratch_crosswalk import compare,as_set
from research.pace_position_pilot import extract,run
from research.pace_position_nearby import compare as evaluate
from research.pace_position_calibrated_run import validate_manifest

BASE_PIN='aae370ded1e15d5339a3c33b6d5fcb2b9fd947fd'
PROJECTION_PIN='d465c22030871c52851570191b2ff9693bb4fb16'

def main():
    root=(Path.cwd()/'rq').resolve()
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()!=PROJECTION_PIN:
        raise ValueError('archive pin')
    manifest=json.loads(Path('research/PACE_RQ_FINAL_MANIFEST_20261221.json').read_text())
    jobs,_=validate_manifest(manifest,root,BASE_PIN)
    projections=root/'research/pace-fields'
    p=json.loads((projections/'eagle-farm-20230805-hashes.json').read_text())
    s=json.loads((projections/'eagle-farm-20230805-scratch-hashes.json').read_text())
    batch=json.loads((projections/'eagle-farm-2023-batch1-hashes.json').read_text())['meetings']
    batch[p['day']]=dict(day=p['day'],venue=p['venue'],races=p['races'],scratchings=s['scratchings'],emergency={})
    expected={'2023-01-04','2023-02-04','2023-03-04','2023-04-15','2023-05-27','2023-06-24','2023-07-29','2023-08-05'}
    if set(batch)!=expected:raise ValueError('projection scope')
    batch={day+'/Eagle_Farm':meeting for day,meeting in batch.items()}
    groups={key:1 for key in batch}
    for n,expected_keys in [(2,set(["2023-01-11/Doomben","2023-03-08/Doomben","2023-03-11/Eagle_Farm","2023-03-25/Eagle_Farm","2023-04-22/Doomben","2023-06-03/Eagle_Farm","2023-06-14/Doomben","2023-06-28/Eagle_Farm","2023-07-12/Doomben","2023-07-21/Townsville","2023-08-06/Townsville","2023-10-14/Eagle_Farm","2023-12-23/Eagle_Farm"])),(3,set(["2023-01-01/Sunshine_Coast","2023-01-28/Sunshine_Coast","2023-02-04/Toowoomba","2023-03-03/Sunshine_Coast","2023-03-11/Toowoomba","2023-03-19/Sunshine_Coast","2023-04-05/Ipswich","2023-04-09/Sunshine_Coast","2023-04-23/Sunshine_Coast","2023-04-26/Toowoomba","2023-05-06/Toowoomba","2023-05-17/Ipswich","2023-05-20/Toowoomba","2023-06-03/Toowoomba","2023-07-01/Sunshine_Coast","2023-07-15/Toowoomba","2023-07-23/Sunshine_Coast","2023-07-29/Toowoomba","2023-08-26/Toowoomba","2023-09-15/Ipswich","2023-09-24/Sunshine_Coast","2023-09-30/Toowoomba","2023-11-18/Toowoomba","2023-12-02/Toowoomba"]))]:
        extra=json.loads((projections/f'2023-batch{n}-hashes.json').read_text())['meetings']
        if set(extra)!=expected_keys or set(extra)&set(batch):raise ValueError('projection scope or overlap')
        groups.update({key:n for key in extra})
        batch.update(extra)
    c=Counter();overrides={}
    for meeting_key,meeting in sorted(batch.items()):
        day,venue=meeting_key.split('/')
        if meeting['day']!=day or meeting['venue']!=venue or not day.startswith('2023-'):raise ValueError('scope')
        rows=[r for r in manifest['files'] if r['day']==day and r['venue']==venue and r['kind']=='zip']
        if len(rows)!=1:raise ValueError('race source')
        src=source(rows[0],root,Counter());candidates=[]
        for row in src:
            hs=row['race'].findall('./Horses/HorseSummary');vals={}
            for h in hs:
                bib=exact_value(h,'Bib');name=source_name(h)
                if not bib or not bib.isdigit() or not name or int(bib) in vals:break
                vals[int(bib)]=hashlib.sha256(f'{int(bib)}|{name}'.encode()).hexdigest()
            if len(vals)==len(hs):candidates.append((row,vals))
        used=set()
        for race,rows in meeting['races'].items():
            if meeting['emergency'].get(race):continue
            active=as_set(rows);scratch=as_set(meeting['scratchings'][race])
            matches=[(i,row,vals) for i,(row,vals) in enumerate(candidates) if compare(active,scratch,vals)]
            if len(matches)!=1 or matches[0][0] in used:continue
            i,row,vals=matches[0];used.add(i)
            if row['early_complete']:continue
            race_xml=copy.deepcopy(row['race'])
            container=race_xml.find('Horses')
            for h in list(container.findall('HorseSummary')):
                if int(exact_value(h,'Bib')) not in active:container.remove(h)
            try:result=extract(ET.tostring(race_xml),date.fromisoformat(day))
            except ValueError:result=None
            if result is not None:
                key=(date.fromisoformat(day),result[0])
                if key in overrides:raise ValueError('duplicate recovery identity')
                overrides[key]=result
                c['recovered_fields']+=1;c['recovered_runners']+=len(result[2]);c[f'batch{groups[meeting_key]}_recovered_fields']+=1
    if c['recovered_fields']!=166 or [c[f'batch{n}_recovered_fields'] for n in (1,2,3)]!=[38,46,82]:raise ValueError('recovery count drift')
    used=set()
    def extractor(raw,day):
        original=extract(raw,day)
        if original is not None:return original
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():return None
        try:r=ET.fromstring(raw)
        except ET.ParseError:return None
        key=(day,r.get('RaceCode'))
        if key in overrides:
            if key in used:raise ValueError('duplicate recovery')
            used.add(key);return overrides[key]
        return None
    result=run(root,jobs,date(2023,1,1),evaluator=evaluate,extractor=extractor)
    if used!=set(overrides):raise ValueError('unapplied recovery')
    result['recovery']=dict(c)
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print(json.dumps(dict(error_class=type(e).__name__)))
        raise SystemExit(1)
