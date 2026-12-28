"""Run the 15 missing Study 7 windows in one archived-source job."""
from datetime import date
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from research import rq_stewards as rq

FIRST = date(2020, 5, 1)
LAST = date(2023, 12, 31)
INVENTORY = 'state/rq-stewards-study7-calendars.json'
SUMMARY = 'coverage/rq-stewards-study7-2020-2023.json'
YEAR_MONTH = re.compile(r'202[0-3]-(?:0[1-9]|1[0-2])')
KEY = re.compile(r'(202[0-3]-\d{2}-\d{2})/[a-z0-9_-]+')


def scoped_months():
    return [f'{year}-{month:02d}' for year, month in rq.calendar_months(FIRST, LAST)]


def verified_entry(entry):
    return entry.get('status') == 'stored' or (
        entry.get('status') in rq.NO_RACING and entry.get('classification_verified') is True)


def retained_reader(read):
    def retained(key, entry):
        evidence = entry.get('evidence_path', '')
        match = re.fullmatch(re.escape(f'raw/rq-stewards/{key}-') + r'([a-f0-9]{64})\.html\.gz', evidence)
        if entry.get('status') != 'parse_no_runner_rows' or match is None:
            return None
        raw = read(evidence)
        if raw is None:
            return None
        raw = gzip.decompress(raw)
        if sha256(raw).hexdigest() != match[1]:
            raise RuntimeError('Retained report hash mismatch')
        return raw
    return retained


def discover(http, archives):
    for month in scoped_months():
        if month not in archives:
            y, m = map(int, month.split('-'))
            status, body = http.get(f'/racing/full-calendar/{y}/{m}')
            if status != 200:
                raise SystemExit(f'Study 7 stopped: official calendar {month} returned {status}')
            keys = {f'{d[:4]}-{d[4:6]}-{d[6:]}/{code.lower()}'
                    for code, d in rq.MEETING.findall(body.decode('utf-8', 'replace'))
                    if d.startswith(month.replace('-', ''))}
            if not keys:
                raise SystemExit(f'Study 7 stopped: no meeting links found in {month} calendar')
            archives[month] = sorted(keys)
        if (not YEAR_MONTH.fullmatch(month) or not archives[month]
                or len(set(archives[month])) != len(archives[month])):
            raise ValueError('Invalid Study 7 inventory month')
        for key in archives[month]:
            found = KEY.fullmatch(key)
            if not found or not key.startswith(month + '-') or not FIRST <= date.fromisoformat(found[1]) <= LAST:
                raise ValueError('Study 7 inventory escaped its authorised date range')


def repair_retained(state, read, save, limit):
    """Reparse failed archive bytes, including failures in already accepted windows."""
    from collections import defaultdict

    groups = defaultdict(dict)
    retained = retained_reader(read)
    for key, entry in sorted(state.items()):
        if not KEY.fullmatch(key) or not FIRST.isoformat() <= key[:10] <= LAST.isoformat():
            continue
        if raw := retained(key, entry):
            groups[key[:7]][key] = raw

    class Offline:
        def get(self, path):
            raise RuntimeError('Offline repair attempted a network request')

    replayed = 0
    for month, files in groups.items():
        keys = list(files)
        for offset in range(0, len(keys), limit):
            chunk = keys[offset:offset + limit]
            rq.collect(date.fromisoformat(chunk[0][:10]), date.fromisoformat(chunk[-1][:10]),
                       http=Offline(), state=state, save=save, limit=limit,
                       inventories={month: chunk}, retained=lambda key, _: files[key], archive_replay=True)
            replayed += len(chunk)
    fixed = sum(verified_entry(state[key]) for files in groups.values() for key in files)
    return replayed, fixed


def coverage(state, inventories, prior_verified):
    out = {}
    for year in range(2020, 2024):
        all_months = [f'{year}-{month:02d}' for month in range(1, 13)]
        keys = {k for month in all_months for k in inventories.get(month, ())}
        complete_months = set(month for month in all_months if month in inventories)
        if year == 2020 and prior_verified:
            complete_months.update(all_months[:4])
            keys.update(k for k in state if KEY.fullmatch(k) and '2020-01-01/' <= k < '2020-05-01/')
        known = keys | {k for k in state if KEY.fullmatch(k) and k[:4] == str(year)
                        and k[:7] not in complete_months}
        items = [state.get(k, {}) for k in known]
        if year == 2020 and prior_verified:
            # January's accepted #807 receipt predates classification_verified.
            items = [dict(state[k], classification_verified=True)
                     if k.startswith('2020-01-') and state.get(k, {}).get('status') in ('abandoned', 'trial')
                     else state.get(k, {}) for k in known]
        out[str(year)] = dict(
            expected=len(keys) if len(complete_months) == 12 else None, discovered=len(keys),
            compared_months=len(complete_months),
            stored=sum(e.get('status') == 'stored' for e in items),
            no_report=sum(e.get('status') == 'no_report' and verified_entry(e) for e in items),
            abandoned=sum(e.get('status') == 'abandoned' and verified_entry(e) for e in items),
            trials=sum(e.get('status') == 'trial' and verified_entry(e) for e in items),
            parse_failures=sum(e.get('status') == 'parse_no_runner_rows' for e in items),
            still_missing=sum(not verified_entry(e) for e in items))
    return out


