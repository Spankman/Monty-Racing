"""Locked FORM BLEND chunk 1. Raw data and results remain inside private Actions compute."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
import gzip
from hashlib import sha256
import io
import json
from math import fsum, isfinite
import os
from pathlib import Path
import re
from statistics import mean

from operations.meeting_names import course_venue, normal

FIRST = date(2020, 1, 1)
LAST = date(2026, 10, 31)
SPEC_HASH = '1933a7e47a0f9d8d919ea38f991b4786ad8bb19eec525e7aafdb07b5876fa199'
VENUE_HASH = 'eaf02631ac3a19bf2eb35044774e8228e8cff496cdb6fe4385eeeb51cf02d831'
SPEC = Path('research/FORM_BLEND_PREREG_20261215.md')
VENUES = Path('research/form_blend_venues.json')
STATES = dict(NSW='AU', VIC='AU', QLD='AU', SA='AU', WA='AU', TAS='AU', NT='AU', ACT='AU', NZ='NZ')
STATE_NAMES = dict(zip(
    ('NEW SOUTH WALES', 'VICTORIA', 'QUEENSLAND', 'SOUTH AUSTRALIA', 'WESTERN AUSTRALIA', 'TASMANIA',
     'NORTHERN TERRITORY', 'AUSTRALIAN CAPITAL TERRITORY', 'NEW ZEALAND'),
    STATES))
THOROUGHBRED = {'t', 'thoroughbred', 'gallops', 'r', 'horse'}
SCRATCHED = {'REMOVED', 'SCRATCHED', 'NON RUNNER', 'NON_RUNNER'}
LATE = ('going_win_rate', 'barrier_relative', 'expert_tip_share', 'sweet_spot_band')


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(str(value).strip().rstrip('%'))
    except ValueError:
        return None
    return result if isfinite(result) else None


def integer(value):
    n = number(value)
    return int(n) if n is not None and n.is_integer() and n > 0 else None


def day_of(value):
    try:
        return date.fromisoformat(value[:10]) if '/' not in value else datetime.strptime(value, '%d/%m/%Y').date()
    except (AttributeError, TypeError, ValueError):
        return None


def venue(value):
    return normal(course_venue(value) or value)


def horse_name(value):
    name = re.sub(r'^\s*\d+\.\s+', '', str(value or ''))
    name = re.sub(r'\s*\((?:AU|AUS|NZ|GB|IRE|USA|FR|GER|JPN|SAF)\)\s*$', '', name, flags=re.I)
    return normal(name.replace("'", '').replace('’', '').replace('‘', ''))


def state(value):
    raw = str(value or '').strip().upper()
    return STATE_NAMES.get(raw, raw)


def klass(value):
    label = normal(value)
    match = re.fullmatch(r'(?:bm|benchmark)\s*(\d+)', label)
    if match:
        return ('benchmark', int(match[1]))
    match = re.fullmatch(r'(?:cl|class)\s*([1-6])', label)
    return ('class', int(match[1])) if match else None


def result(flag):
    return {'WINNER': True, 'LOSER': False}.get(str(flag).upper())


def race_key(day, course, race_no, country):
    return day, venue(course), integer(race_no), country


def race_join(krok, market):
    """A unique exact number+name match is required; no fallback to name alone."""
    rows = {}
    seen_tabs, duplicate = set(), set()
    for row in krok:
        key = integer(row.get('tab_number')), horse_name(row.get('name'))
        if None in key or not key[1] or row.get('is_scratched') is True:
            continue
        if key[0] in seen_tabs:
            duplicate.add(key[0])
        seen_tabs.add(key[0])
        rows[key] = row
    return [rows.get((r['tab'], r['name'])) if r['tab'] not in duplicate else None for r in market]


def admit(rows, krok):
    if len(rows) < 2 or not krok:
        return None
    if (any(not row['name'] or not row['selection_id'] or not row['tab'] or
            row['odds'] is None or row['odds'] <= 1 for row in rows)
            or len({row['tab'] for row in rows}) != len(rows)
            or len({row['selection_id'] for row in rows}) != len(rows)):
        return None
    market_pct = [row['market_pct'] for row in rows]
    if any(p is None or not 100 <= p <= 125 for p in market_pct):
        return None
    matched = race_join(krok, rows)
    count = sum(row is not None for row in matched)
    if count * 5 < len(rows) * 4:
        return None
    total = fsum(1 / row['odds'] for row in rows)
    return [dict(row, market_probability=(1 / row['odds']) / total, krok=prior)
            for row, prior in zip(rows, matched)], count


def bf_month(path):
    """Use all market rows for field integrity; scratch only with explicit source status."""
    days = defaultdict(dict)
    with gzip.open(path, 'rt', newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            day = day_of(row.get('LOCAL_MEETING_DATE'))
            region = state(row.get('STATE_CODE'))
            country = STATES.get(region)
            if not day or not FIRST <= day <= LAST or country is None:
                continue
            if str(row.get('RACING_TYPE') or '').casefold() != 'thoroughbred':
                continue
            key = race_key(day, row['TRACK'], row['RACE_NO'], country)
            market = row.get('WIN_MARKET_ID')
            if not key[1] or not key[2] or not market:
                continue
            doc = days[day].setdefault((key, market), dict(key=key, market_id=market, state=region,
                distance=number(row.get('DISTANCE')), runners=[]))
            if str(row.get('WIN_RESULT') or '').upper() in SCRATCHED:
                continue
            pct = number(row.get('BACK_MARKET_PERCENTAGE_AT_SCHEDULED_OFF'))
            if pct is not None and 1 <= pct <= 1.25:
                pct *= 100
            doc['runners'].append(dict(selection_id=row.get('SELECTION_ID'),
                tab=integer(row.get('TAB_NUMBER')), name=horse_name(row.get('SELECTION_NAME')),
                odds=number(row.get('BEST_AVAIL_BACK_AT_SCHEDULED_OFF')), market_pct=pct,
                win=result(row.get('WIN_RESULT')), place=result(row.get('PLACE_RESULT'))))
    return days


def krok_day(root, day, decrypt):
    races = {}
    ambiguous = set()
    for path in sorted((root / day.isoformat()).glob('results*')):
        if not path.is_file() or not path.name.endswith(('.json', '.json.gz', '.json.cms', '.json.gz.cms')):
            continue
        raw = path.read_bytes()
        raw = decrypt(raw) if path.name.endswith('.cms') else raw
        doc = json.loads(gzip.decompress(raw) if '.gz' in path.name else raw)
        if any((doc.get('meta') or {}).get(k) for k in ('has_more', 'truncated')):
            return {}
        for race in doc.get('data') or []:
            if str(race.get('race_type') or '').casefold() not in THOROUGHBRED:
                continue
            region = state(race.get('state'))
            country = STATES.get(region) or str(race.get('country') or '').upper()
            if country not in ('AU', 'NZ') or (day_of(race.get('local_date') or race.get('date')) not in (day, None)):
                continue
            key = race_key(day, race.get('track'), race.get('race_no'), country)
            if not key[1] or not key[2]:
                continue
            if key in races and races[key] != race:
                ambiguous.add(key)
            races[key] = race
    return {key: value for key, value in races.items() if key not in ambiguous}


def collisions(markets, krok):
    seen = defaultdict(set)
    for market in markets:
        key = market['key']
        for row in market['runners']:
            seen[(row['name'], key[3])].add(key)
    for key, race in krok.items():
        for row in race.get('runners', []):
            if row.get('is_scratched') is not True:
                seen[(horse_name(row.get('name')), key[3])].add(key)
    return {entity for entity, keys in seen.items() if len(keys) > 1}


def assemble(day, markets, krok):
    blocked = collisions(markets, krok)
    market_keys = Counter(m['key'] for m in markets)
    for doc in markets:
        key = doc['key']
        source = krok.get(key)
        if not source or market_keys[key] != 1:
            continue
        joined = admit(doc['runners'], source.get('runners', []))
        if joined is None:
            continue
        runners, n = joined
        for row in runners:
            k = row.pop('krok') or {}
            entity = (row['name'], key[3])
            row.update(horse=entity if entity not in blocked else None,
                       jockey=normal(k.get('jockey')) or None, trainer=normal(k.get('trainer')) or None,
                       weight=number(k.get('weight')), margin=number(k.get('margin')),
                       finish_position=integer(k.get('finish_position')))
        yield dict(doc, runners=runners, matches=n, race_class=klass(source.get('race_class')))


def connections(row):
    j, t = row.get('jockey'), row.get('trainer')
    return {'jockey_win_rate': j, 'trainer_win_rate': t, 'pair_win_rate': (j, t) if j and t else None}


class Priors:
    def __init__(self):
        self.counts = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        self.frozen = {}

    def add(self, factor, key, won):
        if key and type(won) is bool:
            cell = self.counts[factor][key]
            cell[0] += int(won)
            cell[1] += 1

    def fit(self):
        """Beta-binomial moment fit. Fit only on earlier registered burn-in sources."""
        for factor, entities in self.counts.items():
            w, n = map(sum, zip(*entities.values()))
            if not n or not 0 < w < n:
                continue
            p = w / n
            second_denom = sum(n * (n - 1) for _, n in entities.values())
            if second_denom:
                second = sum(w * (w - 1) for w, _ in entities.values()) / second_denom
                strength = max(1e-6, p * (1 - p) / (second - p*p) - 1) if second > p*p else None
            else:
                strength = None
            self.frozen[factor] = (p, strength)
        self.counts.clear()

    def rate(self, factor, values):
        prior = self.frozen.get(factor)
        if not values or not prior:
            return None
        p, strength = prior
        return p if strength is None else (sum(values) + p*strength) / (len(values) + strength)


def fit_observations(priors, race):
    for row in race['runners']:
        for name, key in connections(row).items():
            priors.add(name, key, row['win'])
        horse = row['horse']
        if not horse:
            continue
        priors.add('distance_win_rate', horse, row['win'])
        priors.add('track_win_rate', (horse, race['key'][1]), row['win'])
        if type(row['win']) is bool and type(row['place']) is bool:
            for name, value in recent_flags(row).items():
                priors.add(name, horse, value)


def prior_2015(priors, root, decrypt):
    counts = Counter()
    for path in sorted(root.glob('2015-??-??')):
        day = date.fromisoformat(path.name)
        for race in krok_day(root, day, decrypt).values():
            if race.get('is_final') is not True:
                continue
            for row in race.get('runners', []):
                pos = integer(row.get('finish_position'))
                if row.get('is_scratched') is not True and pos is not None:
                    for factor, column in (('jockey_win_rate', 'jockey'), ('trainer_win_rate', 'trainer')):
                        key = normal(row.get(column))
                        if key:
                            priors.add(factor, key, pos == 1)
                            counts[factor] += 1
    return dict(counts)


def recent_flags(row):
    win, place = row['win'], row['place']
    return {'last3_win_rate': win, 'last3_place_rate': place,
            'last3_unplaced_rate': not place if type(place) is bool else None}


class History:
    def __init__(self, priors):
        self.priors = priors
        self.runners = defaultdict(list)
        self.connections = defaultdict(lambda: ([], [0]))

    def add_day(self, races):
        for race in races:
            day, track, _, _ = race['key']
            for row in race['runners']:
                if type(row['win']) is not bool:
                    continue
                if row['horse']:
                    self.runners[row['horse']].append(dict(day=day, track=track, distance=race['distance'],
                        race_class=race['race_class'], win=row['win'], place=row['place'], margin=row['margin']))
                for factor, key in connections(row).items():
                    if key:
                        days, cumulative = self.connections[(factor, key)]
                        days.append(day)
                        cumulative.append(cumulative[-1] + int(row['win']))

    def factors(self, race, row, mean_weight):
        day, track, _, _ = race['key']
        history = self.runners.get(row['horse'], ())
        recent = history[-3:]
        previous = history[-1] if history else None
        distance = race['distance']
        p = self.priors.rate
        vals = dict(distance_win_rate=p('distance_win_rate', [r['win'] for r in history
                       if r['distance'] and distance and abs(r['distance'] - distance) <= .1 * distance]),
                    track_win_rate=p('track_win_rate', [r['win'] for r in history if r['track'] == track]),
                    days_since_last=(day - previous['day']).days if previous else None,
                    weight_relative=row['weight'] - mean_weight if row['weight'] and mean_weight is not None else None,
                    class_move=None, first_up=None, second_up=None, third_up=None, margin_last3=None)
        for factor in recent_flags(row):
            values = [recent_flags(r)[factor] for r in recent]
            vals[factor] = p(factor, [v for v in values if type(v) is bool])
        margins = [r['margin'] for r in recent if r['margin'] is not None]
        if margins:
            vals['margin_last3'] = mean(margins)
        if previous:
            old, new = previous['race_class'], race['race_class']
            if old and new and old[0] == new[0]:
                vals['class_move'] = new[1] - old[1]
            # Reuse Monty's existing 60-day resuming definition. Leave stages unknown if
            # the required preceding start is absent from the observed history.
            dates = [r['day'] for r in history[-3:]] + [day]
            gaps = [(b-a).days for a,b in zip(dates, dates[1:])][::-1]
            vals['first_up'] = int(gaps[0] >= 60)
            vals['second_up'] = int(gaps[0] < 60 and gaps[1] >= 60) if len(gaps) >= 2 else None
            vals['third_up'] = int(max(gaps[:2]) < 60 and gaps[2] >= 60) if len(gaps) >= 3 else None
        for factor, key in connections(row).items():
            vals[factor] = None
            if key:
                days, cumulative = self.connections[(factor, key)]
                since = (day.replace(year=day.year-2, day=28 if day.month == 2 and day.day == 29 else day.day)
                         if factor == 'pair_win_rate' else day - timedelta(days=365))
                i = bisect_left(days, since)
                n = len(days) - i
                if n and (prior := self.priors.frozen.get(factor)):
                    p0, strength = prior
                    vals[factor] = p0 if strength is None else (cumulative[-1] - cumulative[i] + p0*strength) / (n+strength)
        vals.update(dict.fromkeys(LATE))
        return vals


def segment(race, venues):
    day, track, _, _ = race['key']
    region = race['state']
    tier = 'country'
    if region in venues['remote_states'] or track in venues['remote_extra']:
        tier = 'remote'
    else:
        for name in ('metro', 'provincial'):
            if track in venues[name]:
                tier = name
                break
    fragment = day.strftime('%m-%d')
    carnival = any((a <= fragment <= b if a <= b else fragment >= a or fragment <= b)
                   for a, b in venues['carnivals'].get(region, []))
    return tier, carnival


def day_rows(races, history, venues):
    """Emit a complete day's rows before updating any histories."""
    for race in races:
        day, track, race_no, country = race['key']
        weights = [row['weight'] for row in race['runners'] if row['weight'] and row['weight'] > 0]
        mean_weight = mean(weights) if len(weights) == len(race['runners']) else None
        tier, carnival = segment(race, venues)
        for row in race['runners']:
            factors = history.factors(race, row, mean_weight)
            yield dict(date=day.isoformat(), country=country, venue=track, race_number=race_no,
                market_id=race['market_id'], selection_id=row['selection_id'], tab_number=row['tab'],
                tier=tier, carnival=carnival, field_size=len(race['runners']), distance_m=race['distance'],
                price_horizon='scheduled-off', back_odds=row['odds'], market_probability=row['market_probability'],
                factors=factors, missing={key: value is None for key, value in factors.items()},
                result=dict(win=row['win'], place=row['place'], position=row['finish_position']))
    history.add_day(races)


