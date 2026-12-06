"""IDEA-009 feasibility audit: quote age, price movement between captures, selection price drift (no provider calls).

Run inside a checkout of the private archive: python research/idea009_price_robustness_audit.py 2026-12-05
"""
import json, subprocess, statistics as st, math, collections, sys
from datetime import datetime
ref='origin/monty-operational-private-results'; day=sys.argv[1] if len(sys.argv)>1 else '2026-12-05'
def git(p):
    r=subprocess.run(['git','show',f'{ref}:{p}'],capture_output=True); return r.stdout if r.returncode==0 else None
def ts(x): return datetime.fromisoformat(str(x).replace('Z','+00:00'))
runs=subprocess.run(['git','ls-tree','--name-only',f'{ref}:runs/{day}'],capture_output=True,text=True).stdout.split()
timeline=collections.defaultdict(list)   # (meeting,race,number) -> [(captured, odds, age_s, start)]
selections=[]
for run in runs:
    raw=git(f'runs/{day}/{run}/forecast.json')
    if not raw: continue
    f=json.loads(raw)
    for r in f['races']:
        m=(r.get('models') or {}).get('V6') or {}
        if m.get('status')!='SCORED': continue
        cap=ts(r['captured_at']); start=ts(r['scheduled_start'])
        age=(cap-ts(r['price_observed_at'])).total_seconds() if r.get('price_observed_at') else None
        for x in m.get('ranked_runners') or []:
            o=x.get('odds') or x.get('price')
            if o: timeline[(r['meeting'],str(r['race']),str(x.get('number')))].append((cap,float(o),age,start,x.get('probability') or x.get('model_probability')))
    rec=git(f'runs/{day}/{run}/receipt.json')
    if rec:
        rc=json.loads(rec)
        for kind,key in (('best','daily_best_bet_tracking'),('roughie','daily_roughie_tracking')):
            for s in (rc.get(key) or {}).get('V6') or []:
                num=s.get('primary_number') or s.get('number')
                selections.append((kind,s['meeting'],str(s['race']),str(num),ts(rc['captured_at']),float(s.get('primary_odds') or s.get('odds') or 0)))
ages=[a for v in timeline.values() for (_,_,a,_,_) in v if a is not None]
print('captures/runner timeline entries',sum(len(v) for v in timeline.values()),'runners',len(timeline))
print('quote age at capture (s): median %.0f p90 %.0f max %.0f'%(st.median(ages),sorted(ages)[int(.9*len(ages))],max(ages)))
# price change from a capture to the LAST capture before the jump
def last_before(v): 
    v=sorted(v); return v[-1]
moves=[];by_band=collections.defaultdict(list)
for k,v in timeline.items():
    v=sorted(v)
    if len(v)<2: continue
    first,last=v[0],v[-1]
    if (last[0]-first[0]).total_seconds()<900: continue
    ch=math.log(last[1]/first[1]); moves.append(ch)
    band='<$4' if first[1]<4 else '$4-10' if first[1]<10 else '$10+'
    by_band[band].append(ch)
print('runners with >=15 min between first and last capture:',len(moves))
for b,c in sorted(by_band.items()):
    sh=sum(1 for x in c if x< -0.05)/len(c); dr=sum(1 for x in c if x>0.05)/len(c)
    print(f'  {b}: n={len(c)} median log-change {st.median(c):+.3f}; shortened >5% {sh:.0%}, drifted >5% {dr:.0%}')
# selections: price at selection vs last capture before the jump
seen=set();sel=[]
for kind,mt,rc_,num,cap,odds in selections:
    k=(kind,mt,rc_,num)
    if k in seen or not odds: continue
    seen.add(k)
    v=sorted(timeline.get((mt,rc_,num),[]))
    later=[x for x in v if x[0]>cap]
    if later: sel.append((kind,odds,later[-1][1],(later[-1][0]-cap).total_seconds()/60))
for kind in ('best','roughie'):
    s=[x for x in sel if x[0]==kind]
    if s:
        ch=[math.log(b/a) for _,a,b,_ in s]
        print(f'{kind} selections re-priced later: n={len(s)}, median gap {st.median([g for *_,g in s]):.0f} min, median log-change {st.median(ch):+.3f}, worse(shorter) {sum(1 for c in ch if c<-0.02)/len(s):.0%}, better {sum(1 for c in ch if c>0.02)/len(s):.0%}')
