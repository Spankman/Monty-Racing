"""QLD full-form ranking vs market ranking with the owner's ladder on real tote dividends (research, 4 Dec 2026).

Form model trained on RQ races before 2026-07-01 (barrier, rider, weight, going, class, last starts,
gear, horse history, jockey/trainer records); tested on QLD races with PuntersEdge dividends from 2026-07-09.
Run: python3 research/p6_qld_full_form_ladder.py
"""
import sys,json,gzip,itertools,numpy as np,pandas as pd
sys.path[:0]=['research','.']
import form_combinations_study as F, market_lab as M, rq_form
from refit_full_history import softmax_by_race, fit, winner_ll
from p4_exotic_returns import settle
from pathlib import Path
from operations import betfair_history_enrichment as bh, connections_rides as cr
store=bh.load_store(Path('/home/claude/history_events.csv.gz').read_bytes()); rides=cr.load(Path('/home/claude/rides.csv.gz').read_bytes())
d=F.dataset('/home/claude/rqsample',store,rides,'betfair')
q=M.qld_bookmaker('/home/claude/rqsample')
feats=[c for c in d.select_dtypes('number').columns if c not in ('race','y','market','sp','market_log','market_rank')]
tr=(d.day<'2026-07-01').to_numpy(); te=(d.day>='2026-07-09').to_numpy()
X=d[feats].to_numpy(float); med=np.nanmedian(X[tr],0); med=np.where(np.isfinite(med),med,0); X=np.where(np.isfinite(X),X,med)
sd=X[tr].std(0); sd[sd==0]=1; Z=(X-X[tr].mean(0))/sd
y=d.y.to_numpy(); m=d.market.to_numpy(); g=pd.factorize(d.race)[0]
uni=1/d.groupby('race').race.transform('size').to_numpy()
gtr=pd.factorize(d.race[tr])[0]
w=fit(Z[tr],uni[tr],y[tr],gtr,300.0); f=softmax_by_race(Z@w,g)
# blend fitted on train
from scipy.optimize import minimize
res=minimize(lambda ab: winner_ll(softmax_by_race(ab[0]*np.log(m[tr])+ab[1]*np.log(f[tr]),gtr),y[tr]).mean(),[1,.1],method='Nelder-Mead'); a,b=res.x
d['form_p']=f; d['blend']=softmax_by_race(a*np.log(m)+b*np.log(f),g)
print('QLD full-form: form-only ll test',round(float(winner_ll(f[te],y[te]).mean()),4),'market',round(float(winner_ll(m[te],y[te]).mean()),4),'blend a,b',round(a,3),round(b,3))
# need horse names & numbers: rebuild names via qld_bookmaker join on day+order? dataset lacks names -> use field_runs order
t=d[te]
lab=M.national('/home/claude/bfdata'); lab=lab[lab.date>='2026-07-09']
bsp={(r.date,r.horse):(r.bsp,r.bb_off) for r in lab.itertuples()}
divs={}
for path in sorted(Path('/home/claude/peres/pe-results').glob('*.json.gz')):
    for race in json.loads(gzip.decompress(path.read_bytes())):
        ex={x['code']:x for x in ((race.get('dividends') or {}).get('exotics') or [])}
        ran=[x for x in race.get('runners') or [] if x.get('status')=='ran']
        if ex and ran: divs[frozenset((race['start_time'][:10],rq_form.fold(x['name'])) for x in ran)]=(ex,{rq_form.fold(x['name']):x['number'] for x in ran})
stats={}
def add(n,st,r):
    s=stats.setdefault(n,[0,0.0,0,[]]); s[0]+=st; s[1]+=r; s[2]+=r>0; s[3].append(r-st)
races=0
for rid,grp in t.groupby('race'):
    key=frozenset((dd,h) for dd,h in zip(grp.day,grp.horse))
    if key not in divs: continue
    ex,numof=divs[key]; races+=1
    pr=[bsp.get((dd,h)) for dd,h in zip(grp.day,grp.horse)]
    if any(p is None for p in pr): continue
    odds=np.array([p[1] for p in pr]); b=np.array([p[0] for p in pr]); yy=grp.y.to_numpy()
    for name,col in (('market','market'),('full-form blend','blend'),('form only','form_p')):
        order=list(np.argsort(-grp[col].to_numpy()))
        c=1
        while c<=3 and odds[order[c-1]]<4: c+=1
        picks=[numof[grp.horse.iloc[i]] for i in order[:c]]
        top=order[0]
        add(name+': win top (BSP)',1,(b[top]-1)*.95+1 if yy[top]==1 else 0)
        if c==1: add(name+': ladder',1,(b[top]-1)*.95+1 if yy[top]==1 else 0)
        else:
            code={2:'QN',3:'TF',4:'FF'}[c]
            if code not in ex: continue
            if code=='QN': add(name+': ladder',1,settle(ex,'QN',picks,False) or 0)
            else:
                cs=list(itertools.permutations(picks,c)); add(name+': ladder',len(cs),sum(settle(ex,code,list(x),True) or 0 for x in cs))
print('QLD dividend races',races)
for n,s in sorted(stats.items()):
    cv=np.array(s[3]); rng=np.random.default_rng(1); bt=[cv[rng.integers(0,len(cv),len(cv))].sum()/s[0] for _ in range(500)]
    print(n, 'bets',len(cv),'units',s[0],'hits',s[2],'ROI',round((s[1]-s[0])/s[0],3),'CI',[round(float(np.percentile(bt,2.5)),3),round(float(np.percentile(bt,97.5)),3)])
