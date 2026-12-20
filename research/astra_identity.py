"""IR coverage only. Same chronological snapshots as the frozen final-starter study."""
from collections import Counter, defaultdict, deque
from research.astra_gate import history, enough
from research.astra_roster import GAPS, MODES
from operations.meeting_names import normal


def usable(value):
    if type(value) not in (str,int):
        return ''
    s=str(value).strip()
    if normal(s) in ('','0','0 0','na','n a','none','unknown','null','nan','missing',
                     'tba','unavailable','not available','trainer','unknown trainer'):
        return ''
    return s


def trainer(value):
    s=normal(usable(value))
    return s if sum(x.isalpha() for x in s)>=3 and not set(s.split()) & {'unknown','tbc','vacant','unnamed','pending'} else ''


def bridge(nodes):
    """Edges require an exact trainer or horse ID within an already matched name."""
    if not nodes:
        return None
    ids={h for h,t in nodes if h}
    if len(ids)>1:
        return None
    if ids and all(h for h,t in nodes):
        return 'horse_id'
    reached={0}
    while True:
        extra={i for i,(h,t) in enumerate(nodes) if i not in reached and any(
            (h and h==nodes[j][0]) or (t and t==nodes[j][1]) for j in reached)}
        if not extra:
            break
        reached.update(extra)
    return 'trainer_supported' if len(reached)==len(nodes) else None


class Reconstruction:
    def __init__(self):
        self.pair={}
        self.sid={}
        self.bad=set()
        self.links=defaultdict(lambda:deque(maxlen=4))
        self.results={m:{g:defaultdict(Counter) for g in GAPS} for m in MODES}
        self.diag=defaultdict(Counter)
        self.dates=set()
        self.current=None
        self.ceiling_days=defaultdict(set)
        self.ambiguous=set()

    def begin(self,d,fields):
        if self.current and d<=self.current:
            raise ValueError('history chronology')
        self.current=d
        self.dates.clear()
        self.ambiguous={f['race_id'] for f in fields if f.get('ambiguous_source')}
        for f in fields:
            for tab,(nm,_),removed,s in f['members']:
                sid=usable(s)
                if removed is not False or not tab or not nm or not sid:
                    continue
                key=(nm,tab)
                other=self.sid.setdefault(sid,key)
                if self.pair.setdefault(key,sid)!=sid or other!=key:
                    self.bad.update((nm,other[0]))

    def close(self,d,fields,good):
        for f in fields:
            if f['race_id'] in good and f['race_id'] not in self.ambiguous:
                for a in f['roster']:
                    self.links[a['name']].append((d,f['race_id'],a))
        for m,g,key in self.dates:
            self.results[m][g][key]['matched_dates']+=1

    def check(self,gate,a,d,f,n):
        nm=a['name']
        if f['race_id'] in self.ambiguous:
            return 'ambiguous_source',False,False
        k=[x for x in gate.by_name[nm] if 1<=(d-x[0]).days<=365]
        b=[x for x in gate.by_market[nm] if 1<=(d-x[0]).days<=365]
        if min(len(k),len(b))<n:
            return ('short_history' if len(k)==len(b) else 'history_mismatch'),False,False
        if any(len({x[0] for x in seq})!=len(seq) for seq in (k,b)):
            return 'duplicate_day',False,False
        k,b=k[-n:],b[-n:]
        evidence=list(self.links[nm])[-n:]
        expected=[x[:2] for x in k]
        if (expected!=[x[:2] for x in b] or expected!=[x[:2] for x in evidence]
                or any(not x[1] or not x[3] or not x[3]['verified'] for x in k)):
            return 'history_mismatch',False,False
        if any(x[1]==f['race_id'] for x in k):
            return 'target_leak',False,False
        ranks=all(any(r['id']==nm and r['rank'] is not None for r in x[3]['rows']) for x in k)
        if len(gate.countries[nm])>1:
            return 'origin_conflict',True,ranks
        ids=gate.identities[nm,'k']
        if len(ids)>1 or any(len(gate.aliases['k',v])!=1 for v in ids):
            return 'horse_id_conflict',True,ranks
        if nm in self.bad:
            return 'selection_conflict',True,ranks
        chain=[x[2] for x in evidence]+[a]
        if any(not usable(r['selection']) or self.pair.get((nm,r['tab']))!=r['selection']
               or self.sid.get(r['selection'])!=(nm,r['tab']) for r in chain):
            return 'selection_unverified',True,ranks
        if any(r['selection']!=y[2] or r['horse']!=x[2] for r,x,y in zip(chain,k,b)):
            return 'source_conflict',True,ranks
        method=bridge([(usable(r['horse']),trainer(r.get('trainer'))) for r in chain])
        if not method:
            return 'no_bridge',True,ranks
        return dict(id=nm,linked=True,complete=True,starts=[x[3] for x in k],method=method),True,ranks

    def field(self,gate,d,f,target,keys,n,modes):
        checked=[self.check(gate,a,d,f,n) for a in f['roster']]
        diag=self.diag[str(d.year)+'_'+str(n)]
        diag['fields']+=1
        diag['aligned_fields']+=int(all(x[1] for x in checked))
        diag['rank_present_fields']+=int(all(x[2] for x in checked))
        diag['aligned_runners']+=sum(x[1] for x in checked)
        diag['rank_present_runners']+=sum(x[2] for x in checked)
        items=[x[0] for x in checked]
        for item in items:
            if isinstance(item,dict):
                diag[item['method']]+=1
        if len(items)==f['size'] and len(items)>=2 and all(isinstance(x,dict) for x in items):
            diag['identity_complete_fields']+=1
            self.ceiling_days[str(d.year)+'_'+str(n)].add(d)
        stable=all(isinstance(x,dict) and x['method']=='horse_id' for x in items)
        for mode in modes:
            reasons=[x if isinstance(x,str) else history(x,target,mode,set())[0] for x in items]
            for gap in GAPS:
                counts=Counter(fields=1,runners=len(items))
                for reason,x in zip(reasons,items):
                    if reason=='eligible' and (d-gate.by_name[x['id']][-1][0]).days<gap:
                        reason='minimum_gap'
                    counts[reason]+=1
                    if reason=='eligible':
                        counts['eligible_'+x['method']]+=1
                ok=counts['eligible']==len(items)==f['size'] and len(items)>=2
                counts['matched_fields' if ok else 'incomplete_fields']+=1
                if ok:
                    counts['all_horse_id_fields' if stable else 'trainer_supported_fields']+=1
                for key in keys:
                    self.results[mode][gap][key].update(counts)
                    if ok:
                        self.dates.add((mode,gap,key))

    def summary(self):
        for mode in MODES:
            for gap,table in self.results[mode].items():
                for k in set(table)|{'all'}:
                    v=table[k]
                    v['minimum_gap_days']=gap
                    for field in ('matched_dates','matched_fields','eligible'):
                        v.setdefault(field,0)
                    if (v['matched_fields']!=v['all_horse_id_fields']+v['trainer_supported_fields']
                            or v['eligible']!=v['eligible_horse_id']+v['eligible_trainer_supported']):
                        raise ValueError('linkage reconciliation')
        for key,c in self.diag.items():
            c['identity_complete_dates']=len(self.ceiling_days[key])
            c.setdefault('identity_complete_fields',0)
        return dict(coverage=self.results,diagnostics=self.diag,
                    size_pass={m:enough(self.results[m][1]) for m in MODES})
