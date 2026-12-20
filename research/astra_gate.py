"""Strict entry for outcome-free A1/A2 coverage. Input is a curated as-of export only."""
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo

from research.astra_indices import Start, features

ZONE = ZoneInfo('Australia/Brisbane')
YEARS = (2020, 2021, 2022)
TARGET = set('race_id day starters roster verified class grade tier going distance benchmark_roster benchmark_verified'.split())
RUNNER = set('id linked scratched complete starts lifetime'.split())
RACE = set('race_id at known official starters verified rows places_verified places_known terms'.split())
ROW = set('id verified scratched completed rank heat placed'.split())


def stamp(s):
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        raise ValueError('naive')
    return d.astimezone(ZONE)


def load(manifest, approved, reader):
    """Approved maps canonical partition names to independently pinned byte digests."""
    allowed = {f'asof/{y}.json' for y in YEARS}
    if not manifest or not set(manifest) <= allowed or manifest != approved:
        raise ValueError('partition')
    jobs = tuple(manifest.items())
    if any(not re.fullmatch('[a-f0-9]{64}', h) for _, h in jobs):
        raise ValueError('pin')
    fields = []
    for path, digest in jobs:
        raw = reader(path)
        if sha256(raw).hexdigest() != digest:
            raise ValueError('digest')
        for f in json.loads(raw):
            if set(f) - TARGET or path != f"asof/{stamp(f['day']).year}.json":
                raise ValueError('scope')
            fields.append(f)
    return fields


