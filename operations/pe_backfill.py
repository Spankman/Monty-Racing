"""PuntersEdge Plus paced horse-form backfill (owner approved in principle, 9 Dec 2026, one month of Plus).

Prepared BEFORE paying so no paid days are wasted. Nothing here runs on Hobby: the backfill route is Plus-only
and every call checks the plan first (`/v1/usage`, 0 credits). Read-only data requests only: submit a horse
batch (free), read job status (free), collect delivered rows (3 credits per horse on delivery, re-reads free),
cancel uncollected horses (free). Never touches billing, account or wagering routes.

Safety:
* Hard credit stop: before every submit and collect, credits_remaining must stay above RESERVE (operations
  keep running on the same key). On a stop every open job is cancelled so no further horses are delivered.
* Budget: --max-horses caps total submitted horses for the run (probe = 20).
* Resumable: plain checkpoint `pe-backfill/state.json` (job ids, offsets, counts only - no licensed data).
* Dedupe: a horse already submitted (folded name) is never resubmitted; PuntersEdge also skips stored horses.
* Private: each collected page is encrypted to the owner certificate on branch `pe-backfill`
  (`pe-backfill/rows/<job>/<offset>.json.gz.cms`). Owner decision 9 Dec: private research only, no display
  or redistribution.

Unverified until day 1 (the public schema page was not readable): the submit body key (`horses`) and the
job status values. The probe (20 horses, about 60 credits) checks both before any bulk run. Documented: up to
500 horses per submit, 3 credits per delivered horse, `not_found` and `already_stored` free, results paged
by limit/offset; run fields date, track, race_number, trial, position, field_size, distance_m, going,
going_rating, jockey, weight_kg, barrier, sp, prices, margin_l, pir, placegetters; profile age_sex and
trainer; career totals. No race class, run-level trainer or gear.

Usage (GitHub Actions, PUNTERSEDGE_API_KEY + MONTY_PRIVATE_RESULTS_TOKEN):
    python -m operations.pe_backfill probe            # 20 horses, report depth/fields (day 1)
    python -m operations.pe_backfill run --max-horses 5000
    python -m operations.pe_backfill collect          # poll and collect open jobs only
    python -m operations.pe_backfill stop             # cancel every open job
"""
import argparse
import gzip
import json
import os
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

BASE = 'https://api.puntersedge.online'
SUBMIT = '/v1/racing/horses/backfill'
RESERVE = 12_000          # never let the shared key fall below this (a month of operations)
BATCH = 25                # provider allows 500; 500 timed out and 100 returned 504 three times (9 Dec)
PAGE = 50
CREDITS_PER_HORSE = 3
PLANS = {'plus', 'business', 'platform', 'scale', 'enterprise'}
STATE = 'pe-backfill/state.json'
BRANCH = 'pe-backfill'


class Stop(RuntimeError):
    pass


def fold(name):
    return ''.join(ch for ch in str(name).lower() if ch.isalnum())


class Backfill:
    """Minimal client for the four backfill routes and /v1/usage. Injectable opener for tests."""
    ROUTES = ('GET /v1/usage', 'POST ' + SUBMIT, 'GET ' + SUBMIT + '/', 'DELETE ' + SUBMIT + '/')

    def __init__(self, key=None, opener=None, sleeper=time.sleep):
        self.key = key or os.environ.get('PUNTERSEDGE_API_KEY', '')
        if not self.key:
            raise Stop('PuntersEdge key unavailable')
        self.open = opener or build_opener().open
        self.sleep = sleeper

    def call(self, method, path, params=None, body=None):
        if not any(f'{method} {path}'.startswith(r) for r in self.ROUTES):
            raise Stop(f'route not allowed: {method} {path}')
        url = BASE + path + ('?' + urlencode(params) if params else '')
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(5):
            req = Request(url, data=data, method=method, headers={
                'X-API-Key': self.key, 'Accept': 'application/json', 'Content-Type': 'application/json',
                'User-Agent': 'Monty-personal-research/1.0'})
            try:
                with self.open(req, timeout=180 if method == 'POST' else 60) as r:
                    raw = r.read(20_000_001)
                return json.loads(raw) if raw else {}
            except TimeoutError:
                if attempt < 4:
                    self.sleep(15 * (attempt + 1))
                    continue
                raise Stop('PuntersEdge timed out three times') from None
            except HTTPError as exc:
                if exc.code == 402:
                    raise Stop('credit allowance exhausted (402)') from None
                if exc.code == 403:
                    raise Stop('plan does not include backfill (403)') from None
                if exc.code in (429, 500, 502, 503, 504) and attempt < 4:
                    try:
                        delay = float(exc.headers.get('Retry-After', '5'))
                    except (TypeError, ValueError):
                        delay = 5
                    self.sleep(min(max(delay, 15 * (attempt + 1)), 120))
                    continue
                if exc.code == 422:
                    try:
                        body = json.loads(exc.read(4000) or b'{}')
                        detail = body.get('error') or body.get('message') or body.get('detail') or body
                    except Exception:
                        detail = ''
                    raise Rejected(f'PuntersEdge HTTP 422: {str(detail)[:200]}') from None
                raise Stop(f'PuntersEdge HTTP {exc.code}') from None
        raise Stop('PuntersEdge retries exhausted')

    def usage(self):
        u = self.call('GET', '/v1/usage')
        return dict(plan=str(u.get('plan', '')).lower(), remaining=int(u.get('credits_remaining', 0)))


