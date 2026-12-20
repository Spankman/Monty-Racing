"""Aggregate A1/A2 eligibility for pinned development-only, outcome-free target fields."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import PurePosixPath
import re
from zoneinfo import ZoneInfo

from research.astra_indices import Start, features

YEARS = {2020, 2021, 2022}
TARGET_KEYS = {'day', 'timezone', 'race_id', 'roster_verified', 'roster', 'history',
               'race_class', 'benchmark_grade', 'meeting_tier', 'track_condition', 'distance',
               'benchmark_roster', 'benchmark_roster_verified', 'decision_at'}


@dataclass(frozen=True)
class Partition:
    path: str
    year: int
    digest: str
    schema: str = 'astra-outcome-free.v1'


def audit_partitions(partitions, reader, *, verified_manifest=False, gap=1):
    """Validate the entire manifest before the first reader call, then verify each byte digest."""
    if verified_manifest is not True:
        raise ValueError('Independently verified development manifest required')
    descriptors = tuple(partitions)
    if not descriptors:
        raise ValueError('Empty manifest')
    seen = set()
    for part in descriptors:
        if not isinstance(part, Partition) or type(part.year) is not int or part.year not in YEARS:
            raise ValueError('Forbidden development partition')
        path = PurePosixPath(part.path)
        if (path.is_absolute() or '..' in path.parts or path.as_posix() != part.path
                or not re.fullmatch(rf'astra-development/{part.year}/[a-zA-Z0-9_-]+\.json', part.path)
                or part.schema != 'astra-outcome-free.v1'
                or not re.fullmatch(r'[a-f0-9]{64}', part.digest) or part.path in seen):
            raise ValueError('Invalid or duplicate partition entry')
        seen.add(part.path)

    def fields():
        for part in descriptors:
            raw = reader(part.path)
            if not isinstance(raw, bytes) or sha256(raw).hexdigest() != part.digest:
                raise ValueError('Partition digest mismatch')
            payload = json.loads(raw)
            if payload.get('schema') != part.schema or payload.get('year') != part.year:
                raise ValueError('Partition metadata mismatch')
            for field in payload['fields']:
                target_schema(field)
                day = date.fromisoformat(field['day'])
                if day.year != part.year:
                    raise ValueError('Target date disagrees with admitted partition')
                for starts in field['history'].values():
                    for row in starts or ():
                        for name in ('started_at',):
                            if isinstance(row.get(name), str):
                                row[name] = datetime.fromisoformat(row[name])
                decision = field.get('decision_at')
                if isinstance(decision, str):
                    decision = datetime.fromisoformat(decision)
                yield dict(field, day=day, decision_at=decision)

    return audit(fields(), verified_manifest=True, gap=gap)


def target_schema(field):
    if set(field) - TARGET_KEYS:
        raise ValueError('Target field contains unknown or outcome-bearing columns')


def local_day(value, zone):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        return None
    return value.astimezone(zone).date()


def reconcile(fields):
    """Detect conflicting repeated records and inconsistent ranks within each prior race."""
    races = defaultdict(dict)
    conflicts = set()
    for field, zone in fields:
        for horse, history in field['history'].items():
            for row in history or ():
                race = row.get('race_id')
                when = local_day(row.get('started_at'), zone)
                if (not race or race == field['race_id'] or when is None
                        or when >= field['day']
                        or (field['day'] - when).days > 365
                        or row.get('horse_id') != horse or row.get('identity_verified') is not True
                        or row.get('race_verified') is not True or row.get('result_verified') is not True
                        or row.get('starters_verified') is not True or row.get('ran') is not True
                        or row.get('scratched') is not False):
                    continue
                rank, size = row.get('finish'), row.get('starters')
                if type(rank) is not int or type(size) is not int or not 1 <= rank <= size:
                    continue
                group = row.get('dead_heat_group') or ()
                if not isinstance(group, (list, tuple)) or not all(isinstance(h, str) and h for h in group):
                    conflicts.add(race)
                    continue
                signature = (row['started_at'], size, rank, row.get('dead_heat'), tuple(sorted(group)))
                old = races[race].setdefault(horse, signature)
                if signature != old:
                    conflicts.add(race)
    for race, runners in races.items():
        starts = {(jump, size) for jump, size, *_ in runners.values()}
        if len(starts) != 1 or len(runners) > next(iter(starts))[1]:
            conflicts.add(race)
            continue
        ranks = defaultdict(set)
        for horse, (_, size, rank, tied, group) in runners.items():
            ranks[rank].add(horse)
            if tied is True:
                if (len(group) < 2 or horse not in group or len(set(group)) != len(group)
                        or rank + len(group) - 1 > size):
                    conflicts.add(race)
            elif tied is not False or group:
                conflicts.add(race)
        for rank, group in ranks.items():
            if len(group) == 1:
                horse = next(iter(group))
                if runners[horse][3] is True:
                    conflicts.add(race)
            elif (any(runners[h][3:] != (True, tuple(sorted(group))) for h in group)
                  or any(rank < other < rank + len(group) for other in ranks)):
                conflicts.add(race)
    return conflicts


def inspect_runner(horse, starts, day, zone, target, conflicts, gap=1):
    if starts is None:
        return 'missing_link', []
    recent, seen = [], set()
    for row in starts:
        when = local_day(row.get('started_at'), zone)
        if row.get('race_id') == target:
            return 'target_history', []
        if when is None or when.year not in YEARS or when >= day:
            return 'date', []
        if (day - when).days > 365:
            continue
        key = row.get('race_id')
        if (not key or key in seen or row.get('horse_id') != horse
                or row.get('identity_verified') is not True or row.get('race_verified') is not True):
            return 'identity', []
        seen.add(key)
        if row.get('ran') is False and row.get('scratched') is True:
            continue
        if row.get('ran') is not True or row.get('scratched') is not False:
            return 'unknown_start', []
        recent.append((when, row))
    if len({d for d, _ in recent}) != len(recent):
        return 'ambiguous_day', []
    if len(recent) < 4:
        return 'short_history', []
    if (day-max(d for d,_ in recent)).days < gap:
        return 'minimum_gap', []
    selected = []
    for when, row in sorted(recent, key=lambda pair: pair[0])[-4:]:
        if row.get('official') is not True or row.get('completed') is not True:
            return 'unverified_official_completion', []
        if row['race_id'] in conflicts:
            return 'conflicting_result', []
        if row.get('dead_heat') is True:
            return 'verified_dead_heat', []
        pos, n = row.get('finish'), row.get('starters')
        if pos is None:
            return 'missing_rank', []
        if (row.get('result_verified') is not True or row.get('starters_verified') is not True
                or type(pos) is not int or type(n) is not int or n < 2 or not 1 <= pos <= n):
            return 'rank_or_size', []
        selected.append(Start(when, None, pos, n, official_completed=True))
    return 'eligible', selected


def audit(fields, *, verified_manifest=False, gap=1):
    """Aggregate only. Manifest must certify a complete, independently verified starter roster."""
    if type(gap) is not int or gap not in (1,3,7):
        raise ValueError('unregistered gap')
    if verified_manifest is not True:
        raise ValueError('Development manifest required')
    prepared, seen = [], set()
    for field in fields:
        target_schema(field)
        day = field['day']
        if type(day) is not date or day.year not in YEARS:
            raise ValueError('Development targets only')
        race = field.get('race_id')
        if not race or race in seen:
            raise ValueError('Duplicate or missing race')
        seen.add(race)
        prepared.append((field, ZoneInfo(field['timezone'])))
    all_conflicts = set()
    strata = defaultdict(Counter)
    eligible_dates, matched_dates = defaultdict(set), defaultdict(set)
    for field, zone in prepared:
        day, race = field['day'], field['race_id']
        roster = tuple(field['roster'])
        conflicts = reconcile(((field, zone),))
        all_conflicts.update(conflicts)
        keys = ((day.year, 'all', 'all'), (day.year, 'class', str(field.get('race_class') or 'unknown')),
                (day.year, 'field_size', str(len(roster))))
        counts = Counter(fields=1, runners=len(roster))
        if (field.get('roster_verified') is not True or len(roster) < 2 or not all(roster)
                or not all(isinstance(h, str) for h in roster) or len(set(roster)) != len(roster)):
            counts['fields_invalid_roster'] += 1
        else:
            admitted = {}
            for horse in roster:
                starts = field['history'].get(horse)
                reason, prior = inspect_runner(horse, starts, day, zone, race, conflicts, gap)
                counts['runner_' + reason] += 1
                if starts is not None and reason not in {'identity', 'missing_link', 'target_history'}:
                    completed = [row for row in starts if row.get('ran') is True]
                    if completed and all(row.get('identity_verified') is True
                                         and row.get('horse_id') == horse for row in completed):
                        counts['runners_verified_link'] += 1
                if reason == 'eligible':
                    admitted[horse] = prior
            if len(admitted) != len(roster):
                counts['fields_incomplete'] += 1
            else:
                features(day, roster, admitted, verified=True)
                counts['fields_eligible'] += 1
                counts['runners_in_eligible_fields'] += len(roster)
                benchmark = tuple(field.get('benchmark_roster') or ())
                decision = field.get('decision_at')
                matched = (local_day(decision, zone) == day and field.get('benchmark_roster_verified') is True
                           and len(benchmark) == len(roster) and set(benchmark) == set(roster))
                if matched:
                    counts['matched_fields_eligible'] += 1
                else:
                    counts['fields_unmatched_benchmark'] += 1
                for key in keys:
                    eligible_dates[key].add(day)
                    if matched:
                        matched_dates[key].add(local_day(decision, ZoneInfo('Australia/Brisbane')))
        for key in keys:
            strata[key].update(counts)
    years = {}
    for (year, kind, label), counts in sorted(strata.items()):
        bucket = years.setdefault(year, {'by_class': {}, 'by_field_size': {}})
        values = dict(counts, eligible_days=len(eligible_dates[(year, kind, label)]),
                      matched_eligible_days=len(matched_dates[(year, kind, label)]))
        if kind == 'all':
            bucket.update(values)
        else:
            bucket['by_' + kind][label] = values
    races = sum(bucket.get('matched_fields_eligible', 0) for bucket in years.values())
    days = len(set().union(*(dates for key, dates in matched_dates.items() if key[1] == 'all')))
    return dict(years, gate=dict(eligible_races=races, eligible_days=days,
                                 conflicting_historical_races=len(all_conflicts),
                                 ready=gap == 1 and races >= 500 and days >= 60))
