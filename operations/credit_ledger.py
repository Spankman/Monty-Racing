"""Persistent PuntersEdge credit ledger (private archive: credits/<YYYY-MM>.json).

Every live Monty run (and every metered research collector that can write privately) adds one entry,
split by category so the owner can see where credits go:
  routine          whole-day RM6/RM7/RM6PS/RM7PS runs, scheduled or manual (the price capture)
  recovery         RMR and automatic recovery captures
  single_race      RM6/RM7 <track> <race>
  historical_form  PuntersEdge form fetches made during any run (cached form costs nothing)
  research         metered research collectors (results/dividends, price tape)
  failed           credits spent on a run that produced nothing (race not found, no fresh races)
  unmeasured       calls whose cost header was missing (estimated at the endpoint's list cost)
Only provider-reported costs count as measured. The plan balance comes from /v1/usage snapshots.
Never raises into delivery.
"""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BUDGET = json.loads((Path(__file__).with_name('credit_budget.json')).read_text())
CATEGORIES = ('routine', 'recovery', 'single_race', 'historical_form', 'research', 'failed', 'unmeasured')
BRISBANE = timezone(timedelta(hours=10))


def categorise(request, result, credits):
    """Split one run's credit report into ledger amounts by category."""
    credits = credits or {}
    capture = (credits.get('capture') or {}).get('measured_credits') or 0
    form = (credits.get('pe_form') or {}).get('measured_credits') or 0
    unknown = sum((credits.get(k) or {}).get('unknown_cost_attempts') or 0 for k in ('capture', 'pe_form'))
    scored = sum(1 for r in result.get('races') or [] if (r.get('models') or {}).get('V6', {}).get('status') == 'SCORED')
    if request.get('meeting'):
        kind = 'single_race'
    elif request.get('command') == 'RMR' or request.get('recovery'):
        kind = 'recovery'
    else:
        kind = 'routine'
    amounts = dict.fromkeys(CATEGORIES, 0)
    amounts['failed' if capture and not scored else kind] += capture
    amounts['historical_form'] += form
    amounts['unmeasured'] += unknown * 2   # list cost of the cheapest metered endpoint; marked as estimate
    return amounts


def record(entry, *, sink=None, now=None):
    """Append one entry to this month's ledger. entry: dict(run, command, amounts, account_usage?)."""
    try:
        now = now or datetime.now(timezone.utc)
        if sink is None:
            from operations.private_delivery import Sink
            sink = Sink()
        from operations.coverage import _no_retry
        month = now.astimezone(BRISBANE).strftime('%Y-%m')
        path = f'credits/{month}.json'
        for attempt in range(5):   # concurrent runs: re-read and re-append on a branch race
            raw = sink.read(path)
            ledger = json.loads(raw) if raw else dict(schema='monty.credit-ledger.v1', month=month, entries=[])
            if any(e.get('run') == entry.get('run') for e in ledger['entries']):
                return report(ledger, now)          # a retried delivery never double-counts
            ledger['entries'].append(dict(entry, at=now.isoformat(), day=now.astimezone(BRISBANE).date().isoformat()))
            ledger['report'] = report(ledger, now)
            try:
                sink.commit({path: json.dumps(ledger, indent=1).encode()}, message='Monty credit ledger [skip ci]',
                            **_no_retry(sink))
                return ledger['report']
            except Exception as error:
                if type(error).__name__ != 'RefConflict' or attempt == 4:
                    raise
    except Exception as error:
        return dict(status='LEDGER_UNAVAILABLE', reason=type(error).__name__)