def ident(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def race_value(r, horse, target, day, place):
    if r.get('official') is not True:
        return 'unverified_official', None
    if set(r)-RACE or r['verified'] is not True or not ident(r['race_id']):
        return 'identity', None
    if r['race_id'] == target:
        return 'target_leak', None
    try:
        t = stamp(r['at'])
        if t.year not in YEARS or t.date() >= day:
            return 'timestamp', None
    except (KeyError, ValueError, TypeError):
        return 'timestamp', None
    rows = r['rows']
    if (len({a['id'] for a in rows}) != len(rows) or
            any(set(a)-ROW or not ident(a['id']) or a['verified'] is not True for a in rows)):
        return 'identity', None
    if any(type(a['scratched']) is not bool for a in rows):
        return 'scratch_unknown', None
    if any(a['scratched'] and (a.get('completed') is not False or
            any(a.get(k) is not None for k in ('rank','placed','heat'))) for a in rows):
        return 'scratch_conflict', None
    active = {a['id']:a for a in rows if not a['scratched']}
    n = r['starters']
    if type(n) is not int or n < 2 or len(active) != n:
        return 'field_conflict', None
    if horse not in active or active[horse]['completed'] is not True:
        return 'not_completed', None
    if place:
        if (n <= 3 or r.get('terms') != 'exactly_three' or r.get('places_verified') is not True
                or any(type(a.get('placed')) is not bool for a in active.values())
                or sum(a['placed'] for a in active.values()) != 3
                or any(a['placed'] and a['completed'] is not True for a in active.values())):
            return 'place_unverified', None
        return None, int(active[horse]['placed']) - 3/n
    ranks = defaultdict(list)
    for a in active.values():
        p = a.get('rank')
        if p is None:
            if a.get('heat') is not None:
                return 'unresolved_heat', None
            continue
        if type(p) is not int or not 1 <= p <= n or a['completed'] is not True:
            return 'rank_conflict', None
        ranks[p].append(a.get('heat'))
    heats = set()
    for p, ids in ranks.items():
        if len(ids) > 1:
            if (not ident(ids[0]) or len(set(ids)) != 1 or ids[0] in heats
                    or p+len(ids)-1 > n or any(q in ranks for q in range(p+1,p+len(ids)))):
                return 'rank_conflict', None
            heats.add(ids[0])
        elif ids[0] is not None:
            return 'unresolved_heat', None
    if heats:
        return 'verified_heat_excluded', None
    if active[horse].get('rank') is None:
        return 'missing_rank', None
    # The earlier race date is an assumed availability date, not a publication timestamp.
    return None, Start(t.date(), None, active[horse]['rank'], n, official_completed=True)


def history(a, f, mode, conflicts, *, minimum_gap=1):
    if a.get('linked') is not True or not ident(a.get('id')):
        return 'unlinked', None
    if a.get('complete') is not True:
        return 'unverified_history', None
    day = stamp(f['day']).date()
    rows = []
    for r in a['starts']:
        if r['race_id'] == f['race_id']:
            return 'target_leak', None
        try:
            d = stamp(r['at']).date()
        except (ValueError, TypeError, KeyError):
            return 'timestamp', None
        if d.year not in YEARS or d >= day:
            return 'timestamp', None
        if (day-d).days <= 365:
            rows.append((d,r))
    if len(set(d for d,_ in rows)) != len(rows) or len({r['race_id'] for _,r in rows}) != len(rows):
        return 'race_conflict', None
    n = 2 if mode == 'B2' else 4
    if len(rows) < n:
        return 'short_history', None
    values = []
    selected = sorted(rows)[-n:]
    for _,r in selected:
        if r['race_id'] in conflicts:
            return 'race_conflict', None
        reason, x = race_value(r,a['id'],f['race_id'],day,mode!='A')
        if reason:
            return reason, None
        values.append(x)
    if (day - selected[-1][0]).days < minimum_gap:
        return 'minimum_gap', None
    return 'eligible', values


def audit(fields, mode='A', *, minimum_gap=1):
    if minimum_gap not in (1, 3, 7):
        raise ValueError('minimum_gap')
    if mode not in ('A','B4','B2'):
        raise ValueError('mode')
    fields = list(fields)
    counts, dates, matched_dates = defaultdict(Counter), defaultdict(set), defaultdict(set)
    # Never use a later target's records to exclude an earlier decision.
    # Require agreement for copies in the same as-of snapshot.
    replicas, disagreements = {}, defaultdict(set)
    for f in fields:
        snapshot = stamp(f['day'])
        if snapshot.year not in YEARS or set(f)-TARGET:
            raise ValueError('target scope')
        for a in f['roster']:
            if set(a)-RUNNER:
                raise ValueError('runner schema')
            if a.get('scratched') is not False or a.get('linked') is not True:
                continue
            for r in a.get('starts',[]):
                rid = r['race_id']
                if rid == f['race_id']:
                    continue
                try:
                    prior_day = stamp(r['at']).date()
                except (ValueError, TypeError, KeyError):
                    continue
                if prior_day.year not in YEARS or not 1 <= (snapshot.date() - prior_day).days <= 365:
                    continue
                skip = {'placed'} if mode=='A' else {'rank','heat'}
                omit = {'known', 'places_known'}
                if mode == 'A':
                    omit.update({'places_verified', 'terms'})
                body = {k:v for k,v in r.items() if k not in omit}
                body['rows'] = sorted(({k:v for k,v in x.items() if k not in skip}
                                      for x in r['rows']),key=lambda x:str(x.get('id')))
                digest = sha256(json.dumps(body,sort_keys=True).encode()).digest()
                if replicas.setdefault((snapshot,rid),digest) != digest:
                    disagreements[snapshot].add(rid)

    targets = set()
    for f in fields:
        day = stamp(f['day']).date()
        if (set(f)-TARGET or day.year not in YEARS or not ident(f['race_id'])
                or f['race_id'] in targets or any(set(x)-RUNNER for x in f['roster'])):
            raise ValueError('target scope')
        targets.add(f['race_id'])
        active = [x for x in f['roster'] if x.get('scratched') is False]
        n = len(active)
        size = '2-7' if n<8 else '8-11' if n<12 else '12+'
        cls = f.get('class') or 'unknown'
        keys = ['all',str(day.year),'class/'+cls,'size/'+size,f'{day.year}/{cls}/{size}']
        delta = Counter(fields=1,runners=n)
        ids = [x.get('id') for x in f['roster'] if x.get('id') is not None]
        valid = (f['verified'] is True and type(f['starters']) is int and n==f['starters'] and n>=2
                 and len(set(ids))==len(ids) and all(type(x.get('scratched')) is bool for x in f['roster']))
        if not valid:
            delta['invalid_roster'] += 1
        else:
            conflicts = disagreements[stamp(f['day'])]
            admitted = {}
            for a in active:
                reason, vals = history(a,f,mode,conflicts,minimum_gap=minimum_gap)
                delta['linked'] += int(reason!='unlinked')
                delta[reason] += 1
                if vals is not None:
                    admitted[a['id']] = vals
            if len(admitted)==n:
                if mode=='A':
                    features(day,list(admitted),admitted,verified=True)
                delta['eligible_fields'] += 1
                benchmark = f.get('benchmark_roster')
                matched = (f.get('benchmark_verified') is True and isinstance(benchmark, list)
                           and all(ident(h) for h in benchmark) and len(benchmark) == n
                           and set(benchmark) == admitted.keys())
                delta['matched_fields' if matched else 'benchmark_unverified_or_unmatched'] += 1
                for k in keys:
                    dates[k].add(day)
                    if matched:
                        matched_dates[k].add(day)
            else:
                delta['incomplete_fields'] += 1
        for k in keys:
            counts[k].update(delta)
    return {k:dict(v,minimum_gap_days=minimum_gap,eligible_dates=len(dates[k]),matched_dates=len(matched_dates[k])) for k,v in counts.items()}


def coverage(manifest, approved, reader):
    # Only public entry for real audit jobs. The original 18 Dec audit was
    # a synthetic prototype and cannot certify a real population.
    fields = load(manifest, approved, reader)
    modes = ('A', 'B4', 'B2')
    report = {mode: audit(fields, mode) for mode in modes}
    report['sensitivity'] = {f'gap_{gap}_days': {mode: audit(fields, mode, minimum_gap=gap)
                                              for mode in modes} for gap in (3, 7)}
    return report


def enough(report):
    a = report.get('all',{})
    return a.get('minimum_gap_days',1)==1 and a.get('matched_fields',0)>=500 and a.get('matched_dates',0)>=60
