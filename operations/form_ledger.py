"""Build private, point-in-time research rows from retained Monty evidence."""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import subprocess
import unicodedata
from zoneinfo import ZoneInfo

START = date(2026, 12, 1)
HISTORY_START = '2026-11-01'  # Never consume prior-start data from the sealed interval.
FLAGS = ('sweet_spot', 'roughie', 'best_place', 'exotic_leg', 'at_pick')
GROUPS = ('identity', 'market', 'v6', 'v7', 'tips', 'today', 'form', 'slip', 'outcome')
BASE_FIELDS = (
    'date country meeting race number horse runner_ref horse_ref field_size distance_m race_class start_time '
    'odds price_time market_rank implied_probability v6_probability v6_rank v7_probability v7_rank '
    'tip_count tip_sources track_condition barrier weight_kg claim_kg jockey trainer '
    'last5_positions last5_margins days_since_last prep_stage wet_starts wet_wins wet_places wet_average_margin '
    'class_change distance_change_m last_600m_s sweet_spot roughie best_place exotic_leg at_pick '
    'finish_position finish_margin scratched non_finisher sp tote_win tote_plc outcome_status'
).split() + [f'{group}_{part}' for group in GROUPS for part in ('source', 'time')]

FIELDS_V1 = BASE_FIELDS + [
    'period', 'source', 'scheduled_off_back', 'scheduled_off_source', 'in_running', 'in_running_source', 'in_running_time',
    'stewards_roles', 'stewards_source', 'stewards_time',
    'sectionals', 'sectionals_source', 'sectionals_time',
]

# Owner 2 Jan 2027: what a form guide shows beside each runner. `class_change` stays benchmark-only, as live models use it.
CHANGE_FIELDS = ['weight_change_kg', 'class_level', 'class_level_change', 'last_track_condition', 'track_condition_source']
FIELDS_V2 = FIELDS_V1 + CHANGE_FIELDS

# Owner 2 Jan 2027: Betfair's free speed map, collected since 14 Dec 2026 and never used. Blank means the map had no data.
SPEED_FIELDS = ['speed_position', 'early_speed', 'late_speed', 'race_pace', 'speed_source', 'speed_time']
FIELDS = FIELDS_V2 + SPEED_FIELDS
SPEED_POSITIONS = ('Leader', 'On-Pace', 'Off-Pace', 'Midfield', 'Off Midfield', 'Backmarker')
RACE_PACES = ('Slow', 'Average', 'Fast')


def clock(value):
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, TypeError):
        return None


def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', str(value or '')).casefold() if c.isalnum())


def positive_int(value):
    try:
        number = int(str(value))
        return number if number > 0 else None
    except (ValueError, TypeError):
        return None


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def race_key(country, meeting, race):
    return norm(country), norm(meeting), positive_int(race)


def runner_key(runner):
    return positive_int(runner.get('number')), norm(runner.get('horse') or runner.get('name'))


def unique_match(runner, candidates):
    key = runner_key(runner)
    matches = [item for item in candidates if runner_key(item) == key]
    if not all(key) or len(matches) != 1:
        return None
    other = matches[0]
    for ref in ('runner_ref', 'horse_ref'):
        if runner.get(ref) and other.get(ref) and runner[ref] != other[ref]:
            return None
    return other


def evidence(row, group, source, when):
    row[f'{group}_source'] = source
    row[f'{group}_time'] = when.isoformat()


def load(path):
    return json.loads(path.read_bytes()) if path.is_file() else {}


def checked_forecast(folder, day):
    path = folder / 'forecast.json'
    receipt = load(folder / 'receipt.json')
    if not path.is_file():
        return None
    raw = path.read_bytes()
    if (receipt.get('date') != day or receipt.get('run_id') != folder.name
            or sha256(raw).hexdigest() != receipt.get('forecast_sha256')):
        return None
    forecast = json.loads(raw)
    if forecast.get('date') != day or forecast.get('run_id') != folder.name:
        return None
    return forecast, receipt


