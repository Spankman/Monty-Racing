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
PROJECTION_PIN='f5dd6102970d97b2da395aeab16a78f846c1f2a6'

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
    c=Counter();overrides={}
    for day,meeting in sorted(batch.items()):
        if meeting['day']!=day or meeting['venue']!='Eagle_Farm':raise ValueError('scope')
        rows=[r for r in manifest['files'] if r['day']==day and r['venue']=='Eagle_Farm' and r['kind']=='zip']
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
                c['recovered_fields']+=1;c['recovered_runners']+=len(result[2])
    if c['recovered_fields']!=38:raise ValueError('recovery count drift')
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
