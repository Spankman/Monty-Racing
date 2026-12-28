"""Form Ledger mining pass 1; aggregate-only research, no production imports."""
import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import re
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

SEED=20261228
YEARS=range(2020,2024)
EPS=1e-10
MIN_RACES=500
MIN_DAYS=60
PIN="389217b56db527668fbbbbd184e04106c2db5475"

def number(x):
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError):
        return None

def integer(x):
    v=number(x)
    return int(v) if v is not None and v.is_integer() and v>0 else None

def norm(x):
    return ''.join(c for c in (x or '').casefold() if c.isalnum())

def array(x):
    try:
        a=json.loads(x)
        return a if isinstance(a,list) else []
    except (ValueError,TypeError):
        return []

def feature(row,key,position):
    if row.get('form_source')!='krok/betfair' or not integer(row.get('days_since_last')):
        return None,None
    a=[number(v) for v in array(row.get(key))[:5]]
    ok=lambda v: v is not None and (v>=1 and v.is_integer() if position else v>=0)
    n=5 if len(a)==5 and all(map(ok,a)) else 3 if len(a)>=3 and all(map(ok,a[:3])) else 0
    if not n:
        return None,None
    f=lambda v: -math.log(v if position else 1+v)
    values=np.array([f(v) for v in a[:n][::-1]])
    x=np.arange(n)-(n-1)/2
    return float(np.mean([f(v) for v in a[:3]])),float(x@values/(x@x))

def category(x):
    x=(x or '').casefold()
    if not x.strip(): return 'unknown'
    if re.search(r'\b(maiden|mdn)\b',x): return 'maiden'
    if re.search(r'\b(benchmark|bm\s*\d+)\b',x): return 'benchmark'
    if re.search(r'\b(class\s*\d|cl\s*\d)',x): return 'class'
    if re.search(r'\b(listed|lr)\b',x): return 'listed'
    if re.search(r'\b(group\s*[123]|g[123])\b',x): return 'group'
    return 'other'
CLASSES=['maiden','benchmark','class','listed','group','other','unknown']

def load(root,year):
    if year not in YEARS: raise ValueError('year_not_authorised')
    path=root/f'{year}.csv.gz'
    if path.is_symlink() or path.resolve().parent!=root.resolve(): raise ValueError('path_not_authorised')
    with path.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    groups=defaultdict(list); count=Counter()
    with gzip.open(path,'rt',encoding='utf8',newline='') as f:
        r=csv.DictReader(f)
        required={'date','period','country','meeting','race','number','horse','field_size','outcome_status','finish_position','scratched','sp','scheduled_off_back','last5_positions','last5_margins','days_since_last','form_source','race_class'}
        if not required.issubset(r.fieldnames or []): raise ValueError('unknown_schema')
        for row in r:
            d=row['date']
            if not d.startswith(f'{year}-') or date.fromisoformat(d).year!=year or row['period']!=('history_validation' if year==2023 else 'history_dev'):
                raise ValueError('partition_boundary')
            count['rows']+=1
            if row['country']!='AU': count['non_AU']+=1; continue
            race=integer(row['race'])
            if not race or not norm(row['meeting']): count['invalid_identity']+=1; continue
            groups[d,norm(row['meeting']),race].append(row)
    output=[]
    for (d,_,_),rr in groups.items():
        count['races_seen']+=1
        ids=[integer(r['number']) for r in rr]; names=[norm(r['horse']) for r in rr]
        if None in ids or len(set(ids))!=len(ids) or not all(names) or len(set(names))!=len(names):
            count['bad_identity']+=1; continue
        active=[r for r in rr if r['outcome_status']!='scratched']
        if any(r['scratched'] not in ('','true','false') or (r['outcome_status']=='scratched')!=(r['scratched']=='true') for r in rr):
            count['scratch_conflict']+=1; continue
        n=len(active)
        if not 4<=n<=24 or any(integer(r['field_size'])!=n for r in rr):
            count['field_size']+=1; continue
        if any(r['outcome_status'] not in ('ran','win_flag_only','loss_flag_only') for r in active):
            count['unresolved']+=1; continue
        active.sort(key=lambda r:integer(r['number']))
        pos=[integer(r['finish_position']) for r in active]
        if any((r['outcome_status']=='ran' and (p is None or p>n)) or (r['outcome_status']!='ran' and p is not None) for r,p in zip(active,pos)):
            count['position_conflict']+=1; continue
        wins=np.array([p==1 or r['outcome_status']=='win_flag_only' for r,p in zip(active,pos)],dtype=float)
        if wins.sum()!=1: count['nonunique_winner']+=1; continue
        top=np.array([p<=3 for p in pos],float) if sorted(p for p in pos if p is not None)==list(range(1,n+1)) else None
        features=[]
        for r in active:
            pl,pt=feature(r,'last5_positions',True); ml,mt=feature(r,'last5_margins',False)
            features.append([pl,ml,pt,mt])
        a=np.array(features,dtype=float)
        sp=np.array([number(r['sp']) or 0 for r in active])
        bf=np.array([number(r['scheduled_off_back']) or 0 for r in active])
        prices={}
        for k,v in [('SP',sp),('scheduled_off_proxy',bf)]:
            if np.all(v>1): prices[k]=v
            else: count['incomplete_'+k]+=1
        if not prices: continue
        classes={category(r['race_class']) for r in active}
        cls=next(iter(classes)) if len(classes)==1 else 'unknown'
        output.append(dict(day=d,win=wins,top=top,x=a,prices=prices,sp=sp,cls=cls,
                           settlement_key=(d,rr[0]['meeting'],rr[0]['race']),
                           settlement_roster=[(r['number'],r['horse']) for r in active]))
        count['retained_races']+=1
    return output,dict(count),digest