def choose_races(root, day, counts):
    chosen = {}
    for folder in sorted((root / 'runs' / day).glob('*')):
        checked = checked_forecast(folder, day)
        if not checked:
            counts['unverified_forecasts'] += 1
            continue
        forecast, receipt = checked
        published = clock(receipt.get('publication_at'))
        generated = clock(forecast.get('generated_at'))
        for race in forecast.get('races', []):
            start, capture = map(clock, (race.get('scheduled_start'), race.get('captured_at')))
            if not any(race.get('models', {}).get(engine, {}).get('status') == 'SCORED'
                       for engine in ('V6', 'V7')):
                continue
            key = race_key(race.get('country'), race.get('meeting'), race.get('race'))
            if not all(key) or not all((start, capture, generated, published)) or not (
                    capture <= generated <= published < start):
                counts['unverified_pre_race_assessments'] += 1
                continue
            # Keep a coherent capture. On equal publication clocks the path breaks ties.
            if key not in chosen or published < chosen[key][0]:
                chosen[key] = (published, generated, capture, start, race, folder)
    return chosen


def indexed_models(race):
    models = {}
    for engine in ('V6', 'V7'):
        model = race.get('models', {}).get(engine, {})
        ranked = model.get('ranked_runners') or []
        if model.get('status') != 'SCORED' or not ranked:
            continue
        keys = [runner_key(entry) for entry in ranked]
        if all(all(key) for key in keys) and len({k[0] for k in keys}) == len(keys):
            models[engine] = ranked
    return models


def quote(entry, race_time, capture):
    odds = entry.get('odds')
    times = entry.get('quote_timestamps')
    if times:
        values = [clock(t) for t in times]
        # A single observation must identify the actual stored price clock.
        seen = values[0] if len(values) == 1 else None
    else:
        seen = race_time
    if numeric(odds) and odds > 1 and seen and seen <= capture:
        return odds, seen
    return None


def form_witnesses(root, first):
    # Use the latest commit touching each current blob. A rewritten cache entry
    # cannot inherit an older copy's clock. Ignore a shallow boundary commit.
    if not (root / '.git').exists():
        return {}
    shallow = root / '.git' / 'shallow'
    boundaries = set(shallow.read_text().splitlines()) if shallow.is_file() else set()
    # subprocess.run, not check_output: another suite patches the global check_output and can leak it.
    lines = subprocess.run(
        ['git', '-C', str(root), 'log', '--first-parent', '--diff-filter=AM',
         '--since=' + (first - timedelta(days=2)).isoformat(), '--name-only',
         '--format=@%H %cI', '--', 'pe-form-cache'], text=True, capture_output=True, check=True).stdout.splitlines()
    seen, clock_value = {}, None
    for line in lines:
        if line.startswith('@'):
            commit, committed = line[1:].split(' ', 1)
            clock_value = None if commit in boundaries else clock(committed)
        elif line.startswith('pe-form-cache/') and clock_value:
            seen.setdefault(line, clock_value)
    return seen


def hold_index(root, day, witnesses):
    out = defaultdict(list)
    for path in sorted((root / 'pe-form-cache' / day).glob('*.json')):
        form = load(path)
        if form.get('meeting_date') == day:
            seen = witnesses.get(path.relative_to(root).as_posix())
            if seen:
                out[(norm(form.get('venue')), positive_int(form.get('race_number')))].append((path, form, seen))
    return out


def wet_rating(value):
    label = str(value or '').strip().lower()
    if label in ('heavy', 'soft'):
        return True  # Australian Soft is 5–7; Heavy is 8–10.
    label = re.sub(r'^hvy\b', 'heavy', label)
    match = re.fullmatch(r'(soft|heavy)\s*\(?\s*([0-9]+)\s*\)?', label)
    return bool(match and int(match[2]) in (range(5, 8) if match[1] == 'soft' else range(8, 11)))


