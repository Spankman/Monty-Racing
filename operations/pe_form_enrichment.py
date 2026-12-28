"""Add PuntersEdge race form (/v1/racing/form) as V6 history inputs.

Used for races the official RQ guides did not cover. One call per race
(3 credits) returns up to ten held runs per runner. PuntersEdge holds runs
only from mid-2025, so career totals are incomplete: career-wide inputs are
left missing rather than guessed. Inputs computed (frozen V6 formulas):
  last start: days_since_run_log, resuming_60d, quick_backup_7d,
              distance_change_km, up_200m, down_200m, benchmark_class_change,
              jockey_changed, trainer_changed (today's rider/trainer vs last run)
  recent:     last3_win_rate (>=3 held runs), last5_win_rate (>=5)
  year:       year_starts_log / year_win_rate when the 365-day window is
              fully held
Only runs with status 'ran' dated strictly before race day are used.

Also sets the Provisional Intelligence input `pi_beaten_fav_step_up` (owner
decision 4 Dec 2026: apply QLD findings nationally) from the last held run:
favourite (sp_note F/EF), not first, today >=200 m longer. Runs without a
recorded SP leave it unset (neutral). An RQ-derived value is never overwritten.

Economy: responses are cached per race per day in the private archive, so
repeat requests the same day cost nothing; a per-run race cap bounds spend.
Opt-in (MONTY_PE_FORM=on). Never raises, never overwrites an existing input.
"""
import json
import math
import os
from datetime import date, datetime, timezone

import rq_form

RUNS = 10
FEATURES = ('days_since_run_log', 'resuming_60d', 'quick_backup_7d', 'distance_change_km', 'up_200m', 'down_200m',
            'benchmark_class_change', 'last3_win_rate', 'last5_win_rate', 'year_starts_log', 'year_win_rate',
            'jockey_changed', 'trainer_changed')
UNKNOWN_PEOPLE = {'', 'notnotified', 'tba', 'unknown', 'nonrider', 'nan', 'none', '0', 'vacant'}


def person(name):
    """V6 clean_person, made order-insensitive: PuntersEdge writes some names surname-first."""
    if not isinstance(name, str):
        return ''
    flat = ''.join(ch for ch in name.lower() if ch.isalnum())
    if flat in UNKNOWN_PEOPLE:
        return ''
    return ' '.join(sorted(''.join(ch for ch in tok if ch.isalnum()) for tok in name.lower().replace('&', ' ').split()
                           if any(ch.isalnum() for ch in tok)))


def features(day, distance_m, current_bm, runner, coverage_from=None):
    day = day if isinstance(day, date) else date.fromisoformat(str(day))
    held = runner.get('runs') or []
    ran = sorted((r for r in held if r.get('status') == 'ran' and r.get('date') and r['date'] < day.isoformat()),
                 key=lambda r: r['date'])
    out = {}
    if ran:
        last = ran[-1]
        days = (day - date.fromisoformat(last['date'])).days
        out.update(days_since_run_log=math.log1p(min(days, 730)), resuming_60d=float(days >= 60),
                   quick_backup_7d=float(days <= 7))
        if distance_m and last.get('distance_m'):
            change = distance_m - last['distance_m']
            out.update(distance_change_km=change / 1000, up_200m=float(change >= 200), down_200m=float(-change >= 200))
        for role in ('jockey', 'trainer'):
            now, before = person(runner.get(role)), person(last.get(role))
            if now and before:
                out[role + '_changed'] = float(now != before)
        last_bm = rq_form.numeric_class(last.get('race_class'))
        if current_bm is not None and math.isfinite(current_bm) and math.isfinite(last_bm):
            out['benchmark_class_change'] = current_bm - last_bm
    wins = [1.0 if r.get('position') == 1 else 0.0 for r in ran]
    if len(wins) >= 3:
        out['last3_win_rate'] = (sum(wins[-3:]) + .3) / 6
    if len(wins) >= 5:
        out['last5_win_rate'] = (sum(wins[-5:]) + .5) / 10
    # The year is fully known if fewer runs were held than requested (all
    # returned) and holdings cover the whole year, or the oldest returned run
    # is already outside the year.
    year_start = date.fromordinal(day.toordinal() - 365)
    oldest = date.fromisoformat(min(r['date'] for r in held)) if held else None
    covered = coverage_from and date.fromisoformat(coverage_from) <= year_start
    if (len(held) < RUNS and covered) or (oldest and oldest < year_start):
        within = [w for r, w in zip(ran, wins) if date.fromisoformat(r['date']) >= year_start]
        out.update(year_starts_log=math.log1p(len(within)), year_win_rate=(sum(within) + .5) / (len(within) + 5))
    return out


