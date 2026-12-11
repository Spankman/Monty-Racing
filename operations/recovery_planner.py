"""Event-driven supplementary recovery planner.

6 Dec: the decision now comes from operations/recovery_policy.py (PuntersEdge refresh tiers: a capture
is bought when outstanding races have entered the 3-hour live-pricing window since the last capture,
or card_retry_minutes have passed). The text below describes the earlier rate-based rule; the caps,
spacing, soft limit and reserve still apply.

Earlier description: (dry-run until the owner approves a schedule).

Every few minutes the planner reads the private coverage register and credit ledger and decides whether
one shared whole-day capture (RMR) is worth its credits now. It recovers races before they close:
  * outstanding = registered races still recoverable (stale prices, not yet priced, identity conflict),
    excluding assessed, closed and unsupported (not_covered) meetings, and races inside the pre-jump freeze;
  * urgent = outstanding races jumping within the configured window (default 3-15 minutes);
  * expected recoveries = all outstanding races x today's observed recovery rate (new assessments per
    outstanding race in earlier attempts; 0.15 until two attempts exist). On 5 Dec PuntersEdge refreshed
    quotes in rotating batches across meetings (fresh races ranged 100-600 minutes before the jump), so a
    capture can recover any outstanding race; the rate is measured, not assumed;
  * run when at least min_expected_recoveries are expected AND either min_recoverable_races are urgent
    (last chance before they close) or no capture has run for max_quiet_minutes; never within 10 minutes of
    the last capture (any RM6/RM7/RMR capture is shared for 5 minutes anyway); and only while the daily
    auto-recovery run and credit caps, the daily soft limit and the operational reserve all allow it.
A whole-board capture (7 credits) is used because venue-filtered boards cost 2 credits per venue; the
duplication of re-reading already assessed races on that board is unavoidable and disclosed.
In dry-run mode the decision is only printed. Live mode needs owner approval recorded in credit_budget.json
(auto_recovery.mode = live plus an approval note) or the repository variable MONTY_AUTO_RECOVERY_APPROVED=yes.
"""
import json
from datetime import datetime, timedelta, timezone

RECOVERABLE = {'stale_prices', 'early_assessed', 'not_on_price_board', 'identity_conflict', 'other'}
DEFAULT_RATE = 0.15


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def recovery_rate(register):
    rates = [a['newly_assessed'] / a['outstanding_before'] for a in register.get('attempts', [])
             if a.get('outstanding_before') and a.get('newly_assessed') is not None]
    return sum(rates) / len(rates) if len(rates) >= 2 else DEFAULT_RATE


OPERATIONAL = ('routine', 'recovery', 'single_race', 'failed', 'unmeasured')


def operational_today(ledger):
    """11 Dec: the PE history backfill (historical_form) and research spend filled the 200 soft limit before racing,
    and blocked every near-jump capture. Only operational spend counts toward the planner's limit."""
    rep = ledger or {}
    by = rep.get('today_by_category')
    return sum(by.get(k, 0) for k in OPERATIONAL) if by else rep.get('today', 0)


def operational_limit(ledger, cfg):
    """Soft limit plus the owner-approved automatic recovery allowance (11 Dec: 600 a day)."""
    return (ledger or {}).get('soft_limit_today', float('inf')) + cfg.get('max_credits_per_day', 0)


def recovery_entries(register):
    from puntersedge_adapter import outside_thoroughbred
    register = register or {}
    return (entry for entry in register.get('races', {}).values()
            if not outside_thoroughbred(register.get('day'), entry.get('meeting')))


