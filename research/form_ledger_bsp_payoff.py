"""Retrospective payoff extension: fixed predictions; BSP settlement only."""
import argparse
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import sys
import numpy as np
from research import form_ledger_mining_pass1 as p1

def external(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def net(gross):
    return np.where(gross>0,.95*gross,gross)

def ci(values,days,den=None):
    return p1.summary_ci(np.asarray(values,float),np.asarray(days),den)

def pick_summary(y,market,bsp,days):
    gross=y*bsp-1
    return {'strike':ci(y,days),'ae':ci(y,days,market),'gross_roi':ci(gross,days),'net_roi':ci(net(gross),days)}

def indices(prob,starts,n):
    return np.array([s+np.argmax(prob[s:s+k]) for s,k in zip(starts,n)])

BANDS=[('under4',lambda p:p<4),('4to10',lambda p:(p>=4)&(p<10)),('10plus',lambda p:p>=10)]
PROB_BANDS=[('under35',lambda p:p<.35),('35to55',lambda p:(p>=.35)&(p<.55)),('55to75',lambda p:(p>=.55)&(p<.75)),('75plus',lambda p:p>=.75)]

def settlement_maps(audit,ledger_root,bf_root):
    maps={}; coverage={}
    for year in range(2020,2024):
        ledger,c=audit.ledgers(ledger_root,year)
        for month in range(1,13):
            raw,_=audit.markets(bf_root,year,month)
            for k,lr in ledger.items():
                if not k[0].startswith(f'{year}-{month:02}-'): continue
                hits=raw.get(k,[])
                if len(hits)!=1 or not audit.reconcile(lr,hits[0]): continue
                mr=hits[0]; result={}
                for ident,row in lr.items():
                    y=int(row['outcome_status']=='win_flag_only' or audit.integer(row.get('finish_position'))==1)
                    bf_y=int(mr[ident]['WIN_RESULT'].upper()=='WINNER')
                    v=audit.price(mr[ident].get('WIN_BSP'))
                    if v is None or y!=bf_y: break
                    result[ident]=(v,y,audit.price(row.get('scheduled_off_back')))
                if len(result)==len(lr) and sum(v[1] for v in result.values())==1:
                    maps[k]=result;c['settlement_fields']+=1;c['settlement_runners']+=len(result)
        coverage[str(year)]=dict(c)
    return maps,coverage

def bsp1(r,audit,maps):
    d,t,n=r['settlement_key']; k=(d,audit.normal(t),audit.integer(n))
    m=maps.get(k,{})
    identities=[audit.identity(tab,name) for tab,name in r['settlement_roster']]
    if len(m)!=len(identities) or set(identities)!=set(m): return np.full(len(identities),np.nan)
    if any(m[i][1]!=y or m[i][2] is None or abs(m[i][2]-p)>1e-8 for i,y,p in zip(identities,r['win'],r['prices']['scheduled_off_proxy'])):
        return np.full(len(identities),np.nan)
    return np.array([m[i][0] for i in identities])

def bsp2(field,audit,maps):
    (d,t,n),rows,prices,ys=field; m=maps.get((d,audit.normal(t),audit.integer(n)),{})
    by_tab={i[0]:v for i,v in m.items()}
    tabs=[audit.integer(r['number']) for r in rows]
    if len(by_tab)!=len(tabs) or len(set(tabs))!=len(tabs) or set(tabs)!=set(by_tab): return np.full(len(tabs),np.nan)
    if any(by_tab[i][1]!=y or by_tab[i][2] is None or abs(by_tab[i][2]-p)>1e-8 for i,y,p in zip(tabs,ys,prices)):
        return np.full(len(tabs),np.nan)
    return np.array([by_tab[i][0] for i in tabs])

def compare_picks(d,probs,bsp):
    n,starts,day=d['n'],d['starts'],d['days']
    common=np.add.reduceat(np.isfinite(bsp).astype(int),starts)==n
    out={'common_races':int(common.sum()),'dates':len(set(day[common])),'excluded':int((~common).sum()),'models':{}}
    if sum(common)<500 or out['dates']<60: raise ValueError('settlement_gate')
    px=d['price']; market=d['p']; y=d['y']
    j0=indices(probs['price'],starts,n)
    base=net(y[j0]*bsp[j0]-1)
    for k,p in probs.items():
        j=indices(p,starts,n); g=y[j]*bsp[j]-1; returns=net(g)
        report=pick_summary(y[j][common],market[j][common],bsp[j][common],day[common])
        report['delta_net_vs_price']=ci((returns-base)[common],day[common])
        disagree=common&(j!=j0)
        report['disagreements']={'races':int(disagree.sum()),'delta_net_vs_price':ci((returns-base)[disagree],day[disagree])}
        report['by_own_price_band']={};report['paired_by_baseline_price_band']={}
        for band,f in BANDS:
            mask=common&f(px[j])
            report['by_own_price_band'][band]=pick_summary(y[j][mask],market[j][mask],bsp[j][mask],day[mask])
            mask=common&f(px[j0])
            report['paired_by_baseline_price_band'][band]=ci((returns-base)[mask],day[mask])
        out['models'][k]=report
    return out

def check_pass1(d,p,ref):
    if len(d['n'])!=ref['races'] or len(d['y'])!=ref['runners']: raise ValueError('pass1_cohort_mismatch')
    for k,v in p.items():
        ll=-np.dot(d['y'],np.log(np.maximum(v,p1.EPS)))/len(d['n'])
        if abs(ll-ref['metrics'][k]['log_loss']['value'])>1e-7: raise ValueError('pass1_fit_mismatch')
        j=indices(v,d['starts'],d['n'])
        if abs(d['y'][j].mean()-ref['picks'][k]['all']['strike']['value'])>1e-10: raise ValueError('pass1_pick_mismatch')

def pass1_fit(a,b):
    pa={};pb={}
    for name,cols in [('price',[]),('level',[0,1]),('trend',[0,1,2,3])]:
        xa=p1.matrix(a['x'],cols);xb=p1.matrix(b['x'],cols);z=p1.standard_fit(xa)
        x=np.column_stack([np.log(a['p']),p1.standard(xa,z)])
        xx=np.column_stack([np.log(b['p']),p1.standard(xb,z)])
        coef=p1.condfit(x,a)
        pa[name]=p1.softmax(x@coef,a);pb[name]=p1.softmax(xx@coef,b)
    return pa,pb

def race_returns(rs,model_data,pred,settle,target):
    # Match original race_data admission and order exactly.
    y=[]; gross=[]; days=[]; market=[]
    for r,bsp in zip(rs,settle):
        if 'scheduled_off_proxy' not in r['prices']: continue
        price=r['prices']['scheduled_off_proxy']; order=np.argsort(price,kind='stable')
        if price[order[0]]==price[order[1]] or (target==3 and price[order[2]]==price[order[3]]): continue
        j=order[:target]; p=1/price;p/=p.sum()
        days.append(r['day']);y.append(r['win'][j].sum());market.append(p[j].sum())
        gross.append(float(r['win'][j]@bsp[j]-target) if np.all(np.isfinite(bsp)) else np.nan)
    y=np.array(y);g=np.array(gross);days=np.array(days);market=np.array(market)
    if not np.array_equal(days,model_data['days']) or not np.array_equal(y,model_data['y']): raise ValueError('race_prediction_identity')
    out={};valid=np.isfinite(g)
    for name,p in pred.items():
        out[name]={}
        for band,f in [('all',lambda v:np.ones(len(v),bool)),*PROB_BANDS]:
            m=valid&f(p); stakes=np.full(int(m.sum()),target)
            out[name][band]={'strike':ci(y[m],days[m]),'ae':ci(y[m],days[m],market[m]),'gross_roi':ci(g[m],days[m],stakes),'net_roi':ci(net(g[m]),days[m],stakes)}
    return out

def race_models(dev,val,da,db,target,original):
    a=p1.race_data(dev,'scheduled_off_proxy',target);b=p1.race_data(val,'scheduled_off_proxy',target)
    pred_a={};pred_b={}
    for name,cols in [('price',[]),('context',['x']),('class_sensitivity',['x','cls'])]:
        x=np.column_stack([a[c] for c in cols]) if cols else np.empty((len(a['y']),0))
        xx=np.column_stack([b[c] for c in cols]) if cols else np.empty((len(b['y']),0))
        z=p1.standard_fit(x)
        x=np.column_stack([p1.logit(a['p']),p1.standard(x,z)]);xx=np.column_stack([p1.logit(b['p']),p1.standard(xx,z)])
        fit=p1.binaryfit(x,a['y']);pred_a[name]=fit.predict_proba(x)[:,1];pred_b[name]=fit.predict_proba(xx)[:,1]
        for data,p,split in [(a,pred_a[name],'dev'),(b,pred_b[name],'validation')]:
            ll=p1.metrics(data['y'],p)[0].mean()
            if len(data['y'])!=original[split]['races'] or abs(ll-original[split]['metrics'][name]['log_loss']['value'])>1e-7:
                raise ValueError('race_model_reconstruction')
    return {'development':race_returns(dev,a,pred_a,da,target),'validation':race_returns(val,b,pred_b,db,target)}

def pass2_pred(p2,data,coef):
    return {name:p2.probabilities(p2.design(data,i)@coef[j],data) for j,(name,i) in enumerate([('price',None),('prep',0),('distance',1),('class',2)])}

def pass2_check(p2,d,probs,ref):
    if len(d['starts'])!=ref['races'] or len(d['y'])!=ref['runners']: raise ValueError('pass2_cohort_mismatch')
    ll=-np.log(probs['price'][d['y']==1]).mean()
    for k in p2.NAMES:
        v=-np.log(probs[k][d['y']==1]).mean()-ll
        if abs(v-ref['factors'][k]['delta_logloss'])>1e-7: raise ValueError('pass2_frozen_mismatch')

def pass2_reports(p2,fields,data,probs,bsp):
    n=np.diff(np.r_[data['starts'],len(data['y'])])
    d=dict(n=n,starts=data['starts'],days=data['days'][data['race_day']],p=np.exp(data['x']),y=data['y'],
           price=np.concatenate([f[2] for f in fields]))
    out=compare_picks(d,probs,bsp);valid=np.repeat(np.add.reduceat(np.isfinite(bsp).astype(int),d['starts'])==n,n)
    days=data['days'][data['day']];market=d['p'];y=d['y'];px=d['price']
    groups={}
    for factor,name in enumerate(p2.NAMES):
        groups[name]={}
        for tag in (p2.REFERENCES[factor],*p2.GROUPS[factor]):
            m=valid&(data['tags'][factor]==tag)
            groups[name][tag]={band:pick_summary(y[mask],market[mask],bsp[mask],days[mask])
                              for band,mask in [('all',m),*[(b,m&f(px)) for b,f in BANDS]]}
    out['tag_groups_independent_unit_stakes']=groups
    out['poor_form_exemptions']={}
    for stage in p2.GROUPS[0]:
        a=valid&data['poor']&(data['tags'][0]==stage)
        b=valid&data['poor']&(data['tags'][0]=='fit')
        # Shared day bootstrap for contrasts across disjoint groups; no per-runner publish.
        def daily(mask):
            day=data['day'][mask];r=net(y[mask]*bsp[mask]-1)
            return np.bincount(day,weights=r,minlength=len(data['days'])),np.bincount(day,minlength=len(data['days']))
        aa,an=daily(a);ba,bn=daily(b);delta=None
        if min(an.sum(),bn.sum())>=500 and min(np.count_nonzero(an),np.count_nonzero(bn))>=60:
            w=p2.bootstrap(len(data['days']))
            delta={'value':float(aa.sum()/an.sum()-ba.sum()/bn.sum()),'ci98_33':p2.interval(p2.ratio(w@aa,w@an)-p2.ratio(w@ba,w@bn),1-.05/3)}
        out['poor_form_exemptions'][stage]={'stage':pick_summary(y[a],market[a],bsp[a],days[a]),'fit':pick_summary(y[b],market[b],bsp[b],days[b]),'net_roi_contrast':delta}
    return out

def selftest():
    assert np.allclose(net(np.array([-1,0,2])),[-1,0,1.9])
    s=pick_summary(np.array([1,0]),np.array([.5,.5]),np.array([3.,2.]),np.array(['a','b']))
    assert abs(s['net_roi']['value']-.45)<1e-12
    assert abs(s['gross_roi']['value']-.5)<1e-12
    assert np.array_equal(indices(np.array([.7,.3,.4,.6]),np.array([0,2]),np.array([2,2])),[0,3])
    p1.selftest()
    print('settlement synthetic checks passed')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--selftest',action='store_true')
    for f in ('ledger','betfair','prior','audit','pass2','output'): parser.add_argument('--'+f,type=Path)
    args=parser.parse_args()
    if args.selftest: selftest();return
    if os.environ.get('GITHUB_ACTIONS')!='true': raise ValueError('actions_only')
    audit=external('price_audit',args.audit);p2=external('pass2',args.pass2)
    freeze=json.loads((args.prior/'ledger/reports/form-ledger-factor-pass2/freeze.json').read_text())
    ref2=json.loads((args.prior/'ledger/reports/form-ledger-factor-pass2/report.json').read_text())
    ref1=json.loads((args.prior/'ledger/research/form-ledger-mining-pass1-20261228.json').read_text())['tests']['scheduled_off_proxy']
    if freeze['archive']!='389217b56db527668fbbbbd184e04106c2db5475' or freeze['coefficients']!=ref2['coefficients']: raise ValueError('wrong_freeze')
    maps,coverage=settlement_maps(audit,args.ledger,args.betfair)
    dev=[];val=[]
    for year in range(2020,2024):
        rows,_,_=p1.load(args.ledger,year);(dev if year<2023 else val).extend(rows)
    a=p1.dataset(dev,'scheduled_off_proxy');b=p1.dataset(val,'scheduled_off_proxy')
    pa,pb=pass1_fit(a,b)
    check_pass1(a,pa,ref1['momentum_win']['dev']);check_pass1(b,pb,ref1['momentum_win']['validation'])
    da=[bsp1(r,audit,maps) if 'scheduled_off_proxy' in r['prices'] else np.full(len(r['win']),np.nan) for r in dev]
    db=[bsp1(r,audit,maps) if 'scheduled_off_proxy' in r['prices'] else np.full(len(r['win']),np.nan) for r in val]
    report={'notes':'2023 already exposed; retrospective payoff extension, no independently timestamped predictor, no V6 comparator. BSP used only for hypothetical settlement, 5% assumed commission. All tag-group returns are separate single-runner tests, not combined race portfolio. No new weighting.', 'coverage':coverage,'pass1':{},'pass2':{}}
    report['pass1']['momentum_win']={'development':compare_picks(a,pa,np.concatenate([v for r,v in zip(dev,da) if 'scheduled_off_proxy' in r['prices']])),
                                       'validation':compare_picks(b,pb,np.concatenate([v for r,v in zip(val,db) if 'scheduled_off_proxy' in r['prices']]))}
    for target,key in [(1,'predictability_favourite'),(3,'predictability_top3')]:
        report['pass1'][key]=race_models(dev,val,da,db,target,ref1[key])
    del dev,val,da,db,a,b,pa,pb
    for years,label in [((2020,2021,2022),'development'),((2023,),'validation')]:
        fields,_=p2.read(args.ledger,years);data=p2.arrays(fields);p=pass2_pred(p2,data,freeze['coefficients'])
        pass2_check(p2,data,p,ref2[label])
        bsp=np.concatenate([bsp2(f,audit,maps) for f in fields])
        report['pass2'][label]=pass2_reports(p2,fields,data,p,bsp)
        del fields,data,p,bsp
    args.output.write_text(json.dumps(report,allow_nan=False,indent=2)+'\n')
    print('Reconstruction checks and aggregate settlement report completed.')

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('Payoff replay stopped: '+type(e).__name__,file=sys.stderr)
        sys.exit(1)