def build(krok_root, betfair_root, decrypt, emit, venues):
    priors = Priors()
    long_run_counts = prior_2015(priors, krok_root, decrypt)
    if not all(long_run_counts.get(k) for k in ('jockey_win_rate', 'trainer_win_rate')):
        raise ValueError('Missing 2015 connection prior observations')
    history = History(priors)
    stats = defaultdict(Counter)
    fill = Counter()
    current = FIRST
    while current <= LAST:
        month = current.strftime('%Y-%m')
        archive = betfair_root / f'ANZ_Thoroughbreds_{month.replace("-", "_")}.csv.gz'
        days = bf_month(archive)
        if not days or any(day.strftime('%Y-%m') != month for day in days):
            raise ValueError('Missing Betfair month or month chronology mismatch')
        memory = io.BytesIO()
        with gzip.GzipFile(fileobj=memory, mode='wb', mtime=0) as stream:
            for day, grouped in sorted(days.items()):
                markets = list(grouped.values())
                race_list = list(assemble(day, markets, krok_day(krok_root, day, decrypt)))
                bucket = stats[day.year]
                bucket['market_races'] += len(markets)
                bucket['admitted_races'] += len(race_list)
                bucket['admitted_runners'] += sum(len(r['runners']) for r in race_list)
                bucket['matched_runners'] += sum(r['matches'] for r in race_list)
                if day.year == 2020:
                    for race in race_list:
                        fit_observations(priors, race)
                    history.add_day(race_list)
                else:
                    for row in day_rows(race_list, history, venues):
                        fill.update({factor: int(value is not None) for factor, value in row['factors'].items()})
                        stream.write((json.dumps(row, separators=(',', ':'), allow_nan=False) + '\n').encode())
        if current == date(2020, 12, 1):
            priors.fit()
            if not priors.frozen:
                raise ValueError('No empirical-Bayes prior could be estimated from burn-in')
        if current.year != 2020:
            emit(month, memory.getvalue())
        current = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
    total = sum(nums['admitted_runners'] for yr, nums in stats.items() if yr != 2020)
    if not total:
        raise ValueError('No post-burn-in race was admitted')
    return {'private_prior_metadata': {'fit_window':'2020', 'long_run_connections_2015':long_run_counts,
                                        'frozen':priors.frozen},
            'years': {yr: dict(nums, runner_join_rate=round(nums['matched_runners']/nums['admitted_runners'], 6)
                                if nums['admitted_runners'] else None) for yr, nums in sorted(stats.items())},
            'factor_fill_rates': {k: round(v/total, 6) for k, v in sorted(fill.items())} if total else {}}