def benchmark(value):
    match = re.fullmatch(r'(?:bm|benchmark)\s*(\d{2,3})', str(value or '').strip(), re.I)
    return int(match[1]) if match else None


# One scale for every way a class is written, in benchmark points. A restriction such as "0 - 56" or "RTG 58+" is its own
# number. The rungs for maidens, Class 1-6, open and black type are fixed judgements, never fitted to results.
CLASS_RUNGS = {1: 54, 2: 58, 3: 62, 4: 66, 5: 70, 6: 74}


def class_level(value):
    """Benchmark-style level of a race class, or None when the wording does not say (e.g. "Handicap") or it is a jumps race."""
    text = ' '.join(re.sub(r'[^a-z0-9+&/-]+', ' ', str(value or '').lower()).split())
    if not text or re.search(r'hurdle|steeple|\bstpl\b|\bhdl\b|trial', text):
        return None
    black = re.search(r'\b(?:group|grp|gr|g) ?([123])\b', text)
    if black:
        return {1: 115, 2: 110, 3: 105}[int(black[1])]
    if re.search(r'\b(?:listed|lr)\b', text) or text.endswith('listed'):
        return 100
    if re.search(r'\b(?:mdn|maiden)\b', text):
        return 45
    for pattern in (r'\b(?:bm|benchmark) ?(\d{2,3})\b', r'\b(?:rtg|rating|restricted|rst) ?(\d{2,3})\b', r'\b0 ?- ?(\d{2,3})\b'):
        found = re.search(pattern, text)
        if found:
            return int(found[1]) if 40 <= int(found[1]) <= 110 else None
    found = re.search(r'\b(?:cl|class) ?([1-6])\b', text)
    if found:
        return CLASS_RUNGS[int(found[1])]
    found = re.fullmatch(r'(\d{2})\+', text)
    if found:
        return int(found[1]) if 40 <= int(found[1]) <= 99 else None
    return 90 if re.search(r'\bopen\b', text) else None


def since_last(row, last):
    """Up or down in weight and class since the last start, and the track it ran on. Blank when either side is unknown."""
    now, before = row.get('weight_kg'), last.get('weight_kg')
    if numeric(now) and numeric(before) and 40 <= now <= 80 and 40 <= before <= 80:
        row['weight_change_kg'] = round(now - before, 1)
    now, before = class_level(row.get('race_class')), class_level(last.get('race_class'))
    if now is not None and before is not None:
        row['class_level_change'] = now - before
    if last.get('track_condition'):
        row['last_track_condition'] = last['track_condition']


def fill_form(row, runner, forms, start, generated, root):
    candidates = []
    for path, form, seen in forms:
        if seen > generated or clock(form.get('start_time')) != start:
            continue
        entry = unique_match(runner, form.get('runners') or [])
        if entry is not None:
            candidates.append((seen, path, form, entry))
    if len(candidates) != 1:
        return
    seen, path, form, entry = candidates[0]
    source = path.relative_to(root).as_posix()
    for field in ('horse_ref', 'runner_ref', 'barrier', 'weight_kg', 'claim_kg', 'jockey', 'trainer'):
        if entry.get(field) is not None:
            row[field] = entry[field]
    row['track_condition'] = form.get('track_condition')
    if row['track_condition']:
        row['track_condition_source'] = source
    evidence(row, 'today', source, seen)
    histories = [item for item in entry.get('runs') or []
                 if item.get('status') == 'ran' and HISTORY_START <= str(item.get('date')) < row['date']]
    # Same-day prior runs cannot be ordered from just a date.
    if not histories or len({item['date'] for item in histories}) != len(histories):
        return
    histories.sort(key=lambda item: item['date'], reverse=True)
    if entry.get('last_start_date') != histories[0]['date']:
        return
    prior_form(row, histories)
    evidence(row, 'form', source, seen)


