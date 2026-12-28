"""Fixed historical price-category/segment diagnostics; no new fitting."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import numpy as np
from research import form_ledger_bsp_payoff as pay
from research import form_ledger_mining_pass1 as p1

CATS=(('short_proxy',lambda p:p<4),('sweet_proxy',lambda p:(p>=4)&(p<10)),('longshot_proxy',lambda p:p>=10))

def consistent(rows,key,convert):
    vals=[convert(r.get(key)) for r in rows]
    return vals[0] if vals and vals[0] is not None and all(v==vals[0] for v in vals) else None

def going(v):
    x=str(v or '').strip().casefold()
    m=re.match(r'^(firm|good|soft|heavy)(?:\s*[0-9]+)?$',x)
    return m.group(1) if m else None

def segment(meta,n):
    dist=meta.get('distance')
    return dict(field_size='4-7' if n<=7 else '8-11' if n<=11 else '12-15' if n<=15 else '16-24',
                distance='unknown' if dist is None else 'le1200' if dist<=1200 else '1201-1600' if dist<=1600 else '1601-2000' if dist<=2000 else 'gt2000',
                race_class=meta.get('class') or 'unknown',going=meta.get('going') or 'unknown',racing_tier='unknown')

def metadata(audit,root,years):
    result={}
    for y in years:
        led,_=audit.ledgers(root,y)
        for k,rows in led.items():
            vals=list(rows.values())
            result[k]=dict(distance=consistent(vals,'distance_m',audit.integer),
                           **{'class':consistent(vals,'race_class',p1.category)},
                           going=consistent(vals,'track_condition',going))
    return result

def report_split(fields,data,prob,bsp,audit,meta):
    starts=data['starts'];n=np.diff(np.r_[starts,len(data['y'])]);day=data['days'][data['race_day']]
    prices=np.concatenate([f[2] for f in fields]);market=np.exp(data['x']);y=data['y']
    valid=np.add.reduceat(np.isfinite(bsp).astype(int),starts)==n
    dims={}
    for j,((d,t,num),rows,_,_) in enumerate(fields):
        m=meta.get((d,audit.normal(t),audit.integer(num)),{})
        for k,v in segment(m,len(rows)).items():dims.setdefault(k,[]).append(v)
    dims={k:np.asarray(v) for k,v in dims.items()}
    out={'all_common_fields':int(valid.sum()),'dates':len(set(day[valid])),'categories':{}}
    for label,elig in CATS:
        allowed=elig(prices);races=[];idx={k:[] for k in prob}
        for j,(s,k) in enumerate(zip(starts,n)):
            if not valid[j]:continue
            choices=np.flatnonzero(allowed[s:s+k])+s
            if not len(choices):continue
            choices=sorted(choices,key=lambda i:audit.integer(fields[j][1][i-s]['number']))
            races.append(j)
            for model,p in prob.items():idx[model].append(choices[int(np.argmax(p[choices]))])
        races=np.asarray(races,dtype=int);days=day[races]
        if len(races)<500 or len(set(days))<60:
            out['categories'][label]={'status':'INSUFFICIENT','races':len(races),'dates':len(set(days))};continue
        idx={k:np.asarray(v,dtype=int) for k,v in idx.items()}
        base=y[idx['price']]*bsp[idx['price']]-1
        masks={'all':np.ones(len(races),bool)}
        for dim,arr in dims.items():
            for value in sorted(set(arr[races])):masks[dim+':'+value]=arr[races]==value
        results={}
        for model,js in idx.items():
            g=y[js]*bsp[js]-1
            rows={}
            for label2,mask in masks.items():
                if not mask.any():continue
                z=pay.pick_summary(y[js][mask],market[js][mask],bsp[js][mask],days[mask])
                z['paired_gross_delta']=pay.ci((g-base)[mask],days[mask])
                z['paired_net_delta']=pay.ci((pay.net(g)-pay.net(base))[mask],days[mask])
                z['disagreement_races']=int(np.sum(mask&(js!=idx['price'])))
                z['descriptive_only']=bool(mask.sum()<100 or len(set(days[mask]))<20)
                rows[label2]=z
            results[model]=rows
        out['categories'][label]={'status':'RETROSPECTIVE','races':len(races),'dates':len(set(days)),'models':results}
    return out

def selftest():
    assert going('Soft 6')=='soft' and going('6') is None
    assert segment({'distance':1600},11)['distance']=='1201-1600'
    assert segment({},12)['racing_tier']=='unknown'
    pay.selftest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--selftest',action='store_true')
    for f in ('ledger','betfair','prior','audit','pass2','output'):p.add_argument('--'+f,type=Path)
    a=p.parse_args()
    if a.selftest:selftest();return
    if os.environ.get('GITHUB_ACTIONS')!='true':raise ValueError('actions_only')
    audit=pay.external('price_audit',a.audit);p2=pay.external('pass2',a.pass2)
    freeze=json.loads((a.prior/'ledger/reports/form-ledger-factor-pass2/freeze.json').read_text())
    ref=json.loads((a.prior/'ledger/reports/form-ledger-factor-pass2/report.json').read_text())
    if freeze['archive']!='389217b56db527668fbbbbd184e04106c2db5475' or freeze['coefficients']!=ref['coefficients']:raise ValueError('freeze_mismatch')
    maps,coverage=pay.settlement_maps(audit,a.ledger,a.betfair)
    out={'notes':'Gross BSP ROI is retrospective primary; net assumes exchange 5% for sensitivity. Categories are restricted-runner price proxies, not actual slip or Ruffy Score. No tier data and unclocked race class/going, no fresh validation. No V7 activation.','coverage':coverage}
    for years,label in [((2020,2021,2022),'development'),((2023,),'validation')]:
        fields,_=p2.read(a.ledger,years);data=p2.arrays(fields);prob=pay.pass2_pred(p2,data,freeze['coefficients']);pay.pass2_check(p2,data,prob,ref[label])
        bsp=np.concatenate([pay.bsp2(f,audit,maps) for f in fields]);meta=metadata(audit,a.ledger,years)
        out[label]=report_split(fields,data,prob,bsp,audit,meta)
        del fields,data,prob,bsp,meta
    a.output.write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
    print('Fixed segment replay complete; aggregate only.')

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('Segment diagnostic stopped: '+type(e).__name__,file=sys.stderr)
        sys.exit(1)
