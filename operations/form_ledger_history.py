"""Archive-only historical extension of the private Monty Form Ledger."""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
import subprocess

from operations import form_ledger as ledger
from research.form_blend_dataset import AU, TB_KINDS, betfair_month, horse_name, krok_race, load, num
from operations.meeting_names import normal

FIRST = date(2020, 1, 1)
LAST = date(2023, 12, 31)
SOURCES = ('krok', 'betfair', 'rq_stewards', 'rq_sectionals', 'pe_horse_form', 'pe_results', 'formfav')


def quarter(value):
    if not re.fullmatch(r'202[0-3]-Q[1-4]', value):
        raise ValueError('quarter_not_authorised')
    year, index = int(value[:4]), int(value[-1])
    first = date(year, 3 * index - 2, 1)
    end = (date(year + 1, 1, 1) if index == 4 else date(year, 3 * index + 1, 1)) - timedelta(days=1)
    return first, end


def partition(path, root, kind, end):
    """Validate the precise source layout and date before opening a file."""
    relative = path.relative_to(root)
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('unsafe_archive_path')
    if kind == 'betfair':
        match = re.fullmatch(r'ANZ_Thoroughbreds_(202[0-3])_(0[1-9]|1[0-2])\.csv\.gz', relative.as_posix())
        day = date(int(match[1]), int(match[2]), 1) if match else None
    elif kind in ('stewards', 'sectionals'):
        match = re.fullmatch(r'(202[0-3]-\d\d-\d\d)/[\w-]+\.json', relative.as_posix())
        day = date.fromisoformat(match[1]) if match else None
    else:
        match = re.fullmatch(r'((?:2015|202[0-3])-\d\d-\d\d)/results\.json\.gz\.cms', relative.as_posix())
        day = date.fromisoformat(match[1]) if match else None
        # The Krok UTC day can include the next local date. The boundary
        # partition is excluded to avoid opening any 2024 Krok results.
        if day == LAST:
            raise ValueError('krok_boundary_partition')
    if day is None or day > end or (day < FIRST and not (kind == 'krok' and day.year == 2015)):
        raise ValueError('partition_not_authorised')
    return day


def observed(path, root, kind, end, reader):
    partition(path, root, kind, end)
    return reader(path)


def krok_days(root, day, end, decrypt, cache):
    out = defaultdict(list)
    candidates = {}
    conflicts = set()
    for current in (day - timedelta(days=1), day, day + timedelta(days=1)):
        if not FIRST <= current <= end or current == LAST:
            continue
        if current not in cache:
            path = root / current.isoformat() / 'results.json.gz.cms'
            if path.is_file():
                cache[current] = observed(path, root, 'krok', end,
                                          lambda p: load(str(p), decrypt)).get('data') or []
            else:
                cache[current] = []
        for race in cache[current]:
            local = str(race.get('local_date') or race.get('date') or '')[:10]
            if local != day.isoformat():
                continue
            identity = race.get('id')
            if not identity or str(race.get('race_type') or '').lower() not in TB_KINDS:
                continue
            if identity in candidates and race != candidates[identity]:
                conflicts.add(identity)
            candidates[identity] = race
    for identity, race in candidates.items():
        if identity not in conflicts:
            out[normal(race.get('track'))].append(race)
    for old in sorted(cache)[:-3]:
        del cache[old]
    return out


def source_refs(row, group, source, when=None):
    row[f'{group}_source'] = source
    if when:
        row[f'{group}_time'] = when.isoformat()


def matched_krok(runner, raw):
    matches = [item for item in raw if ledger.positive_int(item.get('tab_number')) == ledger.positive_int(runner['tab'])]
    if len(matches) == 1 and horse_name(matches[0].get('name')) == runner['name']:
        return matches[0]
    return {}


def dated_auxiliary(root, day, kind, end):
    source = root / kind
    out = defaultdict(list)
    for path in sorted((source / day.isoformat()).glob('*.json')):
        doc = observed(path, source, kind, end, ledger.load)
        if doc.get('date') == day.isoformat() and doc.get('meeting'):
            out[normal(doc['meeting'])].append(doc)
    return out


def meeting_record(index, meeting):
    from operations.meeting_names import same_meeting
    hits = [doc for venue, docs in index.items() if venue == meeting or same_meeting(venue, meeting)
            for doc in docs]
    return hits[0] if len(hits) == 1 else {}


def stewards_roles(row, stewards):
    # Attribution is post-race evidence. No incident comments are retained here.
    candidates = [entry for entry in stewards.get('races', {}).get(str(row['race']), [])
                  if horse_name(entry.get('horse')) == horse_name(row['horse'])]
    if len(candidates) != 1:
        return
    roles = sorted({event['role'] for event in candidates[0].get('incidents') or []
                    if event.get('negated') is False and event.get('role') in
                    ('victim', 'cause', 'own_action', 'unclear')})
    if roles:
        row['stewards_roles'] = roles
        source_refs(row, 'stewards', 'rq_stewards', ledger.clock(stewards.get('source_published_at')))


