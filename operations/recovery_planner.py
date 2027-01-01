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


def race_plan(register, now, dispatched_titles, decision_reasons, budget, ledger, decision=None):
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
    # Astra audit #3: one shared daily budget. A national RMR dispatched in this same cycle is reserved first,
    # and single-race requests also count against the automatic credit cap and the operational reserve.
    reserved = (decision or {}).get('estimated_credits', 0) if (decision or {}).get('run') else 0
    spent = operational_today(ledger) + reserved
    auto_spent = (decision or {}).get('automatic_credits_today', 0) + reserved
    balance = (ledger or {}).get('balance')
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
        if decision is not None and auto_spent + est > cfg['max_credits_per_day']:
            break
        if balance is not None and balance - (spent - operational_today(ledger)) - est < budget['operational_reserve']:
            break
        spent += est
        auto_spent += est
        chosen.append(title)
    return chosen


def morning_phase(now, titles):
    """A single provider-guarded dispatch per phase and Brisbane date."""
    from operations.morning_watchdog import BRISBANE
    local = now.astimezone(BRISBANE)
    minute = local.hour * 60 + local.minute
    if titles is None or not 490 <= minute < 720:
        return None
    sent = {str(title).upper().strip() for title in titles}
    if minute < 505:
        return None if 'MORNING PRIMARY' in sent else 'primary'
    if 'MORNING WATCHDOG' not in sent:
        return 'watchdog'
    if minute >= 525 and 'MORNING RETRY' not in sent:
        return 'retry'
    return None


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


# Owner 1 Jan 2027: GitHub's own cron started the tips job 2-6 hours late every morning, so this loop starts it.
# Brisbane times: before the 08:10 run, through the morning, early afternoon, and the evening for next-day tips.
# Kash was still empty at 07:49 on 17 Dec and the earliest full file seen is 08:59, hence 09:00 and 10:00.
TIPS_SLOTS = (7 * 60 + 45, 9 * 60, 10 * 60, 11 * 60 + 30, 13 * 60, 20 * 60)
TIPS_CATCH_UP = 60                  # minutes a missed slot may still be started late
TIPS_WORKFLOW = 'monty-expert-tips-capture.yml'