LAST_USAGE = {}
STALE_HOURS = 12            # a job still short this long after submit is closed (undelivered rows are never charged)


class Rejected(Exception):
    """HTTP 422: the provider refused this request's content (nothing queued, nothing charged)."""


class TimeUp(Exception):
    """Run wall-clock budget reached: checkpoint and end cleanly (not a stop; nothing cancelled)."""


DEADLINE = [None]


def check_time():
    if DEADLINE[0] is not None and time.monotonic() >= DEADLINE[0]:
        raise TimeUp()


def guard(client, need, reserve=RESERVE):
    """Plus+ plan and enough credits above the reserve for `need` more credits, or Stop."""
    check_time()
    u = client.usage()
    LAST_USAGE.update(u, checked_at=datetime.now(timezone.utc).isoformat())
    if u['plan'] not in PLANS:
        raise Stop(f"plan '{u['plan']}' has no backfill: nothing submitted")
    if u['remaining'] - need < reserve:
        raise Stop(f"credit stop: {u['remaining']} remaining, {need} needed, reserve {reserve}")
    return u


def new_state():
    return dict(schema='monty.pe_backfill.v1', submitted=[], jobs={}, delivered=0, credits_charged=0,
                stopped=None, updated_at=None)


def submit(client, state, names, max_horses, reserve=RESERVE, save=None, every=None):
    """Submit not-yet-submitted horses in batches of 500 within the horse cap and credit guard."""
    seen = set(state['submitted'])
    todo = [n for n in dict.fromkeys(names) if fold(n) and fold(n) not in seen]
    room = max(0, max_horses - len(state['submitted']))
    todo = todo[:room]
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        guard(client, CREDITS_PER_HORSE * (len(batch) + open_horses(state)), reserve)
        post_batch(client, state, batch)
        if every and len(state['jobs']) % 10 == 0:
            every(state)                             # collect delivered horses while submitting (9 Dec: 25/min)
        if save:
            save(state)                              # checkpoint after every batch (resumable mid-run)
    return state


def post_batch(client, state, batch):
    """11 Dec: one batch drew HTTP 422 on every run and stopped the backfill at 20,563 horses. A refused batch is
    split in half until the refused name(s) are isolated; those are recorded in state['rejected'] and never resent.
    A 422 queues and charges nothing."""
    try:
        out = client.call('POST', SUBMIT, body=dict(horses=batch))
    except Rejected as exc:
        if len(batch) == 1:
            state.setdefault('rejected', []).append(dict(horse=fold(batch[0]), reason=str(exc)[:240]))
            state['submitted'].append(fold(batch[0]))
            return
        half = len(batch) // 2
        post_batch(client, state, batch[:half])
        post_batch(client, state, batch[half:])
        return
    job = str(out.get('job_id') or out.get('id'))
    state['jobs'][job] = dict(offset=0, submitted=len(batch), queued=out.get('queued'),
                              already_stored=out.get('already_stored'), not_found=out.get('not_found'),
                              done=False, submitted_at=datetime.now(timezone.utc).isoformat())
    state['submitted'] += [fold(n) for n in batch]


def open_horses(state):
    return sum(max(0, (j.get('submitted') or 0) - j.get('offset', 0)) for j in state['jobs'].values() if not j['done'])