def standard_fit(x):
    mu=np.mean(x,axis=0); sd=np.std(x,axis=0)
    sd=np.where(sd<1e-8,1,sd)
    return mu,sd

def standard(x,params):
    return np.clip((x-params[0])/params[1],-5,5)

def matrix(a,cols):
    x=a[:,cols]
    missing=~np.isfinite(x)
    return np.concatenate([np.where(missing,0,x),missing.astype(float)],axis=1)

def harville(p):
    # Exact Plackett-Luce top-three marginal using all ordered first/second pairs.
    q=p[:,None]*p[None,:]/np.maximum(1-p[:,None],EPS)
    np.fill_diagonal(q,0)
    t=q/np.maximum(1-p[:,None]-p[None,:],EPS)
    return np.clip(p+q.sum(axis=0)+p*(t.sum()-t.sum(axis=0)-t.sum(axis=1)),EPS,1-EPS)

def logit(p):
    p=np.clip(p,EPS,1-EPS)
    return np.log(p/(1-p))

def dataset(races,key,top=False):
    rs=[r for r in races if key in r['prices'] and (not top or r['top'] is not None)]
    if not rs: return None
    n=np.array([len(r['win']) for r in rs]); idx=np.repeat(np.arange(len(rs)),n); starts=np.r_[0,np.cumsum(n)[:-1]]
    price=np.concatenate([r['prices'][key] for r in rs])
    p=1/price; p/=np.bincount(idx,weights=p)[idx]
    y=np.concatenate([r['top' if top else 'win'] for r in rs])
    x=np.vstack([r['x'] for r in rs])
    days=np.array([r['day'] for r in rs])
    sp=np.concatenate([r['sp'] for r in rs])
    return dict(rs=rs,n=n,idx=idx,starts=starts,p=p,y=y,x=x,days=days,price=price,sp=sp)

def enough(d):
    return d is not None and len(d['days'])>=MIN_RACES and len(set(d['days']))>=MIN_DAYS

def softmax(z,d):
    z=z-np.maximum.reduceat(z,d['starts'])[d['idx']]
    e=np.exp(z)
    return e/np.bincount(d['idx'],weights=e)[d['idx']]

def condfit(x,d):
    y=d['y']; m=len(d['n'])
    def objective(b):
        p=softmax(x@b,d)
        loss=-np.dot(y,np.log(np.maximum(p,EPS)))/m+0.01*np.dot(b[1:],b[1:])/2
        grad=x.T@(p-y)/m+0.01*np.r_[0,b[1:]]
        return loss,grad
    start=np.zeros(x.shape[1]); start[0]=1
    fit=minimize(objective,start,jac=True,method='L-BFGS-B',options={'maxiter':200,'ftol':1e-11})
    if not fit.success: raise ValueError('fit_nonconvergence')
    return fit.x

