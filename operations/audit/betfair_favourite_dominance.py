import pandas as pd, numpy as np, glob
fr=[]
for f in sorted(glob.glob('/home/claude/bfr/betfair/ANZ_*.csv.gz')):
    d=pd.read_csv(f,usecols=['LOCAL_MEETING_DATE','TRACK','STATE_CODE','RACE_NO','WIN_MARKET_ID','RACE_TYPE','WIN_RESULT','WIN_BSP'])
    d=d[d.STATE_CODE.isin(['NSW','VIC','QLD','SA','WA','TAS','ACT','NT'])]
    d=d[np.isfinite(d.WIN_BSP)&(d.WIN_BSP>1)&(d.WIN_BSP<1000)]
    fr.append(d)
d=pd.concat(fr); d['date']=pd.to_datetime(d.LOCAL_MEETING_DATE,format='mixed',dayfirst=True)
d['ip']=1/d.WIN_BSP; d['N']=d.groupby('WIN_MARKET_ID').ip.transform('size'); d['p']=d.ip/d.groupby('WIN_MARKET_ID').ip.transform('sum')
d=d[d.N>=4]
d=d.sort_values(['WIN_MARKET_ID','p'],ascending=[True,False]); d['rk']=d.groupby('WIN_MARKET_ID').cumcount()
f=d[d.rk==0].copy(); s=d[d.rk==1][['WIN_MARKET_ID','p']].rename(columns={'p':'p2'})
f=f.merge(s,on='WIN_MARKET_ID'); f['gap']=f.p-f.p2; f['rel']=f.p*f.N
f['win']=(f.WIN_RESULT=='WINNER').astype(int); f['ret']=np.where(f.win==1,1+(f.WIN_BSP-1)*0.95,0)-1
f['period']=np.where(f.date<'2024-01-01','2020-23','2024-26')
def ci(g):
    days=g.date.unique(); rng=np.random.default_rng(7); by=g.groupby('date').ret.agg(['sum','size'])
    bs=[]
    for _ in range(300):
        s=by.loc[rng.choice(days,len(days))]; bs.append(s['sum'].sum()/s['size'].sum())
    return f"{g.ret.mean()*100:+.1f}% [{np.percentile(bs,2.5)*100:+.1f},{np.percentile(bs,97.5)*100:+.1f}]"
print('ALL FAVOURITES by field size')
f['fs']=pd.cut(f.N,[3,6,8,10,12,30],labels=['4-6','7-8','9-10','11-12','13+'])
for (per,fs),g in f.groupby(['period','fs'],observed=True):
    print(per,fs,len(g),f"strike {g.win.mean():.3f} implied {g.p.mean():.3f}",ci(g))
print('\nTOP-3 FAVOURITES PER DAY, by ranking rule')
for rule in ['p','gap','rel']:
    top=f.sort_values(rule,ascending=False).groupby('date').head(3)
    for per,g in top.groupby('period'):
        print(rule,per,len(g),f"strike {g.win.mean():.3f} avgBSP {g.WIN_BSP.mean():.2f} median N {g.N.median():.0f}",ci(g))
