"""Separate final-field replay. Retain two independent histories and release counts only."""
from collections import Counter, defaultdict, deque
from datetime import timedelta
from research.astra_gate import history, enough
from research.astra_evidence import Evidence
from research.astra_identity import Reconstruction
from research.astra_roster import GAPS, MODES, label


def cells():
    return defaultdict(Counter)


def observe(stats, year, key, n=1):
    stats[str(year)][key] += n


def inspect_field(stats, day, group, race, status):
    c = stats[str(day.year)]
    c['markets'] += 1
    c['selection_ids'] += sum(bool(x[3]) for x in group)
    c['market_rows'] += len(group)
    if not race:
        return
    if status=='field_mismatch':
        k = {x.get('tab_number') for x in race.get('runners') or [] if not x.get('is_scratched')}
        b = sum(x[2] is False for x in group)
        c['krok_larger' if len(k)>b else 'market_larger' if b>len(k) else 'tab_set_diff'] += 1
    for x in race.get('runners') or []:
        for field in ('horse_id','horseId','runner_id','selection_id','horse_code','is_scratched'):
            c['runner_'+field] += x.get(field) is not None


def inspect_prior(stats,day,r):
    # Run only when closing a day for use by a later target. Never emit source values.
    c = stats[str(day.year)]
    for key in ('official','is_official','result_status','race_status','status','paid_places',
                'places_verified','number_of_places','results_final','is_resulted'):
        c['prior_'+key] += r.get(key) is not None
    for key in ('status','race_status','result_status'):
        value = str(r.get(key) or '').strip().lower()
        if value in ('official','final','resulted','closed','completed','abandoned','interim'):
            c['prior_'+key+'_'+value] += 1
    for x in r.get('runners') or []:
        for key in ('placed','is_placed','completed','finish_position','dead_heat_group'):
            c['prior_runner_'+key] += x.get(key) is not None


