"""Event-driven supplementary recovery planner (dry-run until the owner approves a schedule).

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


def plan(register, ledger, now, budget):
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
    reasons = []
    quiet = last is None or now - last >= timedelta(minutes=cfg['max_quiet_minutes'])
    if len(urgent) < cfg['min_recoverable_races'] and not quiet:
        reasons.append(f"only {len(urgent)} outstanding races jump in the next {cfg['window_minutes'][0]}-{cfg['window_minutes'][1]} min "
                       f"and a capture ran within {cfg['max_quiet_minutes']} min")
    if expected < cfg['min_expected_recoveries']:
        reasons.append(f"expected recoveries {expected:.1f} < {cfg['min_expected_recoveries']} (rate {rate:.0%})")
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
    return dict(run=not reasons, mode=cfg['mode'], at=now.isoformat(), outstanding=len(outstanding),
                urgent=sorted(f"{e['meeting']} R{e['race']}" for e in urgent), recovery_rate=round(rate, 3),
                expected_recoveries=round(expected, 2), estimated_credits=cfg['estimated_credits_per_run'],
                automatic_runs_today=len(auto), automatic_credits_today=auto_credits,
                next_window_opens=(next_urgent - hi).isoformat() if next_urgent else None, reasons=reasons)


def main():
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
    decision = plan(register, ledger, now, BUDGET)
    print(json.dumps(decision, indent=1))
    approved = BUDGET['auto_recovery'].get('approval') or os.getenv('MONTY_AUTO_RECOVERY_APPROVED') == 'yes'
    if decision['run'] and BUDGET['auto_recovery']['mode'] == 'live' and approved:
        subprocess.run(['gh', 'workflow', 'run', 'monty-operations.yml', '-f', 'command=RMR AUTO'], check=True)
        print('dispatched RMR')
    elif decision['run']:
        print('DRY RUN — would dispatch RMR now')
    summary = os.getenv('GITHUB_STEP_SUMMARY')
    if summary:
        Path(summary).write_text('```json\n' + json.dumps(decision, indent=1) + '\n```\n')


if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
