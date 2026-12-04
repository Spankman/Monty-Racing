"""Add official Racing Queensland form inputs to a captured runner snapshot.

At capture time (pre-race) download the RQ form guides for the day's
Queensland race meetings (open data, personal non-commercial use), skip
barrier trials, and match a guide race to a captured race only when every
captured runner's saddlecloth and folded name appear in that guide race and
the distance agrees. Matched runners receive V6 inputs from `rq_form`.

Never raises and never overwrites an existing finite input. Any failure
leaves the snapshot unchanged and is recorded in the audit. Opt-in: runs only
when MONTY_RQ_FORM=on (set in the production workflow); anything else disables.
"""
import hashlib
import math
import os
import subprocess
import tempfile
from datetime import date

import rq_form

FEATURES = ('days_since_run_log', 'resuming_60d', 'quick_backup_7d', 'distance_change_km', 'up_200m', 'down_200m',
            'benchmark_class', 'benchmark_class_change', 'observed_starts_log', 'observed_win_rate',
            'last3_win_rate', 'last5_win_rate', 'year_starts_log', 'year_win_rate')


def _download(day, delay=0.5):
    from concurrent.futures import ThreadPoolExecutor
    from operations import acquire_rq_form as acquire

    def one(item):
        when, code = item
        name = f'frm_{acquire.file_code(code)}_{when:%Y%m%d}.pdf'
        url = f'{acquire.BASE}/RacingFile.ashx?path=/ThoroughbredMeetingFiles/{name}'
        status, body = acquire.get(url, 0)
        if status != 200 or not body.startswith(b'%PDF'):
            return None
        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, name)
            open(path, 'wb').write(body)
            text = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True,
                                  check=True, timeout=60).stdout.decode('utf-8', 'replace')
        return dict(code=code, url=url, pdf_sha256=hashlib.sha256(body).hexdigest(), text=text)
    # A few guides at a time (polite to RQ) instead of one after another: keeps capture-to-inference short.
    with ThreadPoolExecutor(max_workers=4) as pool:
        return [g for g in pool.map(one, acquire.meetings(day, day, delay)) if g]


def _match(group, guides):
    """Return the single guide race whose field contains every captured runner."""
    wanted = {(str(r['number']), rq_form.fold(r['horse'])) for r in group}
    distance = group[0].get('distance_km')
    found = []
    for guide in guides:
        for race in guide['races'].values():
            have = {(n, rq_form.fold(ru['name'])) for n, ru in race['runners'].items()}
            if wanted <= have and (distance is None or abs(distance * 1000 - race['distance_m']) < 1):
                found.append((guide, race))
    return found[0] if len(found) == 1 else None


def enrich(snapshot, day, *, fetch=_download):
    audit = dict(source='Racing Queensland open data form guides', status='NOT_RUN', guides=[], matched_races=[],
                 runners_enriched=0, features_added=0)
    if os.environ.get('MONTY_RQ_FORM', '').strip().lower() != 'on':
        audit['status'] = 'DISABLED'
        return audit
    try:
        day = day if isinstance(day, date) else date.fromisoformat(str(day))
        guides = []
        for guide in fetch(day):
            if not rq_form.is_race_meeting(guide['text']):
                audit['guides'].append(dict(code=guide['code'], url=guide['url'], pdf_sha256=guide['pdf_sha256'],
                                            used=False, reason='barrier trial guide'))
                continue
            guides.append(dict(guide, races=rq_form.parse(guide['text'])))
            audit['guides'].append(dict(code=guide['code'], url=guide['url'], pdf_sha256=guide['pdf_sha256'], used=True))
        groups = {}
        for row in snapshot.get('runners', []):
            groups.setdefault((row['meeting'], str(row['race'])), []).append(row)
        for (meeting, number), group in groups.items():
            match = _match(group, guides) if guides else None
            if not match:
                continue
            guide, race = match
            by_name = {rq_form.fold(ru['name']): ru for ru in race['runners'].values()}
            added = 0
            for row in group:
                values, _ = rq_form.features(day, race, by_name[rq_form.fold(row['horse'])])
                runner = by_name[rq_form.fold(row['horse'])]
                # Prior starts (date, venue, going; rider not parsed) for the Betfair going record.
                row.setdefault('_recent_runs', [(s['date'], s.get('venue') or '', s.get('going') or '', '')
                                                for s in runner['starts'] if s['date'] < str(day)])
                flag = rq_form.beaten_fav_step_up(day, race, by_name[rq_form.fold(row['horse'])])
                if flag is not None:
                    row['pi_beaten_fav_step_up'] = flag
                for name in FEATURES:
                    value = values.get(name)
                    current = row.get(name)
                    if value is not None and math.isfinite(value) and not (
                            isinstance(current, (int, float)) and math.isfinite(current)):
                        row[name] = value
                        added += 1
                audit['runners_enriched'] += bool(values)
            audit['features_added'] += added
            audit['matched_races'].append(dict(meeting=meeting, race=number, guide=guide['code'],
                                               guide_race=race['number'], features_added=added))
        audit['status'] = 'ENRICHED' if audit['matched_races'] else 'NO_MATCHING_QLD_RACES'
    except Exception as error:  # Never block selections.
        audit.update(status='RQ_FORM_UNAVAILABLE', reason=type(error).__name__)
    return audit
