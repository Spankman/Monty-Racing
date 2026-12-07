import glob, sys, gzip
import numpy as np, pandas as pd
from collections import defaultdict
ROOT=sys.argv[1]
cols=['TRACK','PLACE_WEIGHTED_AVERAGE_PRICE_TAKEN','LOCAL_MEETING_DATE','WIN_MARKET_ID','RACE_TYPE','WIN_RESULT','WIN_BSP','PLACE_RESULT','PLACE_BSP',
      'WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN','WIN_PREPLAY_MAX_PRICE_TAKEN','WIN_PREPLAY_VOLUME','BEST_AVAIL_BACK_AT_SCHEDULED_OFF','STATE_CODE']
fs=sorted(glob.glob(ROOT+'/betfair/ANZ_Thoroughbreds_*.csv.gz'))
d=pd.concat([pd.read_csv(f,usecols=lambda c:c in cols,low_memory=False) for f in fs],ignore_index=True)
d['LOCAL_MEETING_DATE']=pd.to_datetime(d.LOCAL_MEETING_DATE,format='mixed',dayfirst=True).dt.strftime('%Y-%m-%d')
d=d[~d.STATE_CODE.isin(['NZ'])]
d=d[~d.RACE_TYPE.astype(str).str.strip().str.lower().isin(['hrd','stpl','hurdle','steeplechase'])]
d['win']=(d.WIN_RESULT=='WINNER').astype(int)
ok=d.groupby('WIN_MARKET_ID').apply(lambda g:(g.WIN_RESULT.isin(['WINNER','LOSER']).all() and (g.WIN_BSP>1).all() and g.win.sum()==1 and len(g)>=5),include_groups=False)
d=d[d.WIN_MARKET_ID.isin(ok[ok].index)].copy()
d['pinv']=1/d.WIN_BSP
d['p']=d.pinv/d.groupby('WIN_MARKET_ID').pinv.transform('sum')
d['rank']=d.groupby('WIN_MARKET_ID').WIN_BSP.rank(method='first')
d['period']=np.where(d.LOCAL_MEETING_DATE<'2024-01-01','develop 2020-23','check 2024-26')
d['day']=d.LOCAL_MEETING_DATE
wap=d.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN
d['m']=np.log(wap/d.WIN_BSP)   # >0: price shortened from the pre-play average into BSP (firmed late)
d.loc[~(wap>1),'m']=np.nan
def boot(sub,val,n=500,seed=1):
    g=sub.groupby('day')[val].agg(['sum','count']); s=g['sum'].values; c=g['count'].values; rng=np.random.default_rng(seed); k=len(g)
    if k<5: return (np.nan,np.nan)
    outs=[]
    for _ in range(n):
        i=rng.integers(0,k,k); outs.append(s[i].sum()/c[i].sum())
    return np.percentile(outs,2.5),np.percentile(outs,97.5)
print('races',d.WIN_MARKET_ID.nunique(),'runners',len(d),'months',len(fs))
d['bsp_ret']=np.where(d.win==1,0.95*(d.WIN_BSP-1),-1.0)
bins=[-9,-0.20,-0.05,0.05,0.20,9]; labels=['big drift','drift','steady','firm','big firm']
d['mb']=pd.cut(d.m,bins,labels=labels)
for seg,mask in []:
    print(f'\n== {seg}: late move (pre-play average -> BSP) | wins vs BSP-expected | ROI backing at BSP, 5% commission')
    for per in ['develop 2020-23','check 2024-26']:
        s=d[mask & (d.period==per)]
        for lab in labels:
            x=s[s.mb==lab]
            if len(x)<200: continue
            ae=x.win.sum()/x.p.sum(); lo,hi=boot(x,'bsp_ret')
            print(f'  {per:16} {lab:9} n={len(x):7} A/E={ae:.3f} ROI={x.bsp_ret.mean():+.1%} [{lo:+.1%},{hi:+.1%}]')
# PLACE OVERLAYS (Harville from win BSP vs place BSP)
def harville_top(p,k):
    n=len(p); out=np.zeros(n)
    def rec(prob,used,depth):
        if depth==k: return
        rest=1-sum(p[j] for j in used)
        for i in range(n):
            if i in used or rest<=0: continue
            q=prob*p[i]/rest; out[i]+=q; rec(q,used|{i},depth+1)
    rec(1.0,frozenset(),0); return out
