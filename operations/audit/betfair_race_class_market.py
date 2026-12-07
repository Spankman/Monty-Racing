import glob, sys, re
import numpy as np, pandas as pd
ROOT=sys.argv[1]
cols=['LOCAL_MEETING_DATE','WIN_MARKET_ID','WIN_MARKET_NAME','TRACK','STATE_CODE','RACE_TYPE','WIN_RESULT','WIN_BSP',
      'PLACE_RESULT','PLACE_BSP','WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN']
d=pd.concat([pd.read_csv(f,usecols=lambda c:c in cols,low_memory=False) for f in sorted(glob.glob(ROOT+'/betfair/ANZ_*.csv.gz'))],ignore_index=True)
d['LOCAL_MEETING_DATE']=pd.to_datetime(d.LOCAL_MEETING_DATE,format='mixed',dayfirst=True).dt.strftime('%Y-%m-%d')
d=d[d.STATE_CODE!='NZ']
rt=d.RACE_TYPE.astype(str).str.strip()
d=d[~rt.str.lower().isin(['hrd','stpl','hurdle','steeplechase'])]
d['win']=(d.WIN_RESULT=='WINNER').astype(int)
g=d.groupby('WIN_MARKET_ID')
good=(g.WIN_RESULT.transform(lambda s:s.isin(['WINNER','LOSER']).all()) & g.WIN_BSP.transform(lambda s:(s>1).all()) &
      g.win.transform('sum').eq(1) & g.win.transform('size').ge(5))
d=d[good].copy()
d['p']=(1/d.WIN_BSP)/d.groupby('WIN_MARKET_ID').WIN_BSP.transform(lambda s:(1/s).sum())
d['rank']=d.groupby('WIN_MARKET_ID').WIN_BSP.rank(method='first')
d['field']=d.groupby('WIN_MARKET_ID').WIN_BSP.transform('size')
d['period']=np.where(d.LOCAL_MEETING_DATE<'2024-01-01','dev','check')
d['ret']=np.where(d.win==1,.95*(d.WIN_BSP-1),-1.)
t=d.RACE_TYPE.astype(str).str.strip().str.replace(' ','')
cls=t.map(lambda x:{'Mdn':'Maiden','CL1':'Class 1','CL2':'Class 2','CL3':'Class 3','CL4':'Class 4-6','CL5':'Class 4-6','CL6':'Class 4-6',
    'Hcap':'Handicap (BM/open)','2yo':'2yo/3yo restricted','3yo':'2yo/3yo restricted','4yo':'2yo/3yo restricted',
    'Listed':'Listed','Grp3':'Group 3','Grp2':'Group 2','Grp1':'Group 1','Qlty':'Quality/Cup/WFA','Cup':'Quality/Cup/WFA','WFA':'Quality/Cup/WFA'}.get(x,'Other/unmapped'))
d['cls']=cls
METRO={'Flemington','Caulfield','Moonee Valley','Sandown','Sandown-Hillside','Sandown-Lakeside','The Valley','Randwick','Royal Randwick','Rosehill',
       'Rosehill Gardens','Canterbury','Warwick Farm','Eagle Farm','Doomben','Morphettville','Morphettville Parks','Ascot','Belmont','Belmont Park'}
dow=pd.to_datetime(d.LOCAL_MEETING_DATE).dt.dayofweek
d['venue']=np.where(d.TRACK.isin(METRO),np.where(dow==5,'Metro track, Saturday','Metro track, midweek/other'),'Non-metro track')
d['fband']=pd.cut(d.field,[0,8,11,30],labels=['<=8 runners','9-11','12+'])
def ci(x,col='ret',n=400,seed=1):
    gg=x.groupby('LOCAL_MEETING_DATE')[col].agg(['sum','count']); s=gg['sum'].values; c=gg['count'].values
    if len(gg)<10: return np.nan,np.nan
    r=np.random.default_rng(seed); o=[]
    for _ in range(n):
        i=r.integers(0,len(gg),len(gg)); o.append(s[i].sum()/c[i].sum())
    return np.percentile(o,2.5),np.percentile(o,97.5)
def block(name,key):
    print(f'\n=== {name} === races | fav win% | fav A/E | fav ROI [95%] | $10+ A/E | $10+ ROI [95%] | firm A/E | drift A/E')
    for per in ['dev','check']:
        for k,x in d[d.period==per].groupby(key,observed=True):
            races=x.WIN_MARKET_ID.nunique()
            if races<300: continue
            f=x[x['rank']==1]; r=x[x.WIN_BSP>=10]
            m=np.log(x.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN/x.WIN_BSP)
            fi=x[m>0.05]; dr=x[m<-0.05]
            a,b=ci(f); c,e=ci(r)
            print(f'{per:5} {str(k):28} {races:6} | {f.win.mean():5.1%} | {f.win.sum()/f.p.sum():.3f} | {f.ret.mean():+6.1%} [{a:+.1%},{b:+.1%}] | '
                  f'{r.win.sum()/r.p.sum():.3f} | {r.ret.mean():+6.1%} [{c:+.1%},{e:+.1%}] | {fi.win.sum()/fi.p.sum():.3f} | {dr.win.sum()/dr.p.sum():.3f}')
print('races',d.WIN_MARKET_ID.nunique(),'| class mapping coverage:',(d.drop_duplicates('WIN_MARKET_ID').cls!='Other/unmapped').mean().round(4))
block('RACE CLASS','cls'); block('VENUE TIER','venue'); block('FIELD SIZE','fband')