class Final:
    def __init__(self):
        self.ir = Reconstruction()
        self.schema = cells()
        self.evidence = Evidence()
        self.by_name = defaultdict(lambda: deque(maxlen=5))
        self.by_market = defaultdict(lambda: deque(maxlen=5))
        self.identities = defaultdict(set)
        self.aliases = defaultdict(set)
        self.countries = defaultdict(set)
        self.results = {m:{g:cells() for g in GAPS} for m in MODES}
        self.last = None
        self.used = set()

    def bind(self,n,source,value,country=''):
        if country:
            self.countries[n].add(country)
        if value:
            self.identities[n,source].add(value)
            self.aliases[source,value].add(n)

    def remember(self,d,p,raw,accepted):
        from research.astra_extract import name, ident
        if self.last!=d or (p and p['day']!=str(d)):
            raise ValueError('history chronology')
        inspect_prior(self.schema,d,raw)
        if not p:
            for x in raw.get('runners') or []:
                nm,origin=name(x.get('name'))
                self.bind(nm,'k',ident(x.get('horse_id')),origin)
                self.by_name[nm].append((d,'','',None))
            return
        observe(self.schema,d.year,'verified_official_prior',int(p['official']))
        observe(self.schema,d.year,'official_flag_rejected',int(not p['official'] and
            str(raw.get('result_status') or '').strip().lower()=='official'))
        rows=p['rows']
        record=dict(race_id=p['race_id'],at=label(d),verified=accepted,official=p['official'],
                    starters=len(rows),places_verified=p['place_terms'],
                    terms='exactly_three' if p['place_terms'] else None,
                    rows=[dict(id=x['name'],verified=bool(x['name']),scratched=False,
                               completed=x['completed'],rank=x['rank'],placed=x['placed'],heat=x['heat'])
                          for x in rows])
        for x in rows:
            nm=x['name']
            self.bind(nm,'k',x['id'],x.get('origin',''))
            self.by_name[nm].append((d,p['race_id'],x['id'],record))

    def check(self,a,d,f,n):
        nm=a['name']
        k=[x for x in self.by_name[nm] if (d-x[0]).days<=365]
        b=[x for x in self.by_market[nm] if (d-x[0]).days<=365]
        if any(t>=d for t,*_ in k+b):
            raise ValueError('history chronology')
        if len(self.countries[nm])>1:
            return 'origin_conflict'
        for source in ('b','k'):
            values=self.identities[nm,source]
            if len(values)>1 or any(len(self.aliases[source,v])!=1 for v in values):
                return 'id_conflict'
        if min(len(k),len(b))<n:
            return 'short_history' if len(k)==len(b) else 'history_mismatch'
        for seq in (k,b):
            if len({x[0] for x in seq})!=len(seq):
                return 'duplicate_day'
        k,b=k[-n:],b[-n:]
        if ([x[:2] for x in k]!=[x[:2] for x in b] or
                any(not x[1] or not x[3] or not x[3]['verified'] for x in k)):
            return 'history_mismatch'
        if not any(v and all(x[2]==v for x in seq)
                   for v,seq in ((a['horse'],k),(a['selection'],b))):
            return 'unstable_id'
        if any(x[1]==f['race_id'] for x in k):
            return 'target_leak'
        return dict(id=nm,linked=True,complete=True,starts=[x[3] for x in k])

    def day(self,d,fields):
        if d.year not in (2020,2021,2022) or (self.last and d!=self.last+timedelta(days=1)):
            raise ValueError('calendar')
        self.last=d
        self.ir.begin(d,fields)
        self.evidence.market(d,fields)
        counts=Counter()
        for f in fields:
            for _,(nm,origin),removed,sid in f['members']:
                if removed is not True:
                    counts[nm]+=1
                    self.bind(nm,'b',sid,origin)
            for a in f['roster']:
                self.bind(a['name'],'k',a['horse'],a.get('origin',''))
        good=set()
        repeated={key:Counter(f[key] for f in fields) for key in ('race_id','market')}
        dates=set()
        for f in fields:
            rid=f['race_id']
            if f['status'] not in ('declared','final_only') or any(
                    repeated[key][f[key]]!=1 for key in repeated):
                continue
            if rid in self.used:
                observe(self.schema,d.year,'reused_race_id')
                continue
            if any(counts[a['name']]!=1 for a in f['roster']):
                observe(self.schema,d.year,'ambiguous_target')
                continue
            self.evidence.conflicts(d,f['roster'],self)
            good.add(rid)
            size='2-7' if f['size']<8 else '8-11' if f['size']<12 else '12+'
            keys=('all',str(d.year),'class/'+f['kind'],'size/'+size,f"{d.year}/{f['kind']}/{size}")
            target=dict(day=label(d),race_id=rid)
            for n,modes in ((4,('A','B4')),(2,('B2',))):
                self.ir.field(self,d,f,target,keys,n,modes)
                checks=[self.check(a,d,f,n) for a in f['roster']]
                tag='last_'+str(n)+'_'
                aligned=[x for x in checks if isinstance(x,dict)]
                observe(self.schema,d.year,tag+'aligned_runners',len(aligned))
                observe(self.schema,d.year,tag+'aligned_fields',int(len(aligned)==len(checks)))
                available=sum(all(any(row['id']==x['id'] and row['rank'] is not None
                                  for row in r['rows']) for r in x['starts']) for x in aligned)
                observe(self.schema,d.year,tag+'rank_present_runners',available)
                observe(self.schema,d.year,tag+'rank_present_fields',int(available==len(checks)))
                for mode in modes:
                    reasons=[x if isinstance(x,str) else history(x,target,mode,set())[0] for x in checks]
                    for gap in GAPS:
                        delta=Counter(fields=1,runners=len(checks))
                        for reason,x in zip(reasons,checks):
                            if reason=='eligible' and (d-self.by_name[x['id']][-1][0]).days<gap:
                                reason='minimum_gap'
                            delta[reason]+=1
                        complete=delta['eligible']==len(checks)==f['size'] and len(checks)>=2
                        delta['matched_fields' if complete else 'incomplete_fields']+=1
                        for key in keys:
                            self.results[mode][gap][key].update(delta)
                            if complete:
                                dates.add((mode,gap,key))
        for m,g,key in dates:
            self.results[m][g][key]['matched_dates']+=1
        for f in fields:
            for _,(nm,_),removed,sid in f['members']:
                if removed is not True:
                    self.by_market[nm].append((d,f['race_id'] if f['race_id'] in good else '',sid))
        self.ir.close(d,fields,good)
        self.used.update(f['race_id'] for f in fields if f['race_id'])
        return good

    def summary(self):
        conflicts=sum(c['conflict_total'] for c in self.evidence.years.values())
        if any(table[1]['all']['id_conflict']!=conflicts for table in self.results.values()):
            raise ValueError('identity reconciliation')
        for tables in self.results.values():
            for g,table in tables.items():
                for key in set(table)|{'all'}:
                    table[key]['minimum_gap_days']=g
                    for k in ('matched_fields','matched_dates'):
                        table[key].setdefault(k,0)
        return dict(reconstructed=self.ir.summary(),schema=self.schema,coverage=self.results,evidence=self.evidence.summary(),
                    size_pass={m:enough(self.results[m][1]) for m in MODES})
