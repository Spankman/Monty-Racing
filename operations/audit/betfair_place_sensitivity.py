import glob, sys
import numpy as np, pandas as pd
ROOT=sys.argv[1]
cols=['LOCAL_MEETING_DATE','WIN_MARKET_ID','RACE_TYPE','STATE_CODE','WIN_RESULT','WIN_BSP','PLACE_RESULT','PLACE_BSP','PLACE_BSP_VOLUME',
      'PLACE_WEIGHTED_AVERAGE_PRICE_TAKEN','PLACE_PREPLAY_VOLUME','WIN_BSP_VOLUME']
d=pd.concat([pd.read_csv(f,usecols=lambda c:c in cols,low_memory=False) for f in sorted(glob.glob(ROOT+'/betfair/ANZ_*.csv.gz'))],ignore_index=True)
d['LOCAL_MEETING_DATE']=pd.to_datetime(d.LOCAL_MEETING_DATE,format='mixed',dayfirst=True).dt.strftime('%Y-%m-%d')
d=d[d.STATE_CODE!='NZ']; rt=d.RACE_TYPE.astype(str).str.strip().str.replace(' ','')
d=d[~rt.str.lower().isin(['hrd','stpl','hurdle','steeplechase'])].copy()
d['win']=(d.WIN_RESULT=='WINNER').astype(int)
g=d.groupby('WIN_MARKET_ID')
ok=(g.WIN_RESULT.transform(lambda s:s.isin(['WINNER','LOSER']).all()) & g.WIN_BSP.transform(lambda s:(s>1).all()) & g.win.transform('sum').eq(1)
    & g.PLACE_RESULT.transform(lambda s:s.isin(['WINNER','LOSER']).all()) & g.PLACE_BSP.transform(lambda s:((s>1)&np.isfinite(s)&(s<1000)).all())
    & g.win.transform('size').between(5,14))
d=d[ok].copy()
d['p']=(1/d.WIN_BSP)/d.groupby('WIN_MARKET_ID').WIN_BSP.transform(lambda s:(1/s).sum())
d['k']=d.groupby('WIN_MARKET_ID').PLACE_RESULT.transform(lambda s:(s=='WINNER').sum())
d=d[d.k.isin([2,3])]
def harville_top(p,k):
    n=len(p); out=np.zeros(n)
    def rec(prob,used,depth):
        if depth==k: return
        rest=1-sum(p[j] for j in used)
        for i in range(n):
            if i in used or rest<=0: continue
            q=prob*p[i]/rest; out[i]+=q; rec(q,used|{i},depth+1)
    rec(1.0,frozenset(),0); return out
pp=np.zeros(len(d)); pos=0
for _,gg in d.groupby('WIN_MARKET_ID',sort=False):
    n=len(gg); pp[pos:pos+n]=harville_top(gg.p.values,int(gg.k.iloc[0])); pos+=n
d=d.sort_index() if False else d
d=d.loc[[i for _,gg in d.groupby('WIN_MARKET_ID',sort=False) for i in gg.index]]
d['pp']=pp
d['placed']=(d.PLACE_RESULT=='WINNER').astype(int)
d['period']=np.where(d.LOCAL_MEETING_DATE<'2024-01-01','2020-23','2024-26')
t=d.RACE_TYPE.astype(str).str.strip().str.replace(' ','')
d['cls']=t.map({'Mdn':'Maiden','Hcap':'Handicap','CL1':'Class','CL2':'Class','CL3':'Class','CL4':'Class','CL5':'Class','CL6':'Class',
                'Listed':'Listed/Group','Grp1':'Listed/Group','Grp2':'Listed/Group','Grp3':'Listed/Group','2yo':'Age-restricted','3yo':'Age-restricted'}).fillna('Other')
d['ratio']=d.pp*d.PLACE_BSP
def roi(x,price,comm):
    r=np.where(x.placed==1,(1-comm)*(price-1),-1.0); return r
def ci(x,r,n=400):
    df=pd.DataFrame({'day':x.LOCAL_MEETING_DATE.values,'r':r}); gg=df.groupby('day').r.agg(['sum','count']); s=gg['sum'].values; c=gg['count'].values
    rng=np.random.default_rng(1); o=[]
    for _ in range(n):
        i=rng.integers(0,len(gg),len(gg)); o.append(s[i].sum()/c[i].sum())
    return np.percentile(o,2.5),np.percentile(o,97.5)
sel=d[d.ratio>1.2]
print('races',d.WIN_MARKET_ID.nunique(),'place bets',len(d),'signals >1.20',len(sel))
print('\n1) Commission and price slippage (price obtained = place BSP x (1 - slip))')
for comm in [0.05,0.07,0.10]:
    for slip in [0,0.05,0.10]:
        out=[]
        for per in ['2020-23','2024-26']:
            x=sel[sel.period==per]; r=roi(x,1+(x.PLACE_BSP-1)*(1-slip),comm); lo,hi=ci(x,r); out.append(f'{per} {r.mean():+.1%} [{lo:+.1%},{hi:+.1%}]')
        print(f'  commission {comm:.0%} slip {slip:.0%}: '+' | '.join(out))
print('\n2) Liquidity: place BSP matched volume on the runner (A$)')
for lo_,hi_ in [(0,50),(50,200),(200,1000),(1000,1e9)]:
    x=sel[(sel.PLACE_BSP_VOLUME>=lo_)&(sel.PLACE_BSP_VOLUME<hi_)]
    out=[]
    for per in ['2020-23','2024-26']:
        y=x[x.period==per]
        if len(y)>200: r=roi(y,y.PLACE_BSP,0.05); a,b=ci(y,r); out.append(f'{per} n={len(y)} {r.mean():+.1%} [{a:+.1%},{b:+.1%}]')
    print(f'  ${lo_:.0f}-{hi_:.0f}: '+' | '.join(out))
print('\n3) Value threshold sweep (5% commission)')
for th in [1.10,1.15,1.20,1.25,1.30,1.40]:
    out=[]
    for per in ['2020-23','2024-26']:
        y=d[(d.ratio>th)&(d.period==per)]; r=roi(y,y.PLACE_BSP,0.05); a,b=ci(y,r); out.append(f'{per} n={len(y)} {r.mean():+.1%} [{a:+.1%},{b:+.1%}]')
    print(f'  >{th:.2f}: '+' | '.join(out))
print('\n4) Class (value >1.20, 5%)')
for k,x in sel.groupby('cls'):
    out=[]
    for per in ['2020-23','2024-26']:
        y=x[x.period==per]
        if len(y)>150: r=roi(y,y.PLACE_BSP,0.05); a,b=ci(y,r); out.append(f'{per} n={len(y)} {r.mean():+.1%} [{a:+.1%},{b:+.1%}]')
    print(f'  {k:15} '+' | '.join(out))
print('\n5) Place-price band of the signal (value >1.20)')
for lo_,hi_ in [(1,2),(2,4),(4,10),(10,1e9)]:
    x=sel[(sel.PLACE_BSP>=lo_)&(sel.PLACE_BSP<hi_)]; out=[]
    for per in ['2020-23','2024-26']:
        y=x[x.period==per]
        if len(y)>150: r=roi(y,y.PLACE_BSP,0.05); a,b=ci(y,r); out.append(f'{per} n={len(y)} {r.mean():+.1%} [{a:+.1%},{b:+.1%}]')
    print(f'  place ${lo_:.0f}-{hi_:.0f}: '+' | '.join(out))