def prior_form(row, histories):
    """Populate form from caller-verified earlier completed starts, newest first."""
    last = histories[0]
    row['last5_positions'] = [item.get('position') for item in histories[:5]]
    row['last5_margins'] = [item.get('margin') for item in histories[:5]]
    days = (date.fromisoformat(row['date']) - date.fromisoformat(last['date'])).days
    row.update(days_since_last=days, last_600m_s=last.get('last_600m_s'))
    dates = [date.fromisoformat(item['date']) for item in histories]
    gaps = [days] + [(a - b).days for a, b in zip(dates, dates[1:])]
    row['prep_stage'] = next((idx for idx, gap in enumerate(gaps[:3], 1) if gap >= 60), None)
    distance = last.get('distance_m')
    if numeric(distance) and numeric(row['distance_m']):
        row['distance_change_m'] = row['distance_m'] - distance
    now, before = benchmark(row['race_class']), benchmark(last.get('race_class'))
    if now is not None and before is not None:
        row['class_change'] = now - before
    since_last(row, last)
    wet = [item for item in histories if wet_rating(item.get('track_condition'))]
    if wet:
        row['wet_starts'] = len(wet)
        positions = [positive_int(item.get('position')) for item in wet]
        if all(positions):
            row['wet_wins'] = positions.count(1)
            row['wet_places'] = sum(place <= 3 for place in positions)
        margins = [item.get('margin') for item in wet]
        if all(map(numeric, margins)):
            row['wet_average_margin'] = sum(margins) / len(margins)


def horse_key(number, horse):
    """Number and name, without the country some sources add: 'Wine Barron (Nz)' is 'Wine Barron'."""
    return positive_int(number), norm(re.sub(r'\s*\([A-Za-z]{2,3}\)\s*$', '', str(horse or '')))