def locked_inputs():
    raw = SPEC.read_bytes()
    before, locked = raw.split(b"## Lock", 1)
    frozen = before + b"## Amendments" + locked.split(b"## Amendments", 1)[1]
    if sha256(frozen).hexdigest() != SPEC_HASH:
        raise ValueError('Locked preregistration hash mismatch')
    raw_venues = VENUES.read_bytes()
    if sha256(raw_venues).hexdigest() != VENUE_HASH:
        raise ValueError('Locked venue map hash mismatch')
    venues = json.loads(raw_venues)
    for name in ('metro', 'provincial', 'remote_extra'):
        venues[name] = {venue(value) for value in venues[name]}
    return venues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--krok', type=Path, required=True)
    parser.add_argument('--betfair', type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Retained archive decryption is restricted to GitHub Actions')
    from operations.recovery_check import decryptor
    from operations.private_delivery import Sink
    from operations.quote_archive import encrypt

    venues = locked_inputs()
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    files = {}
    run = os.environ['GITHUB_RUN_ID']
    attempt = os.environ.get('GITHUB_RUN_ATTEMPT', '1')
    prefix = f'form-blend/{run}-{attempt}/'

    def emit(month, compressed):
        files[prefix + f'factors-{month}.jsonl.gz.cms'] = encrypt(compressed)

    try:
        report = build(args.krok, args.betfair, decrypt, emit, venues)
        priors = report.pop('private_prior_metadata')
        files[prefix + 'priors.json.cms'] = encrypt(json.dumps(priors, sort_keys=True).encode())
        report['sha256'] = {name: sha256(raw).hexdigest() for name, raw in files.items()}
        report['sources'] = {name: os.environ[name] for name in ('KROK_SOURCE_COMMIT','BETFAIR_SOURCE_COMMIT')}
        report['preregistration_sha256'] = SPEC_HASH
        report['venues_sha256'] = VENUE_HASH
        files[prefix + 'manifest.json'] = json.dumps(report, sort_keys=True).encode()
        Sink(branch='form-research').commit(files, create_only=(prefix+'manifest.json',),
            message='Encrypted preregistered form-blend dataset [skip ci]')
        print(json.dumps({key: report[key] for key in ('years', 'factor_fill_rates')}, sort_keys=True))
    except Exception as error:
        # Exception messages from input decoders can contain licensed rows.
        raise SystemExit(f'Private form dataset failed: {type(error).__name__}') from None
    finally:
        cleanup()


if __name__ == '__main__':
    main()