def binaryfit(x,y,weights=None):
    # Fixed L2; C adapted to total weight so objective is mean loss + .01/2 L2.
    total=len(y) if weights is None else weights.sum()
    if len(np.unique(y))<2: raise ValueError('constant_label')
    model=LogisticRegression(C=100/total,max_iter=300,solver='lbfgs')
    model.fit(x,y,sample_weight=weights)
    if model.n_iter_[0]>=300: raise ValueError('fit_nonconvergence')
    return model

def summary_ci(values,days,den=None):
    values=np.asarray(values,float); days=np.asarray(days)
    if len(values)==0: return {'n':0,'dates':0,'value':None,'ci95':None}
    den=np.ones(len(values)) if den is None else np.asarray(den,float)
    unique,inv=np.unique(days,return_inverse=True)
    a=np.bincount(inv,weights=values); b=np.bincount(inv,weights=den)
    value=float(a.sum()/b.sum()) if b.sum()>0 else None
    interval=None
    if len(unique)>=20 and value is not None:
        rng=np.random.default_rng(SEED)
        draws=rng.integers(0,len(unique),(1000,len(unique)))
        div=b[draws].sum(axis=1)
        v=a[draws].sum(axis=1)[div>0]/div[div>0]
        if len(v): interval=np.quantile(v,[.025,.975]).tolist()
    return dict(n=len(values),dates=len(unique),value=value,ci95=interval)

def metrics(y,p,d=None):
    p=np.clip(p,EPS,1-EPS)
    if d is None: return -(y*np.log(p)+(1-y)*np.log(1-p)),(p-y)**2
    ll=-np.add.reduceat(y*np.log(p),d['starts'])
    br=np.add.reduceat((p-y)**2,d['starts'])/d['n']
    return ll,br

def compare(y,probs,days,d=None):
    scores={k:metrics(y,p,d) for k,p in probs.items()}
    out={}
    for k,(ll,br) in scores.items():
        v={'log_loss':summary_ci(ll,days),'brier':summary_ci(br,days)}
        if k!='price':
            v['delta_ll_vs_price']=summary_ci(ll-scores['price'][0],days)
            v['delta_brier_vs_price']=summary_ci(br-scores['price'][1],days)
        if k=='trend' and 'level' in scores:
            v['delta_ll_vs_level']=summary_ci(ll-scores['level'][0],days)
        out[k]=v
    return out

def pick_stats(y,p,sp,days):
    y=np.asarray(y); p=np.asarray(p); sp=np.asarray(sp)
    priced=sp>1
    return dict(strike=summary_ci(y,days),ae=summary_ci(y,days,p),
                roi_sp=summary_ci((y[priced]*sp[priced]-1),days[priced]),
                sp_priced=int(priced.sum()))

def win_picks(d,probs):
    out={}
    for k,p in probs.items():
        j=np.array([s+np.argmax(p[s:s+n]) for s,n in zip(d['starts'],d['n'])])
        y=d['y'][j]; sp=d['sp'][j]; price=d['price'][j]; market=d['p'][j]
        b={}
        for label,mask in [('all',np.ones(len(j),bool)),('under4',price<4),('4to10',(price>=4)&(price<10)),('10plus',price>=10)]:
            b[label]=pick_stats(y[mask],market[mask],sp[mask],d['days'][mask])
        out[k]=b
    return out

def verdict(m,key,level=False):
    v=m[key]; a=v['delta_ll_vs_price']; b=v['delta_brier_vs_price']
    c=v.get('delta_ll_vs_level')
    positive=a['value']<0 and b['value']<0 and (not level or c['value']<0)
    strong=positive and a['ci95'] is not None and a['ci95'][1]<0 and (not level or c['ci95'] is not None and c['ci95'][1]<0)
    return 'GO_RESEARCH_ONLY' if strong else 'MONITOR' if positive else 'NO_GO'

