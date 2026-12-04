"""Persistent daily coverage register (private archive: coverage/<day>.json).

Every live daily run merges what it learned about each Australian thoroughbred
race of the day, so the owner can see how much of the programme Monty has
assessed and why the rest is missing. A race once scored stays "assessed"
(the assessment is kept for performance tracking); whether its prices are
still current is a separate question answered by the latest capture.

Statuses (latest evidence wins, except "assessed", which is sticky):
  assessed            V6 scored the race in some capture today
  stale_prices        provider quotes older than 5 minutes (at capture or by inference)
  identity_conflict   price board and official acceptances disagree
  not_on_price_board  PuntersEdge lists the race but had no priced board entry
  not_covered         in the official acceptances but PuntersEdge has no event (e.g. picnic meetings)
  other               any other omission
  closed              start time passed without an assessment
"""
import json
from datetime import datetime, timezone

STICKY = 'assessed'


def _key(meeting, race):
    from puntersedge_adapter import identity_name
    return f'{identity_name(meeting)}|{race}'


def classify(reason):
    r = str(reason or '').lower()
    if 'expired' in r:
        return 'stale_prices'
    if 'identit' in r or 'declared runner' in r or 'field mismatch' in r or 'runner gap' in r:
        return 'identity_conflict'
    if 'discovered event absent' in r:
        return 'not_on_price_board'
    if 'dated acceptance absent' in r:
        return 'not_covered'
    if 'closed' in r or 'pre-jump' in r:
        return 'closed'
    return 'other'


def observe(result, now=None):
    """Per-race observations from one run's result (forecast)."""
    now = now or datetime.now(timezone.utc)
    seen = {}
    diag = result.get('provider_acquisition_diagnostics') or {}
    starts = {_key(r.get('meeting'), r.get('race')): r.get('scheduled_start') for r in diag.get('discovered_races') or []}
    for o in diag.get('omissions') or []:
        k = _key(o.get('meeting'), o.get('race'))
        status = classify(o.get('reason'))
        if status == 'not_covered' and k in starts:
            status = 'not_on_price_board'   # PuntersEdge lists it, so it is not a coverage gap of the provider
        seen[k] = dict(meeting=o.get('meeting'), race=str(o.get('race')), status=status, reason=o.get('reason'))
    for race in result.get('races') or []:
        k = _key(race.get('meeting'), race.get('race'))
        v6 = (race.get('models') or {}).get('V6') or {}
        if v6.get('status') == 'SCORED':
            status, reason = 'assessed', None
        elif v6.get('betting_decision') == 'EXPIRED':
            status, reason = 'stale_prices', 'prices aged past 5 minutes before inference'
        else:
            status, reason = 'other', ';'.join(v6.get('no_bet_reasons') or [])[:120] or None
        seen[k] = dict(meeting=race.get('meeting'), race=str(race.get('race')), status=status, reason=reason,
                       scheduled_start=race.get('scheduled_start') or starts.get(k))
    for k, start in starts.items():
        if k in seen and start:
            seen[k].setdefault('scheduled_start', start)
    return seen


def merge(register, observations, run, credits, now=None):
    now = now or datetime.now(timezone.utc)
    races = register.setdefault('races', {})
    for k, obs in observations.items():
        old = races.get(k, {})
        entry = dict(old, meeting=obs['meeting'], race=obs['race'], last_seen=now.isoformat(),
                     scheduled_start=obs.get('scheduled_start') or old.get('scheduled_start'))
        if old.get('status') == STICKY:
            entry['latest_capture_status'] = obs['status']
        else:
            entry.update(status=obs['status'], reason=obs.get('reason'))
            if obs['status'] == STICKY:
                entry['assessed_at'] = now.isoformat()
        races[k] = entry
    for entry in races.values():
        start = entry.get('scheduled_start')
        if entry.get('status') != STICKY and start and datetime.fromisoformat(start.replace('Z', '+00:00')) <= now:
            entry['status'] = 'closed'
    register.setdefault('attempts', []).append(dict(run=run, at=now.isoformat(), credits=credits))
    register['summary'] = summary(register)
    return register


def summary(register):
    from collections import Counter
    counts = Counter(e.get('status') for e in register.get('races', {}).values())
    total = sum(counts.values())
    measured = sum(((a.get('credits') or {}).get('measured_total') or 0) for a in register.get('attempts', []))
    return dict(identified=total, assessed=counts.get('assessed', 0),
                outstanding=sum(v for k, v in counts.items() if k not in ('assessed', 'closed', 'not_covered')),
                stale_prices=counts.get('stale_prices', 0), identity_conflicts=counts.get('identity_conflict', 0),
                not_on_price_board=counts.get('not_on_price_board', 0), not_covered_by_provider=counts.get('not_covered', 0),
                closed_unassessed=counts.get('closed', 0), other=counts.get('other', 0),
                attempts=len(register.get('attempts', [])), measured_credits=measured)


def update(day, result, run, *, sink=None, now=None):
    """Merge this run into coverage/<day>.json; returns the summary. Never raises."""
    try:
        if sink is None:
            from operations.private_delivery import Sink
            sink = Sink()
        path = f'coverage/{day}.json'
        raw = sink.read(path)
        register = json.loads(raw) if raw else dict(day=str(day))
        merge(register, observe(result, now), run, result.get('credits'), now)
        sink.commit({path: json.dumps(register, indent=1).encode()}, message='Monty coverage register [skip ci]')
        return register['summary']
    except Exception as error:  # never blocks delivery
        return dict(status='COVERAGE_UNAVAILABLE', reason=type(error).__name__)


def plain(summary):
    if not summary or 'identified' not in summary:
        return None
    return (f"Today so far: {summary['assessed']} of {summary['identified']} races assessed; "
            f"{summary['outstanding']} still to come or blocked ({summary['stale_prices']} stale prices, "
            f"{summary['not_on_price_board']} not yet priced, {summary['identity_conflicts']} runner-list conflicts); "
            f"{summary['not_covered_by_provider']} not covered by PuntersEdge; {summary['closed_unassessed']} closed unassessed. "
            f"Send RMR to recover outstanding races.")
