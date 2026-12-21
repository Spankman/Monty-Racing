"""Exact independent published-field projection match (no outcomes).
Private hash projection from official 5 Aug field PDF, no names enter logs.
The PDF is a declaration roster, not a final active starter certification.
"""
import hashlib,json
from pathlib import Path
from research.pace_identity_crosswalk import source
from research.pace_identity_diagnose import source_name
from research.pace_roster_probe import exact_value
from collections import Counter

def main():
    root=Path.cwd()/'rq'
    p=json.loads((root/'research/pace-fields/eagle-farm-20230805-hashes.json').read_text())
    if p['day']!='2023-08-05' or p['venue']!='Eagle_Farm' or p['pdf_sha256']!='9105a1edbf4085ffbc3a2be18abaafc209c888f8ebada1e24d0c5443b3344aea':
        raise ValueError('projection identity')
    m=json.loads(Path('research/PACE_RQ_FINAL_MANIFEST_20261221.json').read_text())
    rows=[r for r in m['files'] if r['day']==p['day'] and r['venue']==p['venue'] and r['kind']=='zip']
    if len(rows)!=1:raise ValueError('source')
    counts=Counter()
    src=source(rows[0],root,counts)
    official=p['races']
    if set(official)!=set(str(i) for i in range(1,10)) or sum(map(len,official.values()))!=77:
        raise ValueError('projection count')
    candidates=[]
    for s in src:
        horses=s['race'].findall('./Horses/HorseSummary')
        projected={}
        for h in horses:
            bib=exact_value(h,'Bib')
            name=source_name(h)
            if not bib or not bib.isdigit() or not name or int(bib) in projected:break
            projected[int(bib)]=hashlib.sha256(f'{int(bib)}|{name}'.encode()).hexdigest()
        if len(projected)==len(horses):
            candidates.append((projected,s['early_complete']))
    used=set()
    for race,rows in official.items():
        target={r['bib']:r['identity_sha256'] for r in rows}
        if len(target)!=len(rows):raise ValueError('duplicate bib')
        counts['official_races']+=1
        counts['official_runners']+=len(target)
        equal=[(i,s) for i,s in enumerate(candidates) if s[0]==target]
        overlap=[sum(h==target.get(n) for n,h in s[0].items()) for s in candidates]
        counts['best_runner_identity_overlap']+=max(overlap,default=0)
        if len(equal)==1 and equal[0][0] not in used:
            i,s=equal[0]
            used.add(i)
            counts['exact_published_roster_matches']+=1
            counts['matched_runners']+=len(target)
            if s[1]:counts['matched_complete_early_fields']+=1
    print(json.dumps(dict(counts,independently_verified_starter_rosters=0),sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print(json.dumps(dict(error_class=type(e).__name__)))
        raise SystemExit(1)