def beaten_fav_step_up(day, distance_m, runner):
    """1.0/0.0 as in rq_form.beaten_fav_step_up; None when the last run has no SP or distance."""
    day = day if isinstance(day, date) else date.fromisoformat(str(day))
    ran = sorted((r for r in runner.get('runs') or [] if r.get('status') == 'ran' and r.get('date')
                  and r['date'] < day.isoformat()), key=lambda r: r['date'])
    if not ran or not ran[-1].get('sp') or not distance_m or not ran[-1].get('distance_m'):
        return None
    last = ran[-1]
    return float(last.get('sp_note') in ('F', 'EF') and last.get('position') != 1
                 and distance_m - last['distance_m'] >= 200)


LAST_USAGE = []


CARD_REQUEST_BUDGET = 10
FORM_RACE_COST = 3


def combined_form_allowance(form_limit, board_usage):
    """Derive a shared cap from the approved board and form request budgets."""
    combined_limit = CARD_REQUEST_BUDGET + form_limit * FORM_RACE_COST
    spent = (board_usage or {}).get('total_credits')
    if type(spent) is not int or spent < 0:
        return combined_limit, 0
    return combined_limit, min(form_limit, max(0, combined_limit - spent) // FORM_RACE_COST)


OPERATIONAL_RESERVE = 500


def reserve_cap(cap, account, board_usage):
    """Astra audit #4: form races the protected 500-credit reserve still allows after the board capture.
    `account` is the /v1/usage reading taken before the board (credits_remaining); unknown leaves cap as is."""
    remaining = (account or {}).get('credits_remaining')
    spent = (board_usage or {}).get('total_credits')
    if type(remaining) is not int:
        return cap
    spent = spent if type(spent) is int and spent >= 0 else 0
    return max(0, min(cap, (remaining - spent - OPERATIONAL_RESERVE) // FORM_RACE_COST))


def _fetch(race_ids, cap):
    from puntersedge_adapter import Client
    client = Client(budget=cap * FORM_RACE_COST)
    LAST_USAGE[:] = []
    client.usage = LAST_USAGE  # measured per-call credits (X-Credits-Cost) for the run receipt
    from concurrent.futures import ThreadPoolExecutor

    def one(rid):           # Astra audit #5: one failed request must not lose the paid responses beside it
        try:
            return rid, client.get('/v1/racing/form', dict(race_id=rid, runs=RUNS), command='MONTY_LIVE')
        except Exception:   # noqa: BLE001
            return rid, None
    # Parallel requests (well under the provider's 60/minute limit at cap 15): cuts capture-to-inference time.
    with ThreadPoolExecutor(max_workers=5) as pool:
        got = list(pool.map(one, race_ids))
    return {rid: form for rid, form in got if form is not None}


def enrich(snapshot, day, discovered, *, fetch=None, cache=None, board_usage=None, account=None, v7_form_inputs=None):
    audit = dict(source='PuntersEdge /v1/racing/form', status='NOT_RUN', races_enriched=[], fetched=0,
                 cached=0, features_added=0, credits_estimate=0)
    if os.environ.get('MONTY_PE_FORM', '').strip().lower() != 'on':
        audit['status'] = 'DISABLED'
        return audit
    try:
        cap = int(os.environ.get('MONTY_PE_FORM_MAX_RACES', '15'))
        if board_usage is not None:
            limit, cap = combined_form_allowance(cap, board_usage)
            audit.update(combined_request_budget=limit, board_credits=board_usage.get('total_credits'),
                         form_race_budget=cap)
        if account is not None:
            cap = reserve_cap(cap, account, board_usage)
            audit['reserve_form_race_budget'] = cap
        ids = {(str(r.get('meeting', '')).casefold(), str(r.get('race'))): r.get('race_id') for r in discovered or []}
        groups = {}
        for row in snapshot.get('runners', []):
            groups.setdefault((row['meeting'], str(row['race'])), []).append(row)
        # Skip races that already have history inputs (e.g. from RQ).
        wanted = {key: ids.get((key[0].casefold(), key[1])) for key, rows in groups.items()
                  if not any(isinstance(r.get('days_since_run_log'), float) for r in rows)}
        wanted = {k: v for k, v in wanted.items() if v}
        store = cache if cache is not None else _ArchiveCache(day)
        forms, missing = {}, []
        from concurrent.futures import ThreadPoolExecutor
        rids = list(wanted.values())
        with ThreadPoolExecutor(max_workers=8) as pool:  # archive reads in parallel (one API call each)
            hits = list(pool.map(store.get, rids))
        for rid, hit in zip(rids, hits):
            if hit is not None:
                forms[rid] = hit; audit['cached'] += 1
            else:
                missing.append(rid)
        if len(missing) > cap:
            audit['budget_deferred_races'] = len(missing) - cap
        missing = missing[:cap]
        if missing:
            fetched = (fetch or _fetch)(missing, cap)
            if fetch is None:
                from operations.data_acquisition import usage_summary
                audit['credits_measured'] = usage_summary(LAST_USAGE)
            for rid, form in fetched.items():
                forms[rid] = form; store.put(rid, form)
            audit['fetched'] = len(fetched); audit['credits_estimate'] = 3 * len(fetched)
            store.flush()
        for key, rid in wanted.items():
            form = forms.get(rid)
            if not form:
                continue
            by = {(str(r.get('number')), rq_form.fold(r.get('name', ''))): r for r in form.get('runners', [])}
            added = 0
            for row in groups[key]:
                runner = by.get((str(row['number']), rq_form.fold(row['horse'])))
                if not runner:
                    continue
                distance = round(row['distance_km'] * 1000) if row.get('distance_km') else form.get('distance_m')
                bm = row.get('benchmark_class') if isinstance(row.get('benchmark_class'), (int, float)) else None
                values = features(day, distance, bm, runner, (form.get('source') or {}).get('coverage_from'))
                for name in FEATURES:
                    value, current = values.get(name), row.get(name)
                    if value is not None and math.isfinite(value) and not (
                            isinstance(current, (int, float)) and math.isfinite(current)):
                        row[name] = value; added += 1
                row['_pe_runs_held'] = len(runner.get('runs') or [])
                # Compact prior runs for the Betfair step's going and horse/jockey records.
                row['_recent_runs'] = row['_pe_recent'] = [(r['date'], r.get('venue') or '', r.get('track_condition') or '', r.get('jockey') or '')
                                     for r in runner.get('runs') or []
                                     if r.get('status') == 'ran' and r.get('date') and r['date'] < str(day)]
                row['_pe_jockey'] = runner.get('jockey') or ''
                row['_pe_trainer'] = runner.get('trainer') or ''
                from operations.v7_portable_recent import prior_input
                identity=(str(row['number']),rq_form.fold(row['horse']))
                if sum((str(s.get('number')),rq_form.fold(s.get('name','')))==identity for s in form.get('runners',[]))==1:
                    if (v7_form_inputs is not None and str(form.get('race_number')) == key[1]
                            and rq_form.fold(form.get('venue') or '') == rq_form.fold(key[0])):
                        from operations.v7_form_ledger import cache_input
                        evidence = cache_input(day, rid, form, runner, datetime.now(timezone.utc))
                        if evidence is not None:
                            v7_form_inputs.setdefault(key, {})[str(row['number'])] = evidence
                    recent=prior_input(day,runner,row)
                    if recent is not None:
                        row['pi_portable_recent']=recent
                if 'pi_beaten_fav_step_up' not in row:
                    flag = beaten_fav_step_up(day, distance, runner)
                    if flag is not None:
                        row['pi_beaten_fav_step_up'] = flag
            audit['features_added'] += added
            audit['races_enriched'].append(dict(meeting=key[0], race=key[1], features_added=added))
        audit['status'] = 'ENRICHED' if audit['races_enriched'] else 'NO_RACES'
    except Exception as error:  # Never block selections.
        audit.update(status='PE_FORM_UNAVAILABLE', reason=type(error).__name__)
    return audit


class _ArchiveCache:
    """Per-day form cache in the private archive (licensed data stays private)."""
    def __init__(self, day):
        from operations.private_delivery import Sink
        self.sink, self.day, self.new = Sink(), str(day), {}

    def path(self, rid):
        return f'pe-form-cache/{self.day}/{rid}.json'

    def get(self, rid):
        raw = self.sink.read(self.path(rid))
        return json.loads(raw) if raw else None

    def put(self, rid, form):
        self.new[self.path(rid)] = json.dumps(form, separators=(',', ':')).encode()

    def flush(self):
        if self.new:
            self.sink.commit(self.new, message='PuntersEdge form cache [skip ci]')
            self.new = {}