def plan(register, ledger, now, budget, dispatched_today=None):
    cfg = budget['auto_recovery']
    lo, hi = (timedelta(minutes=m) for m in cfg['window_minutes'])
    outstanding, urgent = [], []
    for entry in recovery_entries(register):
        start = entry.get('scheduled_start')
        if entry.get('status') not in RECOVERABLE or not start or _ts(start) <= now + timedelta(minutes=1):
            continue
        outstanding.append(entry)
        if now + lo <= _ts(start) <= now + hi:
            urgent.append(entry)
    rate = recovery_rate(register or {})
    expected = len(outstanding) * rate
    attempts = (register or {}).get('attempts', [])
    last = max((_ts(a['at']) for a in attempts if a.get('at')), default=None)
    auto = [a for a in attempts if str(a.get('run', '')).endswith('-auto')]
    auto_credits = sum(((a.get('credits') or {}).get('measured_total') or 0) for a in auto)
    if dispatched_today is not None and dispatched_today > len(auto):
        # Runs this planner dispatched (counted from GitHub); unmeasured ones are charged at the estimate.
        auto_credits += (dispatched_today - len(auto)) * cfg['estimated_credits_per_run']
        auto = auto + [{}] * (dispatched_today - len(auto))
    from operations.recovery_policy import assess
    policy = assess(register or {}, now, card_retry_minutes=cfg.get('card_retry_minutes', 30), last=last)
    reasons = [] if policy['worthwhile'] else [policy['reason']]
    if last and now - last < timedelta(minutes=10):
        reasons.append('a capture ran in the last 10 minutes')
    if len(auto) >= cfg['max_runs_per_day']:
        reasons.append('daily automatic run cap reached')
    if auto_credits + cfg['estimated_credits_per_run'] > cfg['max_credits_per_day']:
        reasons.append('daily automatic credit cap reached')
    rep = ledger or {}
    if operational_today(rep) + cfg['estimated_credits_per_run'] > operational_limit(rep, cfg):
        reasons.append('daily soft credit limit reached')
    if rep.get('balance') is not None and rep['balance'] < budget['operational_reserve'] + cfg['estimated_credits_per_run']:
        reasons.append('balance at operational reserve')
    next_urgent = min((_ts(e['scheduled_start']) for e in outstanding if _ts(e['scheduled_start']) > now + hi), default=None)
    return dict(run=not reasons, mode=cfg['mode'], at=now.isoformat(), outstanding=len(outstanding), policy=policy,
                urgent=sorted(f"{e['meeting']} R{e['race']}" for e in urgent), recovery_rate=round(rate, 3),
                expected_recoveries=round(expected, 2), estimated_credits=cfg['estimated_credits_per_run'],
                automatic_runs_today=len(auto), automatic_credits_today=auto_credits,
                next_window_opens=(next_urgent - hi).isoformat() if next_urgent else None, reasons=reasons)


VENUE_GAP = timedelta(minutes=10)


def venue_plan(register, now, recent, decision_reasons, budget, ledger, venue_runs_today=0):
    """8 Dec P0: one venue-filtered capture per venue with an outstanding race jumping in 3-20 minutes.

    `recent` maps venue (casefold) -> last venue dispatch time today. The national 10-minute gap does not
    apply (a different board); the same venue is not recaptured within VENUE_GAP. Caps, soft limit and
    reserve still apply, counting venue runs at the per-run estimate."""
    from operations.recovery_policy import LAST_CHANCE
    cfg = budget['auto_recovery']
    venues = {}
    for entry in recovery_entries(register):
        start = entry.get('scheduled_start')
        if entry.get('status') not in RECOVERABLE or not start:
            continue
        if LAST_CHANCE[0] <= _ts(start) - now <= LAST_CHANCE[1]:
            venues.setdefault(entry['meeting'], []).append(f"{entry['meeting']} R{entry['race']}")
    blockers = [r for r in decision_reasons if r in ('daily automatic run cap reached', 'daily automatic credit cap reached',
                                                    'daily soft credit limit reached', 'balance at operational reserve')]
    chosen = []
    spent = operational_today(ledger)
    for venue, races in sorted(venues.items()):
        last = recent.get(venue.casefold())
        if last and now - last < VENUE_GAP:
            continue
        if blockers or spent + cfg['estimated_credits_per_run'] > operational_limit(ledger, cfg):
            break
        spent += cfg['estimated_credits_per_run']
        chosen.append(dict(venue=venue, races=sorted(races)))
    return chosen