def momentum(dev,val,key,top):
    a=dataset(dev,key,top); b=dataset(val,key,top)
    if not enough(a) or not enough(b):
        return {'status':'INSUFFICIENT','dev_races':len(a['n']) if a else 0,'val_races':len(b['n']) if b else 0}
    if top:
        def market(d): return np.concatenate([harville(d['p'][s:s+n]) for s,n in zip(d['starts'],d['n'])])
        base_a=logit(market(a)); base_b=logit(market(b))
    else:
        base_a=np.log(a['p']); base_b=np.log(b['p'])
    pred_a={}; pred_b={}
    for label,cols in [('price',[]),('level',[0,1]),('trend',[0,1,2,3])]:
        xa=matrix(a['x'],cols); xb=matrix(b['x'],cols); z=standard_fit(xa)
        x=np.column_stack([base_a,standard(xa,z)]); xx=np.column_stack([base_b,standard(xb,z)])
        if top:
            fit=binaryfit(x,a['y'],1/a['n'][a['idx']])
            pred_a[label]=fit.predict_proba(x)[:,1]; pred_b[label]=fit.predict_proba(xx)[:,1]
        else:
            beta=condfit(x,a); pred_a[label]=softmax(x@beta,a); pred_b[label]=softmax(xx@beta,b)
    def report(d,p):
        if top:
            # Race-weighted binary losses, day-clustered.
            scores={}
            for k,v in p.items():
                ll,br=metrics(d['y'],v)
                scores[k]=(np.add.reduceat(ll,d['starts'])/d['n'],np.add.reduceat(br,d['starts'])/d['n'])
            m={}
            for k,(ll,br) in scores.items():
                m[k]=dict(log_loss=summary_ci(ll,d['days']),brier=summary_ci(br,d['days']))
                if k!='price':
                    m[k].update(delta_ll_vs_price=summary_ci(ll-scores['price'][0],d['days']),delta_brier_vs_price=summary_ci(br-scores['price'][1],d['days']))
                if k=='trend': m[k]['delta_ll_vs_level']=summary_ci(ll-scores['level'][0],d['days'])
        else: m=compare(d['y'],p,d['days'],d)
        return dict(races=len(d['n']),dates=len(set(d['days'])),runners=len(d['y']),
                    position_trend=int(np.isfinite(d['x'][:,2]).sum()),margin_trend=int(np.isfinite(d['x'][:,3]).sum()),metrics=m,
                    picks=None if top else win_picks(d,p))
    da=report(a,pred_a); vb=report(b,pred_b)
    return dict(status=verdict(vb['metrics'],'trend',True),dev=da,validation=vb)

def race_data(races,key,target):
    rows=[]
    for r in races:
        if key not in r['prices']: continue
        price=r['prices'][key]; order=np.argsort(price,kind='stable'); n=len(price)
        if price[order[0]]==price[order[1]] or (target==3 and price[order[2]]==price[order[3]]): continue
        p=1/price; p/=p.sum(); j=order[:target]
        x=r['x']
        def disp(col):
            v=col[np.isfinite(col)]
            return float(v.std()) if len(v)>=2 else 0.
        f=[np.log(n),np.log(price[order[1]]/price[order[0]]),float(-np.dot(p,np.log(p))),disp(x[:,0]),disp(x[:,2]),float(np.isfinite(x[:,0]).mean()),float(np.isfinite(x[:,2]).mean())]
        y=r['win'][j].sum(); sp=r['sp'][j]
        roi=float((r['win'][j]@sp-target)/target) if np.all(sp>1) else np.nan
        rows.append((r['day'],p[j].sum(),y,f,[float(r['cls']==c) for c in CLASSES],roi))
    if not rows: return None
    return dict(days=np.array([r[0] for r in rows]),p=np.array([r[1] for r in rows]),y=np.array([r[2] for r in rows]),x=np.array([r[3] for r in rows]),cls=np.array([r[4] for r in rows]),roi=np.array([r[5] for r in rows]))