def report(ledger, now):
    """Daily, 7-day, month-to-date and projected monthly spend, with the latest verified balance."""
    today = now.astimezone(BRISBANE).date()
    by_day = {}
    for e in ledger.get('entries', []):
        day = by_day.setdefault(e['day'], dict.fromkeys(CATEGORIES, 0))
        for k, v in (e.get('amounts') or {}).items():
            day[k] = day.get(k, 0) + (v or 0)
    totals = {d: sum(v for k, v in c.items() if k != 'unmeasured') for d, c in by_day.items()}
    month_to_date = sum(totals.values())
    week = sum(v for d, v in totals.items() if date.fromisoformat(d) > today - timedelta(days=7))
    saturdays = [v for d, v in totals.items() if date.fromisoformat(d).weekday() == 5]
    others = [v for d, v in totals.items() if date.fromisoformat(d).weekday() != 5]
    sat_avg = sum(saturdays) / len(saturdays) if saturdays else (max(others) if others else 0)
    day_avg = sum(others) / len(others) if others else sat_avg
    first = today.replace(day=1)
    last = (first.replace(month=first.month % 12 + 1, year=first.year + (first.month == 12)) - timedelta(days=1))
    remaining_days = [today + timedelta(days=i) for i in range(1, (last - today).days + 1)]
    projected = month_to_date + sum(sat_avg if d.weekday() == 5 else day_avg for d in remaining_days)
    snapshots = [e['account_usage'] for e in ledger.get('entries', []) if e.get('account_usage')]
    account = snapshots[-1] if snapshots else {}
    # PuntersEdge's own count covers ALL usage on the key (Monty, research, anything else). Compare
    # the first and latest snapshot of the window with what Monty's ledger recorded in between.
    dated = [(e['day'], e['account_usage'], e) for e in ledger.get('entries', [])
             if (e.get('account_usage') or {}).get('credits_used') is not None]
    def plan_window(days):
        inside = [(d, u, e) for d, u, e in dated if d in days]
        if len(inside) < 2:
            return None, None
        used = inside[-1][1]['credits_used'] - inside[0][1]['credits_used']
        # Each snapshot is read before that run spends, so the window covers every run except the last.
        last = inside[-1][2]
        logged = sum(sum(v for k, v in (e.get('amounts') or {}).items() if k != 'unmeasured')
                     for d, u, e in inside if e is not last)
        return used, used - logged
    allowance = account.get('credits_limit') or BUDGET['monthly_allowance_documented']
    today_total = totals.get(today.isoformat(), 0)
    soft = BUDGET['saturday_soft_limit'] if today.weekday() == 5 else BUDGET['daily_soft_limit']
    warnings = []
    if today_total >= soft:
        warnings.append(f'today {today_total} credits ≥ soft limit {soft}')
    if projected >= BUDGET['warn_fraction_of_allowance'] * allowance:
        warnings.append(f'projected month {round(projected)} ≥ {int(BUDGET["warn_fraction_of_allowance"] * 100)}% of {allowance}')
    if account.get('credits_remaining') is not None and account['credits_remaining'] < BUDGET['operational_reserve'] + soft:
        warnings.append(f"balance {account['credits_remaining']} near the operational reserve")
    plan_today, untracked_today = plan_window({today.isoformat()})
    plan_used_month = account.get('credits_used')
    if untracked_today and untracked_today > 0:
        warnings.append(f'{untracked_today} credits used today outside Monty\'s ledger')
    return dict(plan_used_month=plan_used_month, plan_used_today_between_snapshots=plan_today,
                untracked_today=untracked_today, today=today_total, today_by_category=by_day.get(today.isoformat(), {}), last_7_days=week,
                month_to_date=month_to_date, projected_month=round(projected), allowance=allowance,
                allowance_verified=bool(account.get('credits_limit')), balance=account.get('credits_remaining'),
                balance_reset=account.get('next_reset_at') or account.get('reset_at'), soft_limit_today=soft,
                warnings=warnings)


def plain(rep):
    if not rep or 'today' not in rep:
        return None
    text = ''
    if rep.get('plan_used_month') is not None:
        text = (f"PuntersEdge (all use): {rep['plan_used_month']} of {rep['allowance']} used this month, "
                f"{rep.get('balance')} left. ")
    text += (f"Monty's ledger: today {rep['today']}, last 7 days {rep['last_7_days']}, month {rep['month_to_date']} "
            f"(projected {rep['projected_month']} of {rep['allowance']}"
            + ('' if rep['allowance_verified'] else ', allowance unverified') + ')'
            + (f"; balance {rep['balance']}" if rep.get('balance') is not None else '') + '.')
    if rep['warnings']:
        text += ' ⚠️ ' + '; '.join(rep['warnings']) + '.'
    return text