def venue_dispatches(now):
    """Today's automatic venue recoveries: {venue casefold: latest dispatch time}."""
    import subprocess
    from operations.credit_ledger import BRISBANE
    start = now.astimezone(BRISBANE).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    try:
        out = subprocess.run(['gh', 'api', '--paginate',
                              'repos/{owner}/{repo}/actions/workflows/monty-operations.yml/runs'
                              f'?event=workflow_dispatch&created=>={start:%Y-%m-%dT%H:%M:%SZ}&per_page=100',
                              '-q', '.workflow_runs[]|[.created_at,.display_title]|@tsv'],
                             capture_output=True, text=True, timeout=30, check=True)
    except Exception:
        return None
    seen = {}
    for line in out.stdout.splitlines():
        created, _, title = line.partition('\t')
        marker = 'RMR AUTO VENUE '
        if marker in title.upper():
            venue = title[title.upper().index(marker) + len(marker):].strip().casefold()
            at = _ts(created)
            seen[venue] = max(seen.get(venue, at), at)
    return seen

SINGLE_WINDOW = (timedelta(minutes=6), timedelta(minutes=30))


def race_plan(register, now, dispatched_titles, decision_reasons, budget, ledger):
    """8 Dec 13:20 P0 evidence: national and venue boards returned stale TAB clocks for races inside the
    live window, while single-race requests for the same races came back fresh (Ballina R2, Stony Creek R3).
    So each still-unassessed race gets ONE automatic single-race request 6-30 min before its jump
    (time to bet), never twice in a day. Caps, soft limit and reserve apply at the per-run estimate."""
    cfg = budget['auto_recovery']
    blockers = {'daily automatic run cap reached', 'daily automatic credit cap reached',
                'daily soft credit limit reached', 'balance at operational reserve'} & set(decision_reasons)
    if blockers:
        return []
    done = {' '.join(str(t).upper().split()) for t in dispatched_titles}
    spent = operational_today(ledger)
    est = cfg.get('estimated_single_race_credits', 8)
    chosen = []
    entries = sorted(recovery_entries(register), key=lambda e: e.get('scheduled_start') or '')
    for entry in entries:
        start = entry.get('scheduled_start')
        if entry.get('status') not in RECOVERABLE or not start:
            continue
        if not SINGLE_WINDOW[0] <= _ts(start) - now <= SINGLE_WINDOW[1]:
            continue
        title = f"RM6 {entry['meeting']} {entry['race']}"
        if ' '.join(title.upper().split()) in done:
            continue
        if spent + est > operational_limit(ledger, cfg):
            break
        spent += est
        chosen.append(title)
    return chosen


def daily_fallback(register, now, titles):
    """9 Dec: GitHub's 08:10 daily cron never fired (and ran ~1 h late on 8 Dec), leaving no day board and no
    register for near-jump recovery. From 08:30 Brisbane, if today has no capture at all and no RMA or RM6 was
    dispatched today, start the owner-approved guarded RMA once."""
    from operations.credit_ledger import BRISBANE
    local = now.astimezone(BRISBANE)
    if register or titles is None or not (8, 30) <= (local.hour, local.minute) < (12, 0):
        return False
    return not any(' '.join(str(x).upper().split()) in ('RMA', 'RM6') for x in titles)


def dispatched_titles(now):
    """Titles of today's workflow_dispatch operations runs (None if GitHub is unavailable)."""
    import subprocess
    from operations.credit_ledger import BRISBANE
    start = now.astimezone(BRISBANE).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    try:
        out = subprocess.run(['gh', 'api', '--paginate',
                              'repos/{owner}/{repo}/actions/workflows/monty-operations.yml/runs'
                              f'?event=workflow_dispatch&created=>={start:%Y-%m-%dT%H:%M:%SZ}&per_page=100',
                              '-q', '.workflow_runs[].display_title'], capture_output=True, text=True, timeout=30, check=True)
    except Exception:
        return None
    return [line.replace('Monty operations ', '', 1).strip() for line in out.stdout.splitlines()]

