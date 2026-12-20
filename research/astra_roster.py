"""Private reducer. Only anonymous stratum counts leave the extraction job."""
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from research.astra_gate import audit, enough

MODES = ('A','B4','B2')
GAPS = (1,3,7)


def label(d):
    # Calendar carrier for the existing gate, never an observation time.
    return d.isoformat()+'T00:00:00+10:00'


class Gate:
    def __init__(self):
        self.sources = Counter()
        self.history = defaultdict(deque)
        self.names = defaultdict(set)
        self.ids = defaultdict(set)
        self.stats = defaultdict(Counter)
        self.results = {m:{g:defaultdict(Counter) for g in GAPS} for m in MODES}
        self.last = None
        self.bad = set()

    def remember(self,d,p,matched):
        if d!=self.last:
            raise ValueError('day not frozen')
        if not p:
            self.sources['unknown_prior_roster'] += 1
            return
        if p['day']!=str(d):
            raise ValueError('prior date')
        rows = p['rows']
        self.sources['prior_fields'] += 1
        self.sources['official_prior_fields'] += int(p['official'])
        self.sources['verified_three_terms'] += int(p['place_terms'])
        self.sources['prior_runners'] += len(rows)
        self.sources['prior_missing_ranks'] += sum(x['rank'] is None for x in rows)
        self.sources['prior_missing_id'] += sum(not x['id'] for x in rows)
        verified = matched and p['race_id'] not in self.bad
        rec = dict(at=label(d),race_id=p['race_id'],official=p['official'],
                   verified=verified,starters=len(rows),places_verified=p['place_terms'],
                   terms='exactly_three' if p['place_terms'] else None,
                   rows=[dict(id=x['id'],verified=bool(x['id'] and x['name']),scratched=False,
                              completed=x['completed'],rank=x['rank'],heat=x['heat'],
                              placed=x['placed']) for x in rows])
        for x in rows:
            name,h = x['name'],x['id']
            if h:
                self.names[h].add(name)
                self.ids[name].add(h)
            self.history[name].append((d,h,rec,x['rank']))

    def day(self,d,fields):
        if d.year not in (2020,2021,2022) or (self.last and d!=self.last+timedelta(days=1)):
            raise ValueError('calendar')
        self.last = d
        targets = []
        repeated = {k:Counter(f[k] for f in fields) for k in ('market','race_id')}
        self.bad = {k for k,v in repeated['race_id'].items() if v>1}
        seen = Counter(a['name'] for f in fields for a in f['roster'])
        horses = Counter(a['horse'] for f in fields for a in f['roster'] if a['horse'])
        days = defaultdict(set)
        for f in fields:
            n,kind = f['size'],f['kind']
            size = '2-7' if n<8 else '8-11' if n<12 else '12+'
            keys = ('all',str(d.year),'class/'+kind,'size/'+size,f'{d.year}/{kind}/{size}')
            status = f['status']
            if any(f[k] and repeated[k][f[k]]>1 for k in repeated):
                status = 'race_conflict'
            if any(seen[a['name']]>1 or horses[a['horse']]>1 for a in f['roster']):
                status = 'identity_conflict'
                self.bad.add(f['race_id'])
            delta = Counter(fields=1,runners=n)
            delta[status] += 1
            if status in ('declared','final_only'):
                roster = []
                delta['name_tab_links'] += n
                for a in f['roster']:
                    name,h = a['name'],a['horse']
                    hist = self.history[name]
                    while hist and (d-hist[0][0]).days>365:
                        hist.popleft()
                    prior = list(hist)
                    if any(t>=d for t,_,_,_ in prior):
                        raise ValueError('history chronology')
                    linked = bool(h and self.names[h]<={name} and self.ids[name]<={h})
                    delta['stable_links'] += linked
                    delta['short_four_by_name'] += len(prior)<4
                    delta['short_two_by_name'] += len(prior)<2
                    delta['missing_ranks_last_four_by_name'] += sum(x[3] is None for x in prior[-4:])
                    delta['unverified_prior_starts_last_four'] += sum(
                        not x[2]['official'] or not x[2]['verified'] for x in prior[-4:])
                    complete = (a.get('history_count')==len(prior) and all(x[1]==h for x in prior))
                    delta['missing_history_count'] += a.get('history_count') is None
                    delta['history_count_conflict'] += (a.get('history_count') is not None and a['history_count']!=len(prior))
                    roster.append(dict(id=h,linked=linked,complete=complete,scratched=False,
                                       starts=[x[2] for x in prior]))
                if status=='declared':
                    targets.append(dict(day=label(d),race_id=f['race_id'],starters=n,verified=True,
                                        roster=roster,benchmark_roster=[a['id'] for a in roster],
                                        benchmark_verified=True,**{'class':kind}))
            for k in keys:
                self.stats[k].update(delta)
                days[k].add(status)
        for k,states in days.items():
            self.stats[k]['dates'] += 1
            for status in states:
                self.stats[k][status+'_dates'] += 1
        for mode in MODES:
            for gap in GAPS:
                for k,v in audit(targets,mode,minimum_gap=gap).items():
                    v.pop('minimum_gap_days')
                    self.results[mode][gap][k].update(v)

    def summary(self):
        for mode in MODES:
            for g in GAPS:
                table = self.results[mode][g]
                for k in set(self.stats)|{'all'}:
                    for name in ('matched_fields','matched_dates','eligible_fields','eligible_dates'):
                        table[k].setdefault(name,0)
                    table[k]['minimum_gap_days']=g
        return dict(sources=self.sources,rosters=self.stats,coverage=self.results,
                    size_pass={m:enough(self.results[m][1]) for m in MODES})