def markdown(years, accepted, stop=None):
    lines = ['Study 7 Queensland stewards backfill · May 2020–December 2023',
             f'{accepted}/15 requested windows have accepted receipts.',
             '',
             '| Year | Expected meetings | Stored | Verified no report | Confirmed abandoned | Trials | Parse failures | Still missing |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for year, item in years.items():
        expected = item['expected'] if item['expected'] is not None else f"unknown ({item['discovered']} identified)"
        missing = str(item['still_missing']) if item['expected'] is not None else f"≥{item['still_missing']}"
        values = [item[col] for col in ('stored', 'no_report', 'abandoned', 'trials', 'parse_failures')]
        lines.append(f'| {year} | {expected} | ' + ' | '.join(map(str, values)) + f' | {missing} |')
    lines += ['', 'Parse failures are included in still missing. Earlier 2020 counts reuse the accepted Jan–Apr checks.',
              'Raw and runner records stayed private. No paid calls and no sealed dates.']
    if stop:
        lines += [f'Collection paused · {stop}']
    return '\n'.join(lines) + '\n'


def run(*, state, inventories, get_receipt, read, save, http, limit, reset_robots, announce):
    prior = get_receipt(date(2020, 2, 1), date(2020, 4, 30))
    from collections import Counter
    january = Counter(row.get('status') for key, row in state.items()
                      if KEY.fullmatch(key) and key.startswith('2020-01-'))
    spring = sum(bool(KEY.fullmatch(key)) and '2020-02-01/' <= key < '2020-05-01/' for key in state)
    earlier = (prior.get('accepted') is True and prior.get('coverage', {}).get('meetings') == spring == 218
               and january == {'stored': 35, 'trial': 5, 'abandoned': 4})
    windows = [(start, end) for start, end in rq.quarter_windows() if FIRST <= start <= end <= LAST]
    accepted, stop, active = 0, None, None
    repair_note = ''
    try:
        if not earlier:
            raise SystemExit('Earlier 2020 acceptance checkpoint does not reconcile')
        failures_to_replay = sum(row.get('status') == 'parse_no_runner_rows'
                                 for key, row in state.items() if KEY.fullmatch(key)
                                 and FIRST.isoformat() <= key[:10] <= LAST.isoformat())
        replayed, fixed = repair_retained(state, read, save, limit)
        repair_note = f'Offline replay: {fixed}/{replayed} retained failures resolved.'
        print(repair_note, flush=True)
        if fixed != failures_to_replay:
            raise SystemExit(f'Offline repair unresolved: {failures_to_replay - fixed} retained failures remain')
        reset_robots()
        discover(http, inventories)
        save({INVENTORY: rq.encode(inventories)})
        for start, end in windows:
            active = start, end
            existing = get_receipt(start, end)
            if existing.get('accepted') is not True:
                reset_robots()
                attempted = set()
                while True:
                    before = len(attempted)
                    try:
                        rq.collect(start, end, http=http, state=state, save=save, limit=limit, quarterly=True,
                                   inventories=inventories, attempted_keys=attempted, retained=retained_reader(read))
                    except rq.ReportLimit:
                        if len(attempted) <= before:
                            raise RuntimeError('No resumable chunk progress')
                        continue
                    break
                expected = {key for year, month in rq.calendar_months(start, end)
                            for key in inventories[f'{year}-{month:02d}']}
                rq.check_quarter(state, start, end, expected=expected)
                summary = rq.coverage({key: value for key, value in state.items()
                                       if start.isoformat() <= key[:10] <= end.isoformat()})
                save({rq.quarter_receipt(start, end): rq.encode(dict(
                    accepted=True, robots_sha256=http.robots_sha256, coverage=summary))})
            accepted += 1
    except SystemExit as exc:
        stop = str(exc)
        if active and not stop.startswith('Quarter ' + str(active[0]) + ' to'):
            start, end = active
            keys = {key for year, month in rq.calendar_months(start, end)
                    for key in inventories.get(f'{year}-{month:02d}', ())}
            scoped = {key: state[key] for key in keys if key in state}
            totals = rq.coverage(scoped)
            metrics = rq.quarter_metrics(scoped, keys, totals['reports'],
                                         totals['failures'].get('parse_no_runner_rows', 0), start, end)
            stop = f'{metrics}. {stop}'
        raise SystemExit(stop) from None
    except Exception as exc:
        stop = f'Archive or parser error ({type(exc).__name__})'
        raise SystemExit(stop) from None
    finally:
        years = coverage(state, inventories, earlier)
        notice = markdown(years, accepted, stop)
        announce(notice + (f'\n{repair_note}\n' if repair_note else ''))
        save({INVENTORY: rq.encode(inventories), SUMMARY: rq.encode(dict(
            years=years, accepted_windows=accepted, paused=bool(stop), stop_reason=stop, replay=repair_note))})
    return years


def main(limit):
    from operations import acquire_rq_form
    from operations.private_delivery import Sink

    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    archive = Sink(token=token, branch=rq.BRANCH)
    state = rq.state_from_archive(token)
    inventories = rq.state_from_archive(token, INVENTORY)
    baseline = rq.state_from_archive(token, rq.ROBOTS_BASELINE)
    http = rq.QueenslandHTTP()
    acquire_rq_form.BRANCH = rq.BRANCH

    def save(files):
        acquire_rq_form.commit(files, 'Study 7 Queensland stewards checkpoint [skip ci]', token)

    def reset_robots():
        http.robots = None  # Recheck each quarter while preserving the same delay clock.
        if not http.load_robots():
            raise SystemExit('Study 7 stopped: robots.txt unavailable')
        if not baseline or baseline.get('sha256') != http.robots_sha256:
            raise SystemExit('Study 7 stopped: retained robots policy missing or changed')

    def announce(report):
        if path := os.environ.get('STUDY7_REPORT'):
            Path(path).write_text(report, encoding='utf-8')
        print(report, flush=True)

    run(state=state, inventories=inventories,
        get_receipt=lambda start, end: rq.state_from_archive(token, rq.quarter_receipt(start, end)),
        read=archive.read, save=save, http=http, limit=limit, reset_robots=reset_robots, announce=announce)
