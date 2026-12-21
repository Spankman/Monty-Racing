"""Join a frozen pace projection to an existing official pre-off V7 forecast.

Offline, no provider fetch or outcomes. Output owner-private only (probabilities).
No scoring/weight modification. Run receipt bytes checked against forecast.
All active identities must match; projection extras require explicit scratches.
"""
import argparse,hashlib,json,math,re
from datetime import datetime
from pathlib import Path

def key(day,race,bib,name):
    folded=re.sub(r'[^A-Z0-9]','',re.sub(r'\([^)]*\)','',str(name).upper()))
    if not folded:raise ValueError('empty identity')
    return hashlib.sha256(f'{day}|MACKAY|{race}|{bib}|{folded}'.encode()).hexdigest()

def stamp(value):
    out=datetime.fromisoformat(value.replace('Z','+00:00'))
    if out.tzinfo is None:raise ValueError('naive clock')
    return out

def prob(x):
    return type(x) in (int,float) and math.isfinite(x) and 0<=x<=1

def join(projection, forecast, receipt):
    day=projection['race_date']
    if forecast.get('date')!=day or receipt.get('date')!=day or forecast.get('run_id')!=receipt.get('run_id'):
        raise ValueError('receipt identity')
    if forecast.get('source_mode')!='LIVE' or receipt.get('personal_owner_only') is not True:raise ValueError('not private live evidence')
    commit=(receipt.get('models') or {}).get('V7',{}).get('commit')
    if not commit or commit!=(forecast.get('models') or {}).get('V7',{}).get('commit'):raise ValueError('V7 commit')
    index={}
    for row in projection['rows']:
        race=int(row['race']);bib=int(row['bib'])
        if (race,bib) in index:raise ValueError('duplicate projected runner')
        index[race,bib]=row
    records=[];counts={}
    for race in forecast.get('races',[]):
        if str(race.get('meeting','')).casefold() not in ('mackay','palmerbet mackay'):continue
        no=int(race['race'])
        if no in counts:raise ValueError('duplicate forecast race')
        counts[no]='WITHHELD'
        try:
            cap=stamp(race['captured_at']);jump=stamp(race['scheduled_start'])
            if cap>=jump:continue
            model=race['models']['V7']
            if model.get('model_commit')!=commit:continue
            rows=model['ranked_runners']
            wanted={int(r['number']):r for r in rows}
            if len(wanted)!=len(rows) or len(wanted)<3:continue
            expected=model['market_integrity'].get('expected_active_runners')
            if expected!=len(wanted):continue
            scoped={bib:r for (rn,bib),r in index.items() if rn==no}
            if not set(wanted)<=set(scoped):continue
            scratches={int(r['number']):key(day,no,int(r['number']),r['horse']) for r in race.get('scratchings',[])}
            if any(scratches.get(b)!=scoped[b]['identity_sha256'] for b in set(scoped)-set(wanted)):continue
            out=[]
            for bib,r in wanted.items():
                p=scoped[bib]
                if key(day,no,bib,r['horse'])!=p['identity_sha256'] or bib in scratches:break
                if not prob(r.get('probability')) or not prob(r.get('market_probability')):break
                rank=p.get('rank') if p.get('status')=='pace_history_available' and p.get('prior_n',0)>=2 else None
                if rank is not None and not prob(rank):break
                out.append(dict(identity_sha256=p['identity_sha256'],pace_rank=rank,prior_n=p['prior_n'],
                    v7_probability=r['probability'],market_probability=r['market_probability']))
            if len(out)!=len(wanted):continue
            if not (abs(sum(r['v7_probability'] for r in out)-1)<.02 and abs(sum(r['market_probability'] for r in out)-1)<.02):continue
            records.append(dict(race=no,captured_at=race['captured_at'],scheduled_start=race['scheduled_start'],runners=out))
            counts[no]='JOINED'
        except (KeyError,ValueError,TypeError):continue
    return dict(schema='monty.pace.prospective-join.v1',date=day,run_id=forecast['run_id'],v7_commit=commit,
        records=records,race_status=counts,scoring_changed=False,settlement_accessed=False)

def main():
    p=argparse.ArgumentParser()
    for field in ('projection','forecast','receipt','private_output'):p.add_argument(field,type=Path)
    a=p.parse_args(); raw=a.forecast.read_bytes(); receipt=json.loads(a.receipt.read_text())
    if hashlib.sha256(raw).hexdigest()!=receipt['forecast_sha256']:raise ValueError('forecast hash')
    out=join(json.loads(a.projection.read_text()),json.loads(raw),receipt)
    # caller must supply a private destination; refuse overwrite
    with a.private_output.open('x') as f:json.dump(out,f,sort_keys=True)
    print(json.dumps(dict(races_joined=len(out['records']),race_status=out['race_status'],scoring_changed=False),sort_keys=True))

if __name__=='__main__':main()
