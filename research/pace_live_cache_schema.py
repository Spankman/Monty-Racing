"""Read-only schema inventory of already-retained daily race form.
No provider access, target outcomes, prices, runner names or rank values logged.
Prior-run candidate key presence is not verified 100/200m rank semantics.
"""
import json,re,sys
from datetime import date
from pathlib import Path
from collections import Counter

DAY=date(2026,12,21)
CANDIDATE=re.compile(r'(?:pace|speed.?map|sectional|sett[li]|early|in.?run|running.?pos|position.?[0-9]+|rank.?[0-9]+|(?:100|200|400|600|800)m)',re.I)
SAFE=re.compile(r'^[A-Za-z][A-Za-z0-9_ -]{0,63}$')

def candidate_keys(obj):
    return {k for k,v in obj.items() if isinstance(k,str) and SAFE.fullmatch(k) and CANDIDATE.search(k) and v is not None}

def audit(forms):
    c=Counter(); prior_keys=Counter();runner_keys=Counter();by_type=Counter()
    for form in forms:
        c['files']+=1
        rr=form.get('runners')
        if not isinstance(rr,list):c['invalid_runner_schema']+=1;continue
        c['races']+=1
        for runner in rr:
            if not isinstance(runner,dict):c['invalid_runner']+=1;continue
            c['runners']+=1
            runner_keys.update(candidate_keys(runner))
            runs=runner.get('runs')
            if not isinstance(runs,list):c['runners_missing_runs']+=1;continue
            valid=0;with_candidate=0
            for item in runs:
                if not isinstance(item,dict):c['invalid_run']+=1;continue
                if item.get('status')!='ran':c['not_completed']+=1;continue
                try:d=date.fromisoformat(item.get('date',''))
                except (ValueError,TypeError):c['invalid_date']+=1;continue
                if d>=DAY:c['nonprior_excluded']+=1;continue
                valid+=1;c['completed_prior_records']+=1
                keys=candidate_keys(item)
                if keys:with_candidate+=1
                prior_keys.update(keys)
                for k in keys:by_type[k+'|'+type(item[k]).__name__]+=1
            if valid:c['runners_with_prior']+=1
            if with_candidate:c['runners_with_candidate_prior_key']+=1
            if with_candidate>=2:c['runners_with_two_candidate_prior_keys']+=1
    return dict(counts=dict(c),runner_candidate_keys=dict(runner_keys),prior_candidate_keys=dict(prior_keys),prior_candidate_types=dict(by_type),validated_compatible_100_200m_rank=0)

def main():
    sample={'runners':[{'runs':[{'status':'ran','date':'2026-12-20','settling_position':2,'position':1},{'status':'ran','date':'2026-12-21','early_rank':1}]}]}
    a=audit([sample])
    assert a['prior_candidate_keys']=={'settling_position':1} and a['counts']['nonprior_excluded']==1
    root=Path('private-cache/pe-form-cache')/DAY.isoformat()
    paths=sorted(root.glob('*.json'))
    if not 1<=len(paths)<=60:raise ValueError('bounded cache inventory')
    forms=[]
    for path in paths:
        if path.stat().st_size>10_000_000:raise ValueError('file size')
        v=json.loads(path.read_text())
        if not isinstance(v,dict):raise ValueError('form schema')
        forms.append(v)
    print(json.dumps(audit(forms),sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(json.dumps({'error_class':type(exc).__name__}))
        sys.exit(1)