def collect(client, state, store, reserve=RESERVE):
    """Read every open job from its checkpoint offset; store each page encrypted before advancing."""
    pages = 0
    for job, j in state['jobs'].items():
        if j['done']:
            continue
        guard(client, 0, reserve)
        status = client.call('GET', f'{SUBMIT}/{job}')
        while True:
            page = client.call('GET', f'{SUBMIT}/{job}/results', params=dict(limit=PAGE, offset=j['offset']))
            rows = page.get('rows') or []
            if not rows:
                break
            store(job, j['offset'], rows)                     # stored before the offset moves (resumable)
            got = sum(1 for r in rows if r.get('available', True))
            j['offset'] += len(rows)
            state['delivered'] += got
            state['credits_charged'] += CREDITS_PER_HORSE * got
            pages += 1
        # 11 Dec: no job was ever marked done (818 open), so every collect pass re-polled them all.
        # A job is done once every submitted horse is delivered or not found, or when the provider says so,
        # or when it has been short for STALE_HOURS (rows never delivered are never charged).
        expected = (j.get('submitted') or 0) - len(j.get('not_found') or [])
        age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(j['submitted_at'])).total_seconds() / 3600 \
            if j.get('submitted_at') else 0
        if (j['offset'] >= expected
                or str(status.get('status', '')).lower() in ('done', 'complete', 'completed', 'finished', 'succeeded', 'success')
                or age_h >= STALE_HOURS):
            j['done'] = True
            if j['offset'] < expected:
                j['short'] = expected - j['offset']
    return pages


def stop_all(client, state, reason):
    for job, j in state['jobs'].items():
        if not j['done']:
            try:
                client.call('DELETE', f'{SUBMIT}/{job}')
            except Stop:
                pass
            j['done'] = True
            j['cancelled'] = True
    state['stopped'] = reason
    return state


def probe_report(rows):
    """Day-1 depth and fields check (aggregates only)."""
    runs = [r for row in rows for r in ((row.get('form') or {}).get('runs') or [])]
    dates = sorted(r['date'] for r in runs if r.get('date'))
    fields = sorted({k for r in runs for k, v in r.items() if v not in (None, '', [])})
    return dict(horses=len(rows), available=sum(bool(r.get('available', True)) for r in rows),
                ambiguous=sum(bool((r.get('form') or {}).get('ambiguous')) for r in rows), runs=len(runs),
                earliest=dates[0] if dates else None, latest=dates[-1] if dates else None,
                runs_before_2024=sum(d < '2024-01-01' for d in dates), runs_before_2021=sum(d < '2021-01-01' for d in dates),
                fields=fields, meets_2020_23=bool(dates) and dates[0] < '2021-01-01')


def encrypted_store(sink, collected=None):
    from operations.quote_archive import encrypt

    def store(job, offset, rows):
        if collected is not None:
            collected.extend(rows)
        raw = gzip.compress(json.dumps(rows, separators=(',', ':')).encode(), mtime=0)
        sink.commit({f'pe-backfill/rows/{job}/{offset:06d}.json.gz.cms': encrypt(raw)},
                    message=f'PE backfill {job} @{offset} (encrypted, private research) [skip ci]')
    return store


def horse_names(store_raw, since='2024-01-01', limit=None):
    """Horses from Monty's Betfair history store, most recently raced first (live value first)."""
    from operations.betfair_history_enrichment import load_store
    from datetime import date
    floor = date.fromisoformat(since).toordinal()
    latest = {h: max(r[0] for r in runs) for h, runs in load_store(store_raw).items() if runs}
    names = [h for h, o in sorted(latest.items(), key=lambda kv: -kv[1]) if o >= floor]
    return names[:limit] if limit else names


def todays_runners(sink, day=None):
    """Horse names from today's private forecasts (every scored race), so live runners are backfilled first."""
    from zoneinfo import ZoneInfo
    day = day or datetime.now(ZoneInfo('Australia/Brisbane')).date().isoformat()
    names = []
    try:
        for entry in sink.api(f'contents/runs/{day}?ref=monty-operational-private-results', optional=True) or []:
            raw = sink.read(f"runs/{day}/{entry['name']}/forecast.json")
            for race in (json.loads(raw).get('races') or []) if raw else []:
                for r in ((race.get('models') or {}).get('V6') or {}).get('ranked_runners') or []:
                    if r.get('horse'):
                        names.append(r['horse'])
    except Exception:
        pass
    return list(dict.fromkeys(names))