def build_race(bf, krok):
    country = 'AU' if bf['state'] in AU else 'NZ' if bf['state'] == 'NZ' else None
    number = ledger.positive_int(bf.get('race_no'))
    if not country or not number or not bf.get('track') or not bf['runners']:
        return []
    runners = bf['runners']
    numbers = [ledger.positive_int(item['tab']) for item in runners]
    if None in numbers or len(set(numbers)) != len(numbers) or not all(item['name'] for item in runners):
        return []
    starters = [item for item in runners if item['result'] in ('WINNER', 'LOSER')]
    complete = len(starters) == len([item for item in runners if item['result'] != 'REMOVED'])
    field_size = len(starters) if complete and starters else None
    raw = (krok or {}).get('runners') or []
    if not starters or 5 * sum(bool(matched_krok(item, raw)) for item in starters) < 4 * len(starters):
        raw = []
        krok = None
    rows = []
    for runner, tab in zip(runners, numbers):
        match = matched_krok(runner, raw)
        name = match.get('name') or runner.get('display_name') or runner['name']
        day = bf['date']
        start = ledger.clock(bf.get('scheduled'))
        row = dict(date=day, country=country, meeting=bf['track'], race=number, number=tab, horse=name,
                   field_size=field_size, distance_m=bf['distance'], start_time=start.isoformat() if start else None,
                   race_class=(krok or {}).get('race_class'), period='history_validation' if day[:4] == '2023'
                   else 'history_dev', source='betfair+krok' if match else 'betfair')
        row['class_level'] = ledger.class_level(row['race_class'])
        source_refs(row, 'identity', 'betfair')
        # Scheduled-off prices are proxies, with no independently verified pre-race clock.
        # Keep them out of the pre-race market columns.
        if ledger.numeric(runner.get('back')) and runner['back'] > 1:
            row.update(scheduled_off_back=runner['back'], scheduled_off_source='betfair')
        if runner['result'] == 'REMOVED' or match.get('is_scratched') is True:
            if runner['result'] == 'REMOVED' and (not match or match.get('is_scratched') is not False):
                row.update(scratched=True, outcome_status='scratched')
                source_refs(row, 'outcome', 'betfair')
        elif match:
            position = ledger.positive_int(match.get('finish_position'))
            if ((position == 1 and runner['result'] == 'LOSER')
                    or (position and position > 1 and runner['result'] == 'WINNER')):
                position = None
            row.update(finish_position=position, finish_margin=num(match.get('margin')) if position else None,
                       sp=num(match.get('sp')), scratched=False if position else None)
            if position:
                row['outcome_status'] = 'ran'
                source_refs(row, 'outcome', 'krok')
            elif runner['result'] in ('WINNER', 'LOSER'):
                row['outcome_status'] = {'WINNER': 'win_flag_only', 'LOSER': 'loss_flag_only'}[runner['result']]
                source_refs(row, 'outcome', 'betfair')
        elif runner['result'] in ('WINNER', 'LOSER'):
            row['outcome_status'] = {'WINNER': 'win_flag_only', 'LOSER': 'loss_flag_only'}[runner['result']]
            source_refs(row, 'outcome', 'betfair')
        if match:
            row.update(barrier=ledger.positive_int(match.get('barrier')), weight_kg=num(match.get('weight')),
                       jockey=match.get('jockey'), trainer=match.get('trainer'),
                       track_condition=(krok or {}).get('track_condition') or (krok or {}).get('going'))
            if any(row.get(field) is not None for field in ('barrier', 'weight_kg', 'jockey', 'trainer', 'track_condition')):
                source_refs(row, 'today', 'krok')
            if row.get('track_condition'):
                row['track_condition_source'] = 'krok'
            in_run = (match.get('in_running') or {}).get('in_run') if isinstance(match.get('in_running'), dict) else None
            if day[:4] in ('2022', '2023') and isinstance(in_run, str) and re.fullmatch(r'\d+(?:[ ,;-]+\d+)*', in_run.strip()):
                row['in_running'] = [int(n) for n in re.findall(r'\d+', in_run)]
                source_refs(row, 'in_running', 'krok')
        rows.append(row)
    return rows


def runner_identity(row):
    # Preserve explicit country suffixes for longitudinal matching when native names have them.
    return row['country'], ledger.norm(row['horse'])


def apply_history(rows, histories, conflicts, write_day):
    counts = Counter(runner_identity(row) for row in rows)
    for row in rows:
        identity = runner_identity(row)
        history = histories[identity]
        if counts[identity] > 1:
            conflicts[identity] = row['date']
            history.clear()
            continue
        if write_day and history and all(start['date'] < row['date'] for start in history):
            ledger.prior_form(row, list(reversed(history)))
            source_refs(row, 'form', 'krok/betfair')
    # Update the history only after constructing all rows for this date.
    for row in rows:
        identity = runner_identity(row)
        if counts[identity] != 1 or row.get('scratched') is True:
            continue
        if row.get('outcome_status') in ('ran', 'win_flag_only', 'loss_flag_only'):
            treatment = dict(date=row['date'], position=row.get('finish_position'), margin=row.get('finish_margin'),
                             track_condition=row.get('track_condition'), distance_m=row.get('distance_m'),
                             race_class=row.get('race_class'), weight_kg=row.get('weight_kg'))
            histories[identity].append(treatment)
        else:
            # A known but unresolved start cannot be silently skipped.
            histories[identity].clear()