def tips_slot(now):
    """The start time (UTC) of the tips slot that is due now, or None."""
    from operations.morning_watchdog import BRISBANE
    local = now.astimezone(BRISBANE)
    minute = local.hour * 60 + local.minute
    due = [m for m in TIPS_SLOTS if m <= minute < m + TIPS_CATCH_UP]
    if not due:
        return None
    return local.replace(hour=due[-1] // 60, minute=due[-1] % 60, second=0, microsecond=0).astimezone(timezone.utc)


def collect_tips(now, runs=None, dispatch=None):
    """Start the expert tips and Kash capture once per slot, unless one already started just before or since.
    Free sources only: no provider credits."""
    import subprocess
    slot = tips_slot(now)
    if slot is None:
        return False
    if runs is None:
        since = slot - timedelta(minutes=15)      # a capture started by hand just before the slot counts
        out = subprocess.run(['gh', 'api', f'repos/{{owner}}/{{repo}}/actions/workflows/{TIPS_WORKFLOW}/runs'
                              f'?created=>={since:%Y-%m-%dT%H:%M:%SZ}&per_page=5', '-q', '.total_count'],
                             capture_output=True, text=True, timeout=30, check=True)
        runs = int(out.stdout.strip() or 0)
    if runs:
        return False
    (dispatch or (lambda: subprocess.run(['gh', 'workflow', 'run', TIPS_WORKFLOW], check=True, timeout=30)))()
    print(json.dumps(dict(stage='tips_capture', decision='dispatched', slot=slot.isoformat())), flush=True)
    return True


# Owner 2 Jan 2027: every timed job starts from this loop, because GitHub's own cron ran them hours late. The one exception is the
# */5 cron in monty-operations.yml: it restarts this loop if it ever dies, which the loop cannot do for itself. Do not remove it.
# The 19:45 settlement (nightly_scorecard) and the tips (TIPS_SLOTS) have their own rules in this file.
PRIVATE_REPO = 'Spankman/Monty-Private-Archive'


def _job(workflow, at, *, weekdays=None, monthday=None, catch_up=300, inputs=(), private=False):
    """`at` is Brisbane HH:MM. A missed start may still be made for `catch_up` minutes, including past midnight."""
    return dict(workflow=workflow, at=at, weekdays=weekdays, monthday=monthday, catch_up=catch_up, inputs=inputs, private=private)


# Owner 2 Jan 2027: stagger them so GitHub is never overloaded. Starts are at least 15 minutes apart, and clear of the tips slots, the
# 08:10 morning run and the 19:45 settlement. The PC backup goes last, after the night's results are saved.
JOBS = (
    _job('monty-connections-rides.yml', '01:40', weekdays=(0, 3)),           # Monday and Thursday
    _job('monty-edge-hunter.yml', '02:20'),
    _job('monty-formfav-history.yml', '04:40'),
    _job('monty-betfair-monthly.yml', '05:35', monthday=6),
    _job('monty-weekly-live-performance.yml', '07:00', weekdays=(0,)),
    _job('monty-agent-intake.yml', '07:25'),
    _job('monty-price-tape.yml', '12:15'),                                   # renews itself; this only revives it if it stopped
    _job('monty-formfav-history.yml', '12:40'),
    _job('monty-formfav-history.yml', '18:40', catch_up=120),
    _job('tas-stewards.yml', '21:05', catch_up=180),
    _job('monty-scorecard.yml', '21:35', catch_up=70),                       # late WA races, about 2 credits, as before
    _job('rq-stewards-research.yml', '22:05', catch_up=180),
    _job('monty-scorecard.yml', '23:00', catch_up=180, inputs=('cached=true',)),     # saved results only, no credits
    _job('home-backup.yml', '23:20', catch_up=40, private=True),             # the owner's PC
)


def job_start(job, now):
    """The start time (UTC) of this job's current window, or None when it is not due."""
    from operations.morning_watchdog import BRISBANE
    local = now.astimezone(BRISBANE)
    for back in (0, 1):
        hour, minute = map(int, job['at'].split(':'))
        start = (local - timedelta(days=back)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if (start <= local < start + timedelta(minutes=job['catch_up'])
                and (job['weekdays'] is None or start.weekday() in job['weekdays'])
                and (job['monthday'] is None or start.day == job['monthday'])):
            return start.astimezone(timezone.utc)
    return None


def _job_env(job):
    import os
    return dict(os.environ, GH_TOKEN=os.environ.get('MONTY_PRIVATE_RESULTS_TOKEN', '')) if job['private'] else None


def job_runs(job, since):
    """Runs of this workflow that started since `since` or are still going. Runs set off by an issue or a pull request do not count."""
    import subprocess
    if job['private']:
        return 0        # the archive token may start the backup but not list its runs; a repeat after a handover only fetches changes
    query = (f'[.workflow_runs[] | select(.event != "issues" and .event != "pull_request") | select(.status != "completed" or '
             f'.created_at >= "{since:%Y-%m-%dT%H:%M:%SZ}")] | length')
    out = subprocess.run(['gh', 'api', f'repos/{{owner}}/{{repo}}/actions/workflows/{job["workflow"]}/runs?per_page=30', '-q', query],
                         capture_output=True, text=True, timeout=30, check=True)
    return int(out.stdout.strip() or 0)


def start_job(job):
    import subprocess
    if job['private']:      # needs only the archive token's existing write access
        command = ['gh', 'api', '-X', 'POST', f'repos/{PRIVATE_REPO}/dispatches', '-f', f'event_type={job["workflow"].removesuffix(".yml")}']
    else:
        command = ['gh', 'workflow', 'run', job['workflow'], *(part for pair in job['inputs'] for part in ('-f', pair))]
    subprocess.run(command, check=True, timeout=30, capture_output=True, env=_job_env(job))


_SETTLED = set()        # jobs this loop has started or found already started, so each is read from GitHub once


def run_jobs(now, runs=job_runs, start=start_job, settled=None):
    """Start at most one due job, once, each time round (every five minutes), so jobs never pile up after a gap.
    A job with a problem is reported, tried again next time, and never holds up the next one."""
    import subprocess
    settled = _SETTLED if settled is None else settled
    for job in JOBS:
        due = job_start(job, now)
        key = (job['workflow'], due)
        if due is None or key in settled:
            continue
        try:
            fresh = not runs(job, due - timedelta(minutes=15))      # one started by hand just before counts
            if fresh:
                start(job)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(json.dumps(dict(stage='job_failed', workflow=job['workflow'], error=type(exc).__name__)), flush=True)
            continue
        settled.add(key)
        if fresh:
            print(json.dumps(dict(stage='job', decision='dispatched', workflow=job['workflow'])), flush=True)
            return job['workflow']
    return None


LOOP_EVERY_SECONDS = 300            # a GitHub read every 5 min; provider credits only on a 'run' decision
LOOP_MAX_SECONDS = 5 * 3600 + 40 * 60   # under GitHub's 6-hour job limit, then hand over to a fresh run


def loop(clock=None, sleep=None, once=None, redispatch=None, active=None, nightly=None, tips=None, jobs=None):
    """Keep a serialized planner alive across overnight handoffs and racing days."""
    import subprocess
    import time as _time
    from operations.morning_watchdog import BRISBANE

    clock = clock or (lambda: datetime.now(timezone.utc))
    sleep = sleep or _time.sleep
    once = once or main_once
    active = active or (lambda now: True)
    started = clock()
    nightly_day = None
    ticks = 0
    while active(clock()):
        now = clock()
        if (now - started).total_seconds() + LOOP_EVERY_SECONDS > LOOP_MAX_SECONDS:
            if redispatch:
                for attempt in range(3):
                    try:
                        redispatch()
                        break
                    except (OSError, subprocess.SubprocessError):
                        if attempt == 2:
                            raise
                        sleep(15)
            break
        local = now.astimezone(BRISBANE)
        minute = local.hour * 60 + local.minute
        if tips:                     # on its own, so a tips problem can never hold up the racing-day work
            try:
                tips(now)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                print(json.dumps(dict(stage='tips_capture_failed', error=type(exc).__name__)), flush=True)
        if jobs:
            jobs(now)
        try:
            if 490 <= minute < 1185:
                once()
                ticks += 1
            elif minute >= 1185 and nightly and nightly_day != local.date():
                nightly(now)
                nightly_day = local.date()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            print(json.dumps(dict(stage='planner_tick_failed', error=type(exc).__name__)), flush=True)
        # Align to Brisbane's five-minute slots even if a preceding read was slow.
        sleep(LOOP_EVERY_SECONDS - clock().timestamp() % LOOP_EVERY_SECONDS)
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
        loop(redispatch=lambda: subprocess.run(
            ['gh', 'workflow', 'run', 'monty-recovery-planner.yml'], check=True, timeout=30),
            nightly=nightly_scorecard, tips=collect_tips, jobs=run_jobs)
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
    approved = BUDGET['auto_recovery'].get('approval') or os.getenv('MONTY_AUTO_RECOVERY_APPROVED') == 'yes'
    live = BUDGET['auto_recovery']['mode'] == 'live' and approved
    titles = dispatched_titles(now)
    phase = morning_phase(now, titles)
    if phase == 'retry':
        from operations.transport import read
        from operations.morning_watchdog import unstarted_retry_due
        if not unstarted_retry_due(read(f'morning/{day}.json'), day, now):
            phase = None
    if phase:
        print(json.dumps(dict(stage='morning_dispatch', phase=phase, date=day)))
        if live:
            subprocess.run(['gh', 'workflow', 'run', 'monty-operations.yml', '-f', 'command=RMA',
                            '-f', f'morning_phase={phase}', '-f', f'date={day}'], check=True, timeout=30)
        return  # Keep morning dispatch separate from near-jump or national recovery at this tick.
    sink = Sink()
    raw = sink.read(f'coverage/{day}.json')
    register = json.loads(raw) if raw else {}
    ledger_raw = sink.read(f"credits/{now.astimezone(BRISBANE):%Y-%m}.json")
    ledger = report(json.loads(ledger_raw), now) if ledger_raw else {}
    decision = plan(register, ledger, now, BUDGET, dispatched_today=dispatched(now))
    print(json.dumps(decision, indent=1))
    if decision['run'] and BUDGET['auto_recovery']['mode'] == 'live' and approved:
        subprocess.run(['gh', 'workflow', 'run', 'monty-operations.yml', '-f', 'command=RMR AUTO'], check=True)
        print('dispatched RMR')
    elif decision['run']:
        print('DRY RUN — would dispatch RMR now')
    if titles is not None:     # unknown dispatch history: never risk a duplicate purchase
        for title in race_plan(register, now, titles, decision['reasons'], BUDGET, ledger, decision=decision):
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
