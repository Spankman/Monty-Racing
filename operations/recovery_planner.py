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

RECOVERABLE = {'stale_prices', 'not_on_price_board', 'identity_conflict', 'other'}
DEFAULT_RATE = 0.15


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def recovery_rate(register):
    rates = [a['newly_assessed'] / a['outstanding_before'] for a in register.get('attempts', [])
             if a.get('outstanding_before') and a.get('newly_assessed') is not None]
    return sum(rates) / len(rates) if len(rates) >= 2 else DEFAULT_RATE


def plan(register, ledger, now, budget, dispatched_today=None):
    cfg = budget['auto_recovery']
    lo, hi = (timedelta(minutes=m) for m in cfg['window_minutes'])
    outstanding, urgent = [], []
    for entry in (register or {}).get('races', {}).values():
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
    if rep.get('today', 0) + cfg['estimated_credits_per_run'] > rep.get('soft_limit_today', float('inf')):
        reasons.append('daily soft credit limit reached')
    if rep.get('balance') is not None and rep['balance'] < budget['operational_reserve'] + cfg['estimated_credits_per_run']:
        reasons.append('balance at operational reserve')
    next_urgent = min((_ts(e['scheduled_start']) for e in outstanding if _ts(e['scheduled_start']) > now + hi), default=None)
    return dict(run=not reasons, mode=cfg['mode'], at=now.isoformat(), outstanding=len(outstanding), policy=policy,
                urgent=sorted(f"{e['meeting']} R{e['race']}" for e in urgent), recovery_rate=round(rate, 3),
                expected_recoveries=round(expected, 2), estimated_credits=cfg['estimated_credits_per_run'],
                automatic_runs_today=len(auto), automatic_credits_today=auto_credits,
                next_window_opens=(next_urgent - hi).isoformat() if next_urgent else None, reasons=reasons)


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


LOOP_EVERY_SECONDS = 600            # a GitHub read every 10 min; provider credits only on a 'run' decision
LOOP_MAX_SECONDS = 5 * 3600 + 40 * 60   # under GitHub's 6-hour job limit, then hand over to a fresh run
RACING_END_UTC = (9, 45)            # ~19:45 Brisbane


IDLE_MINUTES = 90   # owner 6 Dec: run only while he is making single-race requests ...
HEADROOM_FRACTION = 0.7   # ... unless credits are plentiful (owner 13:05): projected month under 70% of allowance


def credits_plentiful(now):
    """True when this month's projected PuntersEdge spend is under HEADROOM_FRACTION of the allowance and today
    is under its soft limit (credit ledger; no provider calls). Unknown -> False (fall back to request-driven)."""
    try:
        from operations.credit_ledger import BRISBANE, report
        from operations.private_delivery import Sink
        raw = Sink().read(f"credits/{now.astimezone(BRISBANE):%Y-%m}.json")
        if not raw:
            return False
        rep = report(json.loads(raw), now)
        return (rep['projected_month'] < HEADROOM_FRACTION * rep['allowance']
                and rep['today'] < rep['soft_limit_today'] and not rep['warnings'])
    except Exception:
        return False


def keep_running(now):
    return credits_plentiful(now) or recent_single_race_request(now)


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


def loop(clock=None, sleep=None, once=None, redispatch=None, active=None):
    """Owner 6 Dec 13:04-13:05: runs through racing hours while credits are plentiful (projected month < 70% of the
    allowance, today under its soft limit, no ledger warnings); otherwise only while the owner is making single-race
    requests (stops after IDLE_MINUTES without one). Always stops at the end of racing.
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
    active = active or keep_running
    ticks = 0
    while clock() < end:
        if not active(clock()):
            print(json.dumps(dict(stage='recovery_loop_stopped', reason=f'credits not plentiful and no single-race request in the last {IDLE_MINUTES} min')))
            break
        once()
        ticks += 1
        if (clock() - started).total_seconds() + LOOP_EVERY_SECONDS > LOOP_MAX_SECONDS:
            if clock() < end and redispatch:
                redispatch()
            break
        sleep(LOOP_EVERY_SECONDS)
    return ticks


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
    summary = os.getenv('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a') as fh:
            fh.write(f"- {now:%H:%MZ} run={decision['run']} · {'; '.join(decision['reasons']) or 'capture dispatched'}\n")


if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