def dispatched(now):
    """Automatic RMR runs started today (Brisbane), read from GitHub; None if unavailable."""
    import subprocess
    from operations.credit_ledger import BRISBANE
    start = now.astimezone(BRISBANE).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    try:
        out = subprocess.run(['gh', 'api', '--paginate',
                              'repos/{owner}/{repo}/actions/workflows/monty-operations.yml/runs'
                              f'?event=workflow_dispatch&created=>={start:%Y-%m-%dT%H:%M:%SZ}&per_page=100',
                              '-q', '.workflow_runs[].display_title'], capture_output=True, text=True, timeout=30, check=True)
    except Exception:
        return None
    return sum(1 for line in out.stdout.splitlines() if line.strip().endswith('RMR AUTO'))


LOOP_EVERY_SECONDS = 300            # a GitHub read every 5 min; provider credits only on a 'run' decision
LOOP_MAX_SECONDS = 5 * 3600 + 40 * 60   # under GitHub's 6-hour job limit, then hand over to a fresh run
RACING_END_UTC = (9, 45)            # ~19:45 Brisbane


IDLE_MINUTES = 90   # owner 6 Dec: run only while he is making single-race requests


def recent_single_race_request(now, minutes=IDLE_MINUTES):
    """Did the owner open a single-race request issue in the last `minutes`? (One GitHub read, no provider calls.)"""
    import subprocess
    since = (now - timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')
    try:
        out = subprocess.run(['gh', 'api', f'repos/{{owner}}/{{repo}}/issues?creator=Spankman&since={since}&state=all&per_page=50',
                              '-q', '.[]|[.created_at,.title]|@tsv'], capture_output=True, text=True, timeout=30, check=True)
    except Exception:
        return True          # cannot tell: keep running rather than silently stop mid-session
    from monty_operations import command
    for line in out.stdout.splitlines():
        created, _, title = line.partition('\t')
        if created < since:
            continue
        try:
            if command(title.strip()).get('meeting'):
                return True
        except ValueError:
            continue
    return False


def loop(clock=None, sleep=None, once=None, redispatch=None, active=None, nightly=None):
    """Owner 6 Dec 13:04: runs only while the owner is making single-race requests -- started by a single-race
    request, stopped after IDLE_MINUTES without one (or at the end of racing).
    6 Dec audit: GitHub's cron fired the planner 3 times in 30 hours, so the approved 20-minute trial never
    ran. One job now loops through racing hours (one GitHub read per tick, no provider calls unless the policy
    says a capture is worthwhile) and re-dispatches itself before the 6-hour job limit."""
    import time as _time
    clock = clock or (lambda: datetime.now(timezone.utc))
    sleep = sleep or _time.sleep
    once = once or main_once
    started = clock()
    end = started.replace(hour=RACING_END_UTC[0], minute=RACING_END_UTC[1], second=0, microsecond=0)
    if started.hour >= 20:          # started before the Australian racing day (UTC evening)
        end += timedelta(days=1)
    # Owner P0 directive 8 Dec 2026: recover outstanding races automatically all racing day, not only while
    # single-race requests are being made (the 6 Dec idle stop left the loop off on 7-8 Dec).
    active = active or (lambda t: True)
    ticks = 0
    while clock() < end:
        if not active(clock()):
            print(json.dumps(dict(stage='recovery_loop_stopped', reason=f'no single-race request in the last {IDLE_MINUTES} min')))
            break
        once()
        ticks += 1
        if (clock() - started).total_seconds() + LOOP_EVERY_SECONDS > LOOP_MAX_SECONDS:
            if clock() < end and redispatch:
                redispatch()
            break
        sleep(LOOP_EVERY_SECONDS)
    else:
        import os
        if nightly or (ticks and os.getenv('PLANNER_LOOP') == '1'):
            (nightly or nightly_scorecard)(clock())
    return ticks


def nightly_scorecard(now, runs=None, dispatch=None):
    """9 Dec: GitHub fired the owner-approved 19:00 scorecard cron about 12 hours late on 8 Dec. When the
    racing-day loop ends (~19:45 Brisbane) it starts the nightly settlement once, unless a scorecard run already
    started since 09:00 UTC today. Same approved job, same caps; never a second run."""
    import subprocess
    since = now.replace(hour=9, minute=0, second=0, microsecond=0)
    if runs is None:
        try:
            out = subprocess.run(['gh', 'api', 'repos/{owner}/{repo}/actions/workflows/monty-scorecard.yml/runs'
                                  f'?created=>={since:%Y-%m-%dT%H:%M:%SZ}&per_page=5', '-q', '.total_count'],
                                 capture_output=True, text=True, timeout=30, check=True)
            runs = int(out.stdout.strip() or 0)
        except Exception:
            print(json.dumps(dict(stage='nightly_scorecard', decision='skip', reason='run history unavailable')))
            return False
    if now < since or runs:
        print(json.dumps(dict(stage='nightly_scorecard', decision='skip', reason='already started' if runs else 'too early')))
        return False
    (dispatch or (lambda: subprocess.run(['gh', 'workflow', 'run', 'monty-scorecard.yml'], check=True)))()
    print(json.dumps(dict(stage='nightly_scorecard', decision='dispatched')))
    return True


def main():
    import os
    if os.getenv('PLANNER_LOOP') == '1':
        import subprocess
        loop(redispatch=lambda: subprocess.run(['gh', 'workflow', 'run', 'monty-recovery-planner.yml'], check=False))
        return
    main_once()


def main_once():
    import os
    import subprocess
    from pathlib import Path
    from operations.private_delivery import Sink
    from operations.credit_ledger import BUDGET, BRISBANE, report
    now = datetime.now(timezone.utc)
    day = now.astimezone(BRISBANE).date().isoformat()
    sink = Sink()
    raw = sink.read(f'coverage/{day}.json')
    register = json.loads(raw) if raw else {}
    ledger_raw = sink.read(f"credits/{now.astimezone(BRISBANE):%Y-%m}.json")
    ledger = report(json.loads(ledger_raw), now) if ledger_raw else {}
    decision = plan(register, ledger, now, BUDGET, dispatched_today=dispatched(now))
    print(json.dumps(decision, indent=1))
    approved = BUDGET['auto_recovery'].get('approval') or os.getenv('MONTY_AUTO_RECOVERY_APPROVED') == 'yes'
    if decision['run'] and BUDGET['auto_recovery']['mode'] == 'live' and approved:
        subprocess.run(['gh', 'workflow', 'run', 'monty-operations.yml', '-f', 'command=RMR AUTO'], check=True)
        print('dispatched RMR')
    elif decision['run']:
        print('DRY RUN — would dispatch RMR now')
    titles = dispatched_titles(now)
    if daily_fallback(register, now, titles):
        print(json.dumps(dict(stage='daily_fallback', command='RMA')))
        if BUDGET['auto_recovery']['mode'] == 'live' and approved:
            subprocess.run(['gh', 'workflow', 'run', 'monty-operations.yml', '-f', 'command=RMA', '-f', 'morning=true'], check=True)
    if titles is not None:     # unknown dispatch history: never risk a duplicate purchase
        for title in race_plan(register, now, titles, decision['reasons'], BUDGET, ledger):
            print(json.dumps(dict(stage='single_race_recovery', command=title)))
            if BUDGET['auto_recovery']['mode'] == 'live' and approved:
                subprocess.run(['gh', 'workflow', 'run', 'monty-operations.yml', '-f', f'command={title}'], check=True)
    summary = os.getenv('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a') as fh:
            fh.write(f"- {now:%H:%MZ} run={decision['run']} · {'; '.join(decision['reasons']) or 'capture dispatched'}\n")


if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