def speed_index(root, day):
    """Every saved Betfair speed map for this race day. Copies fetched after the races sit elsewhere and are never read here."""
    out = defaultdict(list)
    for path in sorted((root / 'feeds').glob(f'*/*/betfair-hub-{day}.json.gz')):
        try:
            captured = datetime.strptime(path.parent.name, '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
            meetings = json.loads(gzip.decompress(path.read_bytes())).get('meetings') or []
        except (ValueError, OSError, EOFError, AttributeError):  # One bad copy never loses the others.
            continue
        for meeting in meetings:
            for race in meeting.get('races') or []:
                for runner in race.get('runners') or []:
                    number, _, horse = str(runner.get('name') or '').partition('. ')
                    key = norm(meeting.get('name')), positive_int(race.get('number')), horse_key(number, horse)
                    out[key].append((captured, path.relative_to(root).as_posix(), runner))
    return out


def fill_speed(row, maps, start):
    """The last map saved before the jump. It can be later than the row's price: speed_time says when."""
    before = [item for item in maps if item[0] < start]
    if not before:
        return
    captured, path, runner = max(before, key=lambda item: item[:2])

    def number(value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) else None

    values = dict(speed_position=runner.get('speedcat') if runner.get('speedcat') in SPEED_POSITIONS else None,
                  race_pace=runner.get('race_speed') if runner.get('race_speed') in RACE_PACES else None)
    if values['speed_position']:  # Without a position the numbers are the provider's filler.
        values.update(early_speed=number(runner.get('early_speed')), late_speed=number(runner.get('late_speed')))
    if any(value is not None for value in values.values()):
        row.update(values)
        evidence(row, 'speed', path, captured)


def tips_index(root, day):
    out = defaultdict(list)
    for path in sorted((root / 'feeds' / day).glob('*/tips.json')):
        for tip in load(path).get('rows', []):
            if tip.get('date') == day:
                key = (norm(tip.get('meeting')), positive_int(tip.get('race')),
                       horse_key(tip.get('number'), tip.get('horse') or tip.get('name')))
                out[key].append((tip, path.relative_to(root).as_posix()))
    return out


def fill_tips(row, tips, cutoff):
    sources = {}
    for tip, path in tips:
        publish, capture = clock(tip.get('published_at')), clock(tip.get('captured_at'))
        source = tip.get('source')
        if source and publish and capture and publish <= capture < cutoff:
            if source not in sources or capture < sources[source][0]:
                sources[source] = capture, path
    if sources:
        row['tip_count'] = len(sources)
        row['tip_sources'] = sorted(sources)
        evidence(row, 'tips', sorted({path for _, path in sources.values()}),
                 max(capture for capture, _ in sources.values()))


def slip_index(root, day):
    out = defaultdict(list)
    slip_path = f'slips/{day}.json'
    slip = load(root / slip_path)

    def add(pick, runner, when, flag, path):
        key = (*race_key(pick.get('country') or 'AU', pick.get('meeting'), pick.get('race')),
               runner_key(runner))
        if when and all(key) and all(key[-1]):
            out[key].append((when, flag, path))

    for run in slip.get('runs', []):
        when = clock(run.get('published_at'))
        for flag, group in zip(FLAGS, ('sweet', 'roughies', 'best_place', 'best_exotics')):
            for pick in run.get(group) or []:
                if flag == 'sweet_spot':
                    runners = [item for item in pick.get('selections') or []
                               if positive_int(item.get('number')) == positive_int(pick.get('primary_number'))]
                elif flag == 'exotic_leg':
                    runners = pick.get('legs') or []
                else:
                    runners = [pick]
                for runner in runners:
                    add(pick, runner, when, flag, slip_path)
    for group, flag in (('sweet-spot', 'sweet_spot'), ('daily-roughies', 'roughie')):
        path = f'{group}/{day}.json'
        standalone = load(root / path)
        first = clock(standalone.get('first_published_at'))
        for pick in standalone.get('picks') or []:
            when = clock(pick.get('published_at'))
            if not when and (not standalone.get('cumulative_manual_runs') or pick.get('run_no') == 1):
                when = first
            if flag == 'sweet_spot':
                for runner in pick.get('selections') or []:
                    if positive_int(runner.get('number')) == positive_int(pick.get('primary_number')):
                        add(pick, runner, when, flag, path)
            else:
                add(pick, pick, when, flag, path)

    at_path = f'owner-system/{day}.json'
    for path, picks in ((slip_path, slip.get('owner_system') or []),
                        (at_path, load(root / at_path).get('picks') or [])):
        for pick in picks:
            add(pick, pick, clock(pick.get('published_at')), 'at_pick', path)
    return out


def fill_slip(row, picks, start):
    witnessed = [(when, flag, path) for when, flag, path in picks if when < start]
    if witnessed:
        row.update({flag: True for _, flag, _ in witnessed})
        evidence(row, 'slip', sorted({path for _, _, path in witnessed}),
                 max(when for when, _, _ in witnessed))


def outcome_index(root, day):
    path = f'results-history/{day}.json'
    cache = load(root / path)
    out = defaultdict(list)
    saved = clock(cache.get('saved_at'))
    if saved and cache.get('date') == day:
        for race in cache.get('results', []):
            if race.get('status') == 'final':
                key = race_key(race.get('country'), race.get('venue_canonical') or race.get('venue'),
                               race.get('race_number'))
                out[key].append((saved, path, race))
    return out


def fill_outcome(row, candidates):
    start = clock(row['start_time'])
    if len(candidates) != 1 or not start:
        return
    saved, path, race = candidates[0]
    final = clock(race.get('resulted_at'))
    if saved <= start or (final and not start < final <= saved):
        return
    runners = race.get('runners') or []
    placed = unique_match(row, race.get('placings') or []) or {}
    entry = unique_match(row, runners) if runners else placed
    if not entry:
        return
    status = entry.get('status')
    position = positive_int(entry.get('position') or placed.get('position'))
    if not position and status not in ('scratched', 'non_finisher', 'did_not_finish', 'dnf'):
        return
    row.update(finish_position=position, finish_margin=entry.get('margin'), sp=entry.get('sp', placed.get('sp')),
               scratched=status == 'scratched', non_finisher=status in ('non_finisher', 'did_not_finish', 'dnf'),
               outcome_status=status or 'finished')
    for market, field in (('WIN', 'tote_win'), ('PLC', 'tote_plc')):
        dividends = [item['amount'] for item in (race.get('dividends') or {}).get('straight', [])
                     if item.get('product') == 'MIDDIV' and item.get('market') == market
                     and unique_match(row, [item]) is not None and numeric(item.get('amount'))]
        if len(set(dividends)) == 1:
            row[field] = dividends[0]
    evidence(row, 'outcome', path, saved)


def build_day(root, experts, day, witnesses):
    counts = Counter()
    races = choose_races(root, day, counts)
    forms = hold_index(root, day, witnesses)
    tips = tips_index(experts, day)
    speed = speed_index(experts, day)
    slips = slip_index(root, day)
    results = outcome_index(root, day)
    rows = []
    for key, (_, generated, capture, start, race, folder) in sorted(races.items()):
        models = indexed_models(race)
        if not models:
            counts['invalid_ranked_fields'] += 1
            continue
        field = models.get('V6') or models['V7']
        if any(len(ranked) != len(field) or any(unique_match(runner, ranked) is None for runner in field)
               for ranked in models.values()):
            counts['model_field_conflicts'] += 1
            continue
        source = (folder / 'forecast.json').relative_to(root).as_posix()
        race_price_time = clock(race.get('price_observed_at'))
        quotes = [quote(entry, race_price_time, capture) for entry in field]
        # Compare prices only across a complete, common-clock market.
        complete_market = all(quotes) and len({value[1] for value in quotes}) == 1
        for entry, market in zip(field, quotes):
            number, _ = runner_key(entry)
            row = dict(date=day, period='live', source='forecast', country=race['country'], meeting=race['meeting'],
                       race=key[2], number=number, horse=entry['horse'], field_size=len(field),
                       distance_m=race.get('provider_distance_m'), race_class=race.get('provider_race_class'),
                       start_time=start.isoformat(), runner_ref=entry.get('runner_ref'), horse_ref=entry.get('horse_ref'))
            row['class_level'] = class_level(row['race_class'])
            evidence(row, 'identity', source, capture)
            if market:
                price, observed = market
                row.update(odds=price, price_time=observed.isoformat(), implied_probability=1 / price)
                if complete_market:
                    row['market_rank'] = 1 + sum(value[0] < price for value in quotes)
                evidence(row, 'market', source, observed)
                fill_tips(row, tips[key[1], key[2], horse_key(number, entry['horse'])], observed)
            for engine, ranked in models.items():
                name = engine.lower()
                matched = unique_match(entry, ranked)
                value = matched.get('probability')
                if numeric(value) and 0 <= value <= 1:
                    row[f'{name}_probability'] = value
                    row[f'{name}_rank'] = ranked.index(matched) + 1
                    evidence(row, name, source, generated)
            fill_speed(row, speed[key[1], key[2], horse_key(number, entry['horse'])], start)
            fill_form(row, entry, forms[key[1:]], start, generated, root)
            fill_slip(row, slips[*key, runner_key(entry)], start)
            fill_outcome(row, results[key])
            rows.append(row)
    return rows, counts


def serialise(value):
    if value is None:
        return ''
    if isinstance(value, (list, dict, bool)):
        return json.dumps(value, separators=(',', ':'), ensure_ascii=False)
    return str(value)


def csv_bytes(rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows({key: serialise(value) for key, value in row.items()} for row in rows)
    return gzip.compress(stream.getvalue().encode(), mtime=0)


def read_rows(path, *, legacy_live=False):
    if not path.is_file():
        return []
    with gzip.open(path, 'rt', encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames in (FIELDS, FIELDS_V2, FIELDS_V1):
            return list(reader)
        if legacy_live and reader.fieldnames == BASE_FIELDS:
            return [dict(row, period='live', source='forecast') for row in reader]
        raise ValueError('unknown_form_ledger_schema')


def coverage(rows):
    total = len(rows)
    form = sum(bool(row.get('form_source')) for row in rows)
    outcomes = sum(bool(row.get('outcome_source')) for row in rows)
    return dict(rows=total, with_form=form, with_outcome=outcomes,
                pct_with_form=round(100 * form / total, 2) if total else None,
                pct_with_outcome=round(100 * outcomes / total, 2) if total else None,
                pct_with_speed=round(100 * sum(bool(row.get('speed_position')) for row in rows) / total, 2) if total else None)


def update(root, experts, first, last, *, write=False):
    today = datetime.now(ZoneInfo('Australia/Brisbane')).date()
    if not START <= first <= last <= today or (last - first).days >= 31:
        raise ValueError('ledger_requires_at_most_31_days_from_december_2026')
    output = {}
    daily = {}
    witnesses = form_witnesses(root, first)
    for offset in range((last - first).days + 1):
        day = (first + timedelta(days=offset)).isoformat()
        daily[day] = build_day(root, experts, day, witnesses)
    monthly_files = {f'{day[:7]}.csv.gz' for day in daily}
    monthly_files.update(path.name for path in (root / 'ledger').glob('????-??.csv.gz')
                         if path.name >= '2026-12.csv.gz')
    for month in sorted(monthly_files):
        path = root / 'ledger' / month
        old = defaultdict(list)
        for row in read_rows(path, legacy_live=True):
            if not START.isoformat() <= row['date'] or row['date'][:7] != month[:7]:
                raise ValueError('unexpected_existing_ledger_partition')
            old[row['date']].append(row)
        for day in sorted(old.keys() | {d for d in daily if d[:7] == month[:7]}):
            previous = old[day]
            if day in daily:
                rows, counts = daily[day]
                if previous and {ledger_key(row) for row in previous} - {ledger_key(row) for row in rows}:
                    raise ValueError(f'incomplete_replacement:{day}')
                # Keep already verified outcomes if subsequently absent from the result cache.
                saved = {ledger_key(row): row for row in previous if row.get('outcome_source')}
                for row in rows:
                    before = saved.get(ledger_key(row))
                    if before and not row.get('outcome_source'):
                        for field in FIELDS[FIELDS.index('finish_position'):FIELDS.index('identity_source')] + [
                                'outcome_source', 'outcome_time']:
                            row[field] = before[field]
                old[day] = rows
                doc = dict(date=day, **coverage(rows), exclusions=dict(counts))
            else:
                pending = [row for row in previous if not row.get('outcome_source')]
                if not pending:
                    continue
                results = outcome_index(root, day)
                for row in pending:
                    fill_outcome(row, results[race_key(row['country'], row['meeting'], row['race'])])
                if not any(row.get('outcome_source') for row in pending):
                    continue
                doc = load(root / 'ledger' / 'coverage' / f'{day}.json')
                doc.update(date=day, **coverage(previous))
            output[f'coverage/{day}.json'] = (json.dumps(doc, sort_keys=True) + '\n').encode()
        if any(old.values()):
            output[month] = csv_bytes(row for day in sorted(old) for row in old[day])
    for filename, data in output.items():
        if filename.startswith('coverage/'):
            print(data.decode().strip())  # Counts only.
        if write:
            target = root / 'ledger' / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return output


def ledger_key(row):
    return (*race_key(row['country'], row['meeting'], row['race']), runner_key(row))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('experts', type=Path)
    parser.add_argument('--first', type=date.fromisoformat)
    parser.add_argument('--last', type=date.fromisoformat)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    today = datetime.now(ZoneInfo('Australia/Brisbane')).date()
    if bool(args.first) != bool(args.last):
        parser.error('pass both date bounds or neither')
    update(args.archive, args.experts, args.first or max(START, today - timedelta(days=1)),
           args.last or today, write=args.write)


if __name__ == '__main__':
    main()