def predictability(dev,val,key,target):
    a=race_data(dev,key,target); b=race_data(val,key,target)
    if not enough(a) or not enough(b): return dict(status='INSUFFICIENT',dev_races=len(a['days']) if a else 0,val_races=len(b['days']) if b else 0)
    da={}; vb={}
    for name,cols in [('price',[]),('context',['x']),('class_sensitivity',['x','cls'])]:
        x=np.column_stack([a[c] for c in cols]) if cols else np.empty((len(a['y']),0))
        xx=np.column_stack([b[c] for c in cols]) if cols else np.empty((len(b['y']),0))
        z=standard_fit(x)
        x=np.column_stack([logit(a['p']),standard(x,z)]); xx=np.column_stack([logit(b['p']),standard(xx,z)])
        fit=binaryfit(x,a['y'])
        da[name]=fit.predict_proba(x)[:,1]; vb[name]=fit.predict_proba(xx)[:,1]
    def report(d,p):
        out={}
        for k,v in p.items():
            bands={}
            for label,mask in [('all',np.ones(len(v),bool)),('under35',v<.35),('35to55',(v>=.35)&(v<.55)),('55to75',(v>=.55)&(v<.75)),('75plus',v>=.75)]:
                priced=mask & np.isfinite(d['roi'])
                bands[label]=dict(strike=summary_ci(d['y'][mask],d['days'][mask]),ae=summary_ci(d['y'][mask],d['days'][mask],d['p'][mask]),roi_sp=summary_ci(d['roi'][priced],d['days'][priced]))
            out[k]=bands
        return dict(races=len(d['y']),dates=len(set(d['days'])),metrics=compare(d['y'],p,d['days']),bands=out)
    v=report(b,vb)
    return dict(status=verdict(v['metrics'],'context'),dev=report(a,da),validation=v)

def compact(report):
    out={}
    for source,tests in report['tests'].items():
        out[source]={}
        for test,result in tests.items():
            obj={'status':result['status']}
            if 'validation' in result:
                v=result['validation']; obj.update(races=v['races'],dates=v['dates'])
                obj['metrics']={k:{m:val for m,val in v2.items()} for k,v2 in v['metrics'].items()}
                obj['bands']=v.get('picks') or v.get('bands')
            else: obj.update({k:v for k,v in result.items() if k!='status'})
            out[source][test]=obj
    return dict(source_pin=PIN,coverage=report['coverage'],tests=out)

def selftest():
    p=np.array([.4,.3,.2,.1])
    assert abs(harville(p).sum()-3)<1e-8
    assert feature({'form_source':'krok/betfair','days_since_last':'10','last5_positions':'[1,2,4,null,5]'},'last5_positions',True)[1]>0
    assert feature({'form_source':'krok/betfair','days_since_last':'10','last5_positions':'[1,null,4,5,6]'},'last5_positions',True)==(None,None)
    assert feature({'form_source':'krok/betfair','days_since_last':'0','last5_positions':'[1,2,3]'},'last5_positions',True)==(None,None)
    assert feature({'form_source':'krok/betfair','days_since_last':'3','last5_margins':'[1,2,3]'},'last5_margins',False)[1]>0
    assert summary_ci([1,0],['a','b'])['value']==.5
    assert category('BM 64')=='benchmark'
    print('synthetic checks passed')

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--selftest',action='store_true'); parser.add_argument('--input',type=Path); parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.selftest: selftest(); return
    if not args.input or not args.output: raise ValueError('arguments')
    dev=[]; val=[]; coverage={}; hashes={}
    for year in YEARS:
        rows,counts,digest=load(args.input,year)
        (val if year==2023 else dev).extend(rows); coverage[str(year)]=counts; hashes[str(year)]=digest
    # All specifications fixed before opening data. No validation-dependent model changes.
    result={'source_pin':PIN,'hashes':hashes,'coverage':coverage,'notes':'Retrospective prices and class; no verified pre-jump timestamp, no pure V6 comparator. Gross SP ROI only, SP missing excluded.', 'tests':{}}
    for key in ('SP','scheduled_off_proxy'):
        result['tests'][key]={'momentum_win':momentum(dev,val,key,False),'momentum_top3':momentum(dev,val,key,True),
                              'predictability_favourite':predictability(dev,val,key,1),'predictability_top3':predictability(dev,val,key,3)}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(compact(result),allow_nan=False,separators=(',',':')))

if __name__=='__main__':
    try: main()
    except Exception as exc:
        # No raw data, path, values or exception traceback in the public log.
        print('Research stopped: '+type(exc).__name__,file=sys.stderr)
        sys.exit(1)