def collect(krok, betfair, factors, first, last, decrypt):
    histories, conflicts, cache = defaultdict(list), {}, {}
    rows = []
    seen_days = set()
    for path in sorted(betfair.glob('ANZ_Thoroughbreds_*.csv.gz')):
        try:
            month = partition(path, betfair, 'betfair', last)
        except ValueError:
            continue
        # Validate pathname before invoking the shared result reader.
        def allowed_day(value):
            return value.startswith(month.isoformat()[:7]) and FIRST.isoformat() <= value <= last.isoformat()

        days = observed(path, betfair, 'betfair', last,
                        lambda src: betfair_month(src, allow_date=allowed_day))
        for value in sorted(days):
            day = date.fromisoformat(value)
            if not FIRST <= day <= last or (day.year, day.month) != (month.year, month.month):
                continue
            seen_days.add(day)
            native = krok_days(krok, day, last, decrypt, cache)
            stewards = dated_auxiliary(factors, day, 'stewards', last) if day >= first else {}
            daily = []
            for race in sorted(days[value].values(), key=lambda x: str(x['market_id'])):
                match = krok_race(native, race['track'], race['race_no'])
                day_rows = build_race(race, match)
                note = meeting_record(stewards, normal(race['track'])) if stewards else {}
                for row in day_rows:
                    stewards_roles(row, note)
                daily.extend(day_rows)
            # Duplicated market/race identities cannot create duplicate ledger keys.
            keys = Counter(ledger.ledger_key(row) for row in daily)
            daily = [row for row in daily if keys[ledger.ledger_key(row)] == 1]
            apply_history(daily, histories, conflicts, first <= day <= last)
            if first <= day <= last:
                rows.extend(daily)
    return rows, dict(scanned_days=len(seen_days), history_identity_collisions=len(conflicts))


def report(rows):
    out = {}
    for source in SOURCES:
        group = [row for row in rows if source in row['source'].split('+')
                 or any(row.get(col) == source for col in ('stewards_source', 'sectionals_source'))]
        item = ledger.coverage(group)
        for field in ('track_condition', 'in_running'):
            count = sum(bool(row.get(field)) for row in group)
            item[f'with_{field}'] = count
            item[f'pct_with_{field}'] = round(100 * count / len(group), 2) if group else None
        item['status'] = ('retained_rows' if group else 'no_joined_rows') if source in (
            'krok', 'betfair', 'rq_stewards') else 'no_admitted_partition'
        out[source] = item
    return out


def replace_quarter(previous, rows, first, last):
    if any(not first.isoformat() <= row['date'] <= last.isoformat() for row in rows):
        raise ValueError('historical_row_outside_chunk')
    if any(row['date'][:4] != str(first.year) or not FIRST <= date.fromisoformat(row['date']) <= LAST
           for row in previous + rows):
        raise ValueError('invalid_historical_output_period')
    old_keys = {(row['date'], ledger.ledger_key(row)) for row in previous
                if first.isoformat() <= row['date'] <= last.isoformat()}
    new_keys = {(row['date'], ledger.ledger_key(row)) for row in rows}
    if len(new_keys) != len(rows) or old_keys - new_keys:
        raise ValueError('incomplete_or_duplicate_quarter')
    merged = [row for row in previous if not first.isoformat() <= row['date'] <= last.isoformat()] + rows
    return sorted(merged, key=lambda row: (row['date'], ledger.ledger_key(row)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('quarter')
    parser.add_argument('--krok', type=Path, required=True)
    parser.add_argument('--betfair', type=Path, required=True)
    parser.add_argument('--factors', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    first, last = quarter(args.quarter)
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Historical archive decryption is Actions-only')
    from operations.recovery_check import decryptor
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        rows, diagnostics = collect(args.krok, args.betfair, args.factors, first, last, decrypt)
    finally:
        cleanup()
    doc = dict(chunk=args.quarter, **diagnostics, **ledger.coverage(rows), sources=report(rows))
    for label in ('krok', 'betfair', 'factors'):
        source = getattr(args, label)
        tip = subprocess.run(['git', '-C', str(source), 'rev-parse', 'HEAD'],
                             check=True, capture_output=True, text=True)
        doc.setdefault('source_commits', {})[label] = tip.stdout.strip()
    print(json.dumps(doc, sort_keys=True))
    if args.write:
        if not rows:
            raise ValueError('empty_quarter')
        directory = args.archive / 'ledger' / 'history'
        path = directory / f'{first.year}.csv.gz'
        merged = replace_quarter(ledger.read_rows(path), rows, first, last)
        directory.mkdir(parents=True, exist_ok=True)
        path.write_bytes(ledger.csv_bytes(merged))
        coverage_dir = directory / 'coverage'
        coverage_dir.mkdir(exist_ok=True)
        (coverage_dir / f'{args.quarter}.json').write_text(json.dumps(doc, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