pl=d[d.PLACE_RESULT.isin(['WINNER','LOSER']) & (d.PLACE_BSP>1) & np.isfinite(d.PLACE_BSP) & (d.PLACE_BSP<1000)]
a=pl.groupby('WIN_MARKET_ID').size(); b=d.groupby('WIN_MARKET_ID').size()
keep=[m for m in a.index if a[m]==b[m]]
pl=pl[pl.WIN_MARKET_ID.isin(keep)].copy()
rows=[]
for mid,g in pl.groupby('WIN_MARKET_ID'):
    k=int((g.PLACE_RESULT=='WINNER').sum())
    if k not in (2,3) or len(g)>14: continue
    P1=harville_top(g.p.values,k)
    bb=g.BEST_AVAIL_BACK_AT_SCHEDULED_OFF.values
    pre=None
    if np.all(bb>1) and np.all(np.isfinite(bb)):
        q=(1/bb)/np.sum(1/bb); pre=harville_top(q,k)
    for j,(idx,r) in enumerate(g.iterrows()):
        rows.append((r.RACE_TYPE,r.TRACK,r.day,r.period,P1[j],pre[j] if pre is not None else np.nan,r.PLACE_BSP,r.PLACE_WEIGHTED_AVERAGE_PRICE_TAKEN,int(r.PLACE_RESULT=='WINNER'),r.WIN_BSP,len(g)))
P=pd.DataFrame(rows,columns=['rtype','track','day','period','pp','pp_pre','pbsp','pwap','placed','wbsp','field'])
P['ret']=np.where(P.placed==1,0.95*(P.pbsp-1),-1.0)
P['ratio_final']=P.pp*P.pbsp
P['ratio_pre']=P.pp_pre*P.pwap
def show(name,col):
    print(f'\n== {name}')
    for per in ['develop 2020-23','check 2024-26']:
        s=P[(P.period==per)&P[col].notna()]
        print(f'  {per}: all place bets n={len(s)} ROI={s.ret.mean():+.1%}')
        for th in [1.10,1.20,1.30,1.50]:
            x=s[s[col]>th]; lo,hi=boot(x,'ret')
            print(f'  {per:16} value>{th:.2f}: n={len(x):7} placed={x.placed.mean():.1%} avg place BSP={x.pbsp.mean():.2f} ROI={x.ret.mean():+.1%} [{lo:+.1%},{hi:+.1%}]')
CLS={'Mdn':'Maiden','CL1':'Class','CL2':'Class','CL3':'Class','CL4':'Class','CL5':'Class','CL6':'Class','Hcap':'Handicap','2yo':'Age-restricted','3yo':'Age-restricted','Listed':'Stakes/Quality','Grp1':'Stakes/Quality','Grp2':'Stakes/Quality','Grp3':'Stakes/Quality','Qlty':'Stakes/Quality','Cup':'Stakes/Quality','WFA':'Stakes/Quality'}
P['cls']=P.rtype.astype(str).str.replace(' ','').map(CLS).fillna('Other')
for per in ['develop 2020-23','check 2024-26']:
    for k,x in P[(P.period==per)&(P.ratio_final>1.2)].groupby('cls'):
        lo,hi=boot(x,'ret'); print(f'CLASS {per} {k:15} n={len(x):6} ROI={x.ret.mean():+.1%} [{lo:+.1%},{hi:+.1%}]')
show('A. OPTIMISTIC: decision on final win BSP x final place BSP; bet at place BSP','ratio_final')
show('B. REALISTIC-ish: decision on win best-back at scheduled off x place pre-play average; bet at place BSP','ratio_pre')
x=P[(P.ratio_pre>1.2)]
print('\nB value>1.20 by win-price band (both periods):')
for lo_,hi_ in [(1,4),(4,10),(10,30),(30,1e9)]:
    y=x[(x.wbsp>=lo_)&(x.wbsp<hi_)]
    for per in ['develop 2020-23','check 2024-26']:
        z=y[y.period==per]
        if len(z)>100: print(f'  win ${lo_:.0f}-{hi_:.0f} {per}: n={len(z)} ROI={z.ret.mean():+.1%}')
