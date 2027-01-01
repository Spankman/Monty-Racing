"""Add weight, class and track changes to the saved 2020-2023 Form Ledger from rows and reports already held.

    python -m operations.form_ledger_refresh ARCHIVE FACTORS [--write]

ARCHIVE has ledger/history/2020..2023.csv.gz. FACTORS has stewards/<date>/<code>.json (private branch factor-research).
Only the columns in form_ledger.CHANGE_FIELDS and a blank track_condition are ever set. Nothing from 2024 on is opened.
Run it again after any historical quarter is rebuilt, or that quarter loses its Queensland track ratings.

Queensland ratings come from stewards' reports, which are written after the meeting. They can include an upgrade or a
downgrade made during the day, so treat them as the official rating and not as what was known before race one.
"""
import argparse
from collections import Counter
from itertools import groupby
import json
from pathlib import Path
import re

from operations import form_ledger as ledger
from research.form_blend_dataset import num

YEARS = ('2020', '2021', '2022', '2023')
RAN = ('ran', 'win_flag_only', 'loss_flag_only')
# Racing Queensland report codes to ledger meeting names, each checked against shared dates on 2 Jan 2027.
QLD = dict(scst='Sunshine Coast', scpt='Sunshine Coast', twba='Toowoomba', doom='Doomben', ipsw='Ipswich', gcst='Gold Coast',
           gcpt='Gold Coast', town='Townsville', rock='Rockhampton', mkay='Mackay', crns='Cairns', gatt='Gatton', kcoy='Kilcoy',
           bdst='Beaudesert', roma='Roma', dalb='Dalby', warw='Warwick', emer='Emerald', bbrg='Bundaberg', barc='Barcaldine',
           than='Thangool', bown='Bowen', clon='Cloncurry', yepp='Yeppoon', inni='Innisfail', chin='Chinchilla', bird='Birdsville')


def ratings(factors):
    """{(date, meeting): rating}. Two reports for one track on one day must agree, or neither is used."""
    found = {}
    for path in sorted((factors / 'stewards').glob('202[0-3]-??-??/*.json')):
        code = re.split(r'[^a-z]', path.stem.lower())[0]
        if code not in QLD:
            continue
        doc = json.loads(path.read_bytes())
        value = str((doc.get('header') or {}).get('track_rating') or '').strip()
        if doc.get('date') != path.parent.name or not re.match(r'(?i)(firm|good|soft|heavy|synthetic|dirt)\b|(firm|good|soft|heavy)\d', value):
            continue
        found.setdefault((doc['date'], ledger.norm(QLD[code])), set()).add(value)
    return {key: values.pop() for key, values in found.items() if len({ledger.norm(v) for v in values}) == 1}


def refresh(rows, rated, last):
    """Replay one year in date order. `last` carries each horse's previous start between years and is updated."""
    for day, group in groupby(rows, key=lambda row: row['date']):
        if not '2020' <= day[:4] <= '2023':
            raise ValueError('year_not_authorised')
        group = list(group)
        names = Counter((row['country'], ledger.norm(row['horse'])) for row in group)
        for row in group:
            for field in ledger.CHANGE_FIELDS[:4]:
                row[field] = None
            if row.get('track_condition_source') == 'rq_stewards':
                row['track_condition'] = row['track_condition_source'] = None
            if row.get('track_condition'):
                row['track_condition_source'] = row.get('track_condition_source') or 'krok'
            elif row['country'] == 'AU' and (day, ledger.norm(row['meeting'])) in rated:
                row.update(track_condition=rated[day, ledger.norm(row['meeting'])], track_condition_source='rq_stewards')
            row['class_level'] = ledger.class_level(row['race_class'])
            who = row['country'], ledger.norm(row['horse'])
            # form_source is only set where the builder trusted this horse's earlier starts.
            if names[who] == 1 and row.get('form_source') and who in last:
                now = dict(weight_kg=num(row.get('weight_kg')), race_class=row['race_class'])
                ledger.since_last(now, last[who])
                row.update({k: now[k] for k in ledger.CHANGE_FIELDS if k in now})
        for row in group:
            who = row['country'], ledger.norm(row['horse'])
            if names[who] > 1:
                last.pop(who, None)
            elif str(row.get('scratched')).lower() != 'true':
                if row.get('outcome_status') in RAN:
                    last[who] = dict(weight_kg=num(row.get('weight_kg')), race_class=row['race_class'], track_condition=row.get('track_condition'))
                else:
                    last.pop(who, None)          # a start we cannot place must not be skipped over
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('factors', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    rated, last, ready = ratings(args.factors), {}, {}
    for year in YEARS:
        path = args.archive / 'ledger' / 'history' / f'{year}.csv.gz'
        rows = ledger.read_rows(path)
        if not rows:
            raise SystemExit(f'missing_year:{year}')
        before = [tuple(row.get(f) for f in ledger.FIELDS_V1 if f != 'track_condition') for row in rows]
        refresh(rows, rated, last)
        if before != [tuple(row.get(f) for f in ledger.FIELDS_V1 if f != 'track_condition') for row in rows]:
            raise SystemExit('unexpected_change_outside_new_columns')
        ready[path] = ledger.csv_bytes(rows)
        print(json.dumps(dict(year=year, rows=len(rows), pct={f: round(100 * sum(row.get(f) not in (None, '') for row in rows) / len(rows), 1)
                                                              for f in ['track_condition', 'class_change', *ledger.CHANGE_FIELDS[:4]]})))
    for path, data in ready.items() if args.write else ():
        path.write_bytes(data)


if __name__ == '__main__':
    main()
