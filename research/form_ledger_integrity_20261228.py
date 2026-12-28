"""Count ledger integrity and input coverage. No fitting or outcome performance."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import gzip
import json
import math
import os
from pathlib import Path

PIN = '389217b56db527668fbbbbd184e04106c2db5475'
YEARS = (2020, 2021, 2022, 2023)
FEATURES = ('runner_ref', 'horse_ref', 'form_source', 'days_since_last', 'prep_stage', 'wet_starts',
            'distance_change_m', 'class_change', 'track_condition', 'last_600m_s', 'in_running',
            'scheduled_off_back', 'odds', 'sp', 'start_time', 'form_time', 'today_time',
            'outcome_time', 'finish_position')


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def time(value):
    try:
        stamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return stamp if stamp.tzinfo else None


def inspect(rows, year):
    if year not in YEARS:
        raise ValueError('inadmissible_year')
    fields, daily_identity = {}, defaultdict(set)
    counts, known, sources = Counter(), Counter(), Counter()
    period = 'history_validation' if year == 2023 else 'history_dev'
    for row in rows:
        date_value = row.get('date')
        day = date.fromisoformat(date_value)
        if day.year != year or row.get('period') != period:
            raise ValueError('archive_period_mismatch')
        if row.get('country') != 'AU':
            continue
        counts['rows'] += 1
        for name in FEATURES:
            known[name] += bool(row.get(name))
        source = row.get('source')
        sources[source if source in ('betfair', 'betfair+krok') else 'other_or_missing'] += 1
        status = row.get('outcome_status')
        counts['binary_outcome_only'] += status in ('win_flag_only', 'loss_flag_only')
        counts['valid_bookmaker_sp'] += (number(row.get('sp')) or 0) > 1
        counts['valid_scheduled_off_back'] += (number(row.get('scheduled_off_back')) or 0) > 1
        start = time(row.get('start_time'))
        for group in ('form', 'today', 'market'):
            observed = time(row.get(f'{group}_time'))
            if start and observed:
                counts[f'{group}_with_comparable_clock'] += 1
                counts[f'{group}_clock_at_or_after_jump'] += observed >= start
        day_gap = number(row.get('days_since_last'))
        stage = row.get('prep_stage')
        counts['nonpositive_prior_gap'] += day_gap is not None and day_gap <= 0
        if stage:
            counts['prep_gap_inconsistent'] += (
                stage not in ('1', '2', '3') or day_gap is None or day_gap <= 0
                or (stage == '1') != (day_gap >= 60))
        if row.get('last5_positions'):
            positions = json.loads(row['last5_positions'])
            if not isinstance(positions, list) or len(positions) > 5:
                counts['invalid_last5_shape'] += 1
            else:
                counts['last5_any_unknown_position'] += any(value is None for value in positions)
                counts['last5_five_exact_positions'] += len(positions) == 5 and all(
                    type(value) is int and value > 0 for value in positions)
        race = row.get('race', '')
        venue = row.get('meeting', '').strip()
        horse = ''.join(c for c in row.get('horse', '').casefold() if c.isalnum())
        number_raw = number(row.get('number'))
        saddlecloth = int(number_raw) if number_raw and number_raw.is_integer() and number_raw > 0 else None
        if not venue or not race or not horse or saddlecloth is None:
            counts['invalid_runner_identity'] += 1
            continue
        key = date_value, venue.casefold(), race
        field = fields.setdefault(key, [set(), set(), set(), 0, False])
        if saddlecloth in field[0]:
            counts['duplicate_saddlecloth_rows'] += 1
        identity = saddlecloth, horse
        if identity in field[1]:
            counts['duplicate_runner_rows'] += 1
        field[0].add(saddlecloth)
        field[1].add(identity)
        field[2].add(number(row.get('field_size')))
        scratched = row.get('scratched') == 'true' or status == 'scratched'
        if not scratched:
            field[3] += 1
            daily_identity[(date_value, horse)].add(key)
        field[4] |= scratched
    for _, _, recorded, starters, has_scratched in fields.values():
        counts['with_scratchings'] += has_scratched
        counts['missing_field_size'] += None in recorded
        counts['conflicting_field_sizes'] += len(recorded - {None}) > 1
        counts['starter_count_mismatch'] += len(recorded) == 1 and None not in recorded and recorded != {starters}
    return dict(year=year, races=len(fields), racing_dates=len({key[0] for key in fields}),
                identity_on_multiple_races_same_day=sum(len(keys) > 1 for keys in daily_identity.values()),
                counts=dict(counts), populated=dict(known), row_sources=dict(sources))


def audit(root):
    results = {}
    for year in YEARS:
        path = root / f'{year}.csv.gz'
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('unsafe_partition_path')
        with gzip.open(path, 'rt', encoding='utf-8', newline='') as stream:
            results[str(year)] = inspect(csv.DictReader(stream), year)
    return results


def markdown(years):
    lines = ['Cody — Form Ledger engineering integrity audit (no new performance test).', '',
             '| Year | AU rows | Races | Duplicate saddlecloth rows | Same-day multi-race horse keys | Field-size mismatch | Exact finish | Bookmaker SP | Form clocks | Class change |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for year, item in years.items():
        c, p = item['counts'], item['populated']
        # Counters only hold keys that were incremented: a missing key means zero (e.g. no duplicates found).
        values = (c.get('rows', 0), item['races'], c.get('duplicate_saddlecloth_rows', 0),
                  item['identity_on_multiple_races_same_day'], c.get('starter_count_mismatch', 0),
                  p.get('finish_position', 0), c.get('valid_bookmaker_sp', 0), p.get('form_time', 0), p.get('class_change', 0))
        lines.append(f'| {year} | ' + ' | '.join(f'{count:,}' for count in values) + ' |')
    lines += ['', 'Same-day name keys are ambiguity flags. Historical rows with no form clock cannot independently prove provider publication before jump.',
              'Ledger — engineering-only archive check, A$0 and zero provider calls. No production or V7 change.']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Retained archive audit is Actions-only')
    data = audit(args.archive)
    card = markdown(data)
    from operations.private_delivery import Sink
    path = 'ledger/research/form-ledger-engineering-integrity-20261228.json'
    sink = Sink()
    sink.commit({path: json.dumps(dict(source_pin=PIN, years=data), sort_keys=True, indent=2).encode()},
                create_only=(path,), message='Archive Form Ledger engineering integrity counts [skip ci]')
    args.output.write_text(card)
    print(card)


if __name__ == '__main__':
    main()