def main(argv=None):
    from operations.private_delivery import Sink
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['probe', 'run', 'collect', 'stop'])
    p.add_argument('--max-horses', type=int, default=0)
    p.add_argument('--names-file', help='horse names, one per line (default: Betfair history store)')
    p.add_argument('--wait-minutes', type=int, default=30, help='collect loop length')
    p.add_argument('--since', default='2025-06-01', help='store horses raced on/after this date (PE depth starts mid-2025)')
    p.add_argument('--budget-minutes', type=int, default=0, help='end cleanly (checkpoint) after this long; 0 = no limit')
    args = p.parse_args(argv)
    sink = Sink(branch=BRANCH)
    raw = sink.read(STATE)
    state = json.loads(raw) if raw else new_state()
    if args.action != 'stop':
        state['stopped'] = None            # a stop is per run; a stale one must not mark a good run as failed
    client = Backfill()
    if args.budget_minutes:
        DEADLINE[0] = time.monotonic() + 60 * args.budget_minutes
    remaining_names = None
    cap = None
    collected = []
    store = encrypted_store(sink, collected)
    try:
        if args.action == 'stop':
            stop_all(client, state, 'owner/operator stop')
        else:
            if args.action in ('probe', 'run'):
                cap = 20 if args.action == 'probe' else (args.max_horses or 33000)   # 0 = owner-approved ~32k target (11 Dec: 0 submitted nothing)
                if args.names_file:
                    names = [n.strip() for n in open(args.names_file) if n.strip()]
                else:
                    # Today's runners first (live value), then every store horse raced since --since.
                    with open(os.environ['MONTY_BETFAIR_HISTORY_PATH'], 'rb') as fh:   # Betfair store checkout
                        names = todays_runners(Sink()) + horse_names(fh.read(), since=args.since)
                seen = set(state['submitted'])
                remaining_names = len({fold(n) for n in names if fold(n)} - seen)
                def save(s):
                    s['updated_at'] = datetime.now(timezone.utc).isoformat()
                    sink.commit({STATE: json.dumps(s, indent=1).encode()}, message='PE backfill checkpoint [skip ci]')
                submit(client, state, names, cap, save=save, every=lambda s: collect(client, s, store))
            end = time.monotonic() + 60 * args.wait_minutes
            while time.monotonic() < end and open_horses(state):
                collect(client, state, store)
                time.sleep(60)
            collect(client, state, store)
    except TimeUp:
        print(json.dumps(dict(stage='pe_backfill_time_budget', note='checkpointed; next run resumes')))
    except Stop as exc:
        stop_all(client, state, str(exc))
        print(json.dumps(dict(stage='pe_backfill_stop', reason=str(exc))))
    finally:
        state['updated_at'] = datetime.now(timezone.utc).isoformat()
        if LAST_USAGE:
            state['account'] = dict(LAST_USAGE)          # provider-reported credits, not our estimate
        sink.commit({STATE: json.dumps(state, indent=1).encode()}, message='PE backfill checkpoint [skip ci]')
    remaining = None if remaining_names is None else len({fold(n) for n in names if fold(n)} - set(state['submitted']))
    summary = dict(stage='pe_backfill', action=args.action, delivered=state['delivered'],
                   credits_charged_estimate=state['credits_charged'], credits_remaining=LAST_USAGE.get('remaining'),
                   open_jobs=sum(not j['done'] for j in state['jobs'].values()), open_horses=open_horses(state),
                   remaining_names=remaining, rejected=len(state.get('rejected', [])),
                   last_rejection=(state.get('rejected') or [{}])[-1].get('reason'), stopped=state['stopped'],
                   # Astra audit #1: once the authorised cap is used, only unfinished jobs justify another run.
                   horse_cap=cap, cap_reached=bool(cap is not None and len(state['submitted']) >= cap))
    if args.action == 'probe':
        summary['probe'] = probe_report(collected)
    print(json.dumps(summary, indent=1))
    with open('backfill-summary.json', 'w') as fh:
        json.dump(summary, fh)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as fh:
            fh.write('## PuntersEdge backfill (aggregates only)\n```json\n' + json.dumps(summary, indent=1) + '\n```\n')
    return 0 if not state['stopped'] or args.action == 'stop' else 2


if __name__ == '__main__':
    sys.exit(main())
