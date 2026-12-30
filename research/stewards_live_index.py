"""Nightly index of live QLD stewards S3 flags (raced wide without cover), for the experimental V7 nudge.

Owner 30 Dec 2026 ("1 and 2"): track S3 live and apply a small experimental V7 nudge, overriding Study 7's
locked "no live changes" (Study 7 S3 was NEEDS DATA: dev A/E 1.093, 2023 A/E 1.32).
Reads stewards/<date>/<code>.json for live dates only (from 1 Nov 2026; the sealed period is never read) and
writes stewards/live-index/s3.json = {normalised horse name: [report dates]}. Attribution as in Study 7 Amendment 2.
"""
from datetime import date, timedelta
import json
import os
from pathlib import Path
import sys

from research.form_blend_dataset import horse_name
from research.study7_stewards_20261230 import flags

LIVE_FROM = date(2026, 11, 1)
KEEP_DAYS = 180
INDEX = 'stewards/live-index/s3.json'


def build(folder, today):
    first = max(LIVE_FROM, today - timedelta(days=KEEP_DAYS))
    index, reports = {}, 0
    # 30 Dec: TAS flags-only file (no reports kept, per Tasracing terms) merges into the same index.
    tas = Path(folder) / 'live-index' / 'tas_s3.json'
    if tas.is_file():
        for name, days in (json.loads(tas.read_text()).get('horses') or {}).items():
            for day in days:
                if first.isoformat() <= day <= today.isoformat():
                    index.setdefault(name, [])
                    if day not in index[name]:
                        index[name].append(day)
    for path in sorted(Path(folder).glob('*/*.json')):
        if path.parent.name == 'live-index':
            continue
        doc = json.loads(path.read_text())
        day = doc.get('date') or ''
        if not (first.isoformat() <= day <= today.isoformat()):
            continue
        reports += 1
        for rows in (doc.get('races') or {}).values():
            for row in rows:
                f = flags(row)
                if f and f['S3']:
                    name = horse_name(row.get('horse'))
                    if name:
                        index.setdefault(name, [])
                        if day not in index[name]:
                            index[name].append(day)
    return dict(schema='monty-stewards-s3-live/1', built_for=today.isoformat(), first=first.isoformat(),
                reports=reports, horses={k: sorted(v) for k, v in sorted(index.items())})


def main(argv):
    from zoneinfo import ZoneInfo
    from datetime import datetime
    from operations import acquire_rq_form
    today = datetime.now(ZoneInfo('Australia/Brisbane')).date()
    doc = build(argv[0], today)
    acquire_rq_form.BRANCH = 'factor-research'
    acquire_rq_form.commit({INDEX: json.dumps(doc, sort_keys=True, indent=1).encode()},
                           'Live stewards S3 index [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
    print(f"S3 live index: {doc['reports']} reports, {len(doc['horses'])} flagged horses since {doc['first']}")


if __name__ == '__main__':
    main(sys.argv[1:])
