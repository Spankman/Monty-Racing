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

V7 coverage is tracked separately (v7_status, sticky "assessed"); the headline status is V6, the
official engine. Verified sponsored-name duplicates (e.g. "Beaumont Newcastle" = "Newcastle", see
puntersedge_adapter.resolve_sponsored_meetings) are removed from the register and listed under
"aliases"; unverified ones stay separate.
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


NON_TAB_REASON = 'Dated acceptance absent from priced rolling board'
NOT_TODAY = ('Outside the current AU thoroughbred card', "Another day's race on the rolling board")

def prune_non_thoroughbred(register):
    """Remove dated, confirmed non-thoroughbred entries from the active inventory."""
    from puntersedge_adapter import outside_thoroughbred
    races = register.get('races', {})
    for key, row in list(races.items()):
        if outside_thoroughbred(register.get('day'), row.get('meeting')):
            register.setdefault('non_thoroughbred_exclusions', {})[key] = races.pop(key)
    return register


def observe(result, now=None):
    """Per-race observations from one run's result (forecast)."""
    now = now or datetime.now(timezone.utc)
    seen = {}
    diag = result.get('provider_acquisition_diagnostics') or {}
    starts = {_key(r.get('meeting'), r.get('race')): r.get('scheduled_start') for r in diag.get('discovered_races') or []}
    for o in diag.get('omissions') or []:
        if str(o.get('reason') or '').startswith(NOT_TODAY):
            continue                         # 10 Dec: never part of today's programme or denominator
        k = _key(o.get('meeting'), o.get('race'))
        status = classify(o.get('reason'))
        if status == 'not_covered' and k in starts:
            status = 'not_on_price_board'   # PuntersEdge lists it, so it is not a coverage gap of the provider
        seen[k] = dict(meeting=o.get('meeting'), race=str(o.get('race')), status=status, reason=o.get('reason'))
    for race in result.get('races') or []:
        k = _key(race.get('meeting'), race.get('race'))
        v6 = (race.get('models') or {}).get('V6') or {}
        if v6.get('status') == 'SCORED' and race.get('early_indicative'):
            # 9 Dec two-stage: form-assessed on older prices; still needs a fresh-price assessment.
            status, reason = 'early_assessed', 'early form board only; awaiting fresh prices'
        elif v6.get('status') == 'SCORED':
            status, reason = 'assessed', None
        elif v6.get('betting_decision') == 'EXPIRED':
            status, reason = 'stale_prices', 'prices aged past 5 minutes before inference'
        else:
            status, reason = 'other', ';'.join(v6.get('no_bet_reasons') or [])[:120] or None
        v7 = (race.get('models') or {}).get('V7') or {}
        seen[k] = dict(meeting=race.get('meeting'), race=str(race.get('race')), status=status, reason=reason,
                       scheduled_start=race.get('scheduled_start') or starts.get(k),
                       v7_status='assessed' if v7.get('status') == 'SCORED' else 'not_assessed')
    for k, start in starts.items():
        if k in seen and start:
            seen[k].setdefault('scheduled_start', start)
    for excluded in diag.get('non_thoroughbred_exclusions') or []:
        if excluded.get('meeting') and excluded.get('race') is not None:
            seen.pop(_key(excluded['meeting'], excluded['race']), None)
            seen.setdefault('__non_thoroughbred__', []).append(excluded)
    for alias in diag.get('sponsored_meeting_aliases') or []:
        if alias.get('verified'):
            seen.pop(_key(alias['sponsored'], alias['race']), None)
            seen.setdefault('__aliases__', []).append(alias)
    return seen


def merge(register, observations, run, credits, now=None):
    now = now or datetime.now(timezone.utc)
    races = register.setdefault('races', {})
    observations = dict(observations)
    for alias in observations.pop('__aliases__', []):
        gone = races.pop(_key(alias['sponsored'], alias['race']), None)
        known = register.setdefault('aliases', {})
        known[_key(alias['sponsored'], alias['race'])] = dict(
            sponsored=alias['sponsored'], canonical=alias['canonical'], race=str(alias['race']),
            matching_runners=alias.get('matching_runners'), declared_runners=alias.get('declared_runners'),
            removed_entry_status=(gone or {}).get('status'), verified_at=now.isoformat())
    for excluded in observations.pop('__non_thoroughbred__', []):
        key = _key(excluded['meeting'], excluded['race'])
        register.setdefault('non_thoroughbred_exclusions', {})[key] = dict(
            races.pop(key, {}), **excluded)
    newly = 0
    outstanding_before = sum(e.get('status') not in (STICKY, 'closed', 'not_covered') for e in races.values())
    for k, obs in observations.items():
        if k in register.get('non_thoroughbred_exclusions', {}):
            continue
        old = races.get(k, {})
        newly += obs['status'] == STICKY and old.get('status') != STICKY
        entry = dict(old, meeting=obs['meeting'], race=obs['race'], last_seen=now.isoformat(),
                     scheduled_start=obs.get('scheduled_start') or old.get('scheduled_start'))
        if obs.get('v7_status') == STICKY or old.get('v7_status') == STICKY:
            entry['v7_status'] = STICKY
        elif obs.get('v7_status'):
            entry['v7_status'] = obs['v7_status']
        if old.get('status') == STICKY:
            entry['latest_capture_status'] = obs['status']
        else:
            entry.update(status=obs['status'], reason=obs.get('reason'))
            if obs['status'] == STICKY:
                entry['assessed_at'] = now.isoformat()
        races[k] = entry
    # 10 Dec self-heal: drop entries that were never today's card, and unverified sponsored-name duplicates of a
    # race already registered under its plain venue (e.g. 'Bet365 Park Kyneton' R1 beside 'Kyneton' R1).
    for k in [k for k, e in races.items() if str(e.get('reason') or '').startswith(NOT_TODAY)]:
        races.pop(k)
    plain = {(e.get('meeting', '').casefold(), str(e.get('race'))) for e in races.values()}
    for k in [k for k, e in races.items() if e.get('status') == 'not_covered' and any(
            str(e.get('meeting', '')).casefold().endswith(' ' + m) and str(e.get('race')) == r for m, r in plain)]:
        races.pop(k)

    prune_non_thoroughbred(register)
    # Owner 12 Dec: "I don't even want to waste time looking at non-TAB meetings." A meeting with no race on the
    # priced (TAB) board and none assessed is a non-TAB meeting: it leaves the register and the coverage count.
    # If PuntersEdge later prices it, its races come back on the next run like any other.
    by_meeting = {}
    for k, e in races.items():
        by_meeting.setdefault(e.get('meeting'), []).append(k)
    for meeting, keys in by_meeting.items():
        entries = [races[k] for k in keys]
        if all(e.get('status') in ('not_covered', 'closed') and str(e.get('reason') or '').startswith(NON_TAB_REASON)
               for e in entries):
            register.setdefault('non_tab_meetings', {})[meeting] = len(keys)
            for k in keys:
                races.pop(k)
    for entry in races.values():
        start = entry.get('scheduled_start')
        if entry.get('status') != STICKY and start and datetime.fromisoformat(start.replace('Z', '+00:00')) <= now:
            entry['status'] = 'closed'
    register.setdefault('attempts', []).append(dict(run=run, at=now.isoformat(), credits=credits, newly_assessed=newly,
                                                    outstanding_before=outstanding_before))
    register['summary'] = summary(register)
    return register


def summary(register):
    from collections import Counter
    counts = Counter(e.get('status') for e in register.get('races', {}).values())
    total = sum(counts.values())
    measured = sum(((a.get('credits') or {}).get('measured_total') or 0) for a in register.get('attempts', []))
    v7 = sum(e.get('v7_status') == STICKY for e in register.get('races', {}).values())
    attempts = register.get('attempts', [])
    last_attempt = {k: attempts[-1].get(k) for k in ('run', 'newly_assessed')} if attempts else None
    if last_attempt is not None:
        last_attempt['credits'] = (attempts[-1].get('credits') or {}).get('measured_total')
    return dict(last_attempt=last_attempt, identified=total, unique_races=total, assessed=counts.get('assessed', 0), assessed_v7=v7,
                non_thoroughbred_excluded=len(register.get('non_thoroughbred_exclusions', {})),
                sponsored_duplicates_removed=len(register.get('aliases', {})),
                non_tab_meetings_excluded=sorted(register.get('non_tab_meetings', {})),
                outstanding=sum(v for k, v in counts.items() if k not in ('assessed', 'closed', 'not_covered')),
                stale_prices=counts.get('stale_prices', 0), identity_conflicts=counts.get('identity_conflict', 0),
                not_on_price_board=counts.get('not_on_price_board', 0), not_covered_by_provider=counts.get('not_covered', 0),
                closed_unassessed=counts.get('closed', 0), other=counts.get('other', 0),
                attempts=len(register.get('attempts', [])), measured_credits=measured)


def _no_retry(sink):
    import inspect
    try:
        return {'retries': 0} if 'retries' in inspect.signature(sink.commit).parameters else {}
    except (TypeError, ValueError):
        return {}


def update(day, result, run, *, sink=None, now=None):
    """Merge this run into coverage/<day>.json; returns the summary. Never raises."""
    try:
        if sink is None:
            from operations.private_delivery import Sink
            sink = Sink()
        path = f'coverage/{day}.json'
        observations = observe(result, now)
        for attempt in range(5):   # another run may write the register between our read and commit
            raw = sink.read(path)
            register = json.loads(raw) if raw else dict(day=str(day))
            merge(register, observations, run, result.get('credits'), now)
            try:
                sink.commit({path: json.dumps(register, indent=1).encode()},
                            message='Monty coverage register [skip ci]', **_no_retry(sink))
                return register['summary']
            except Exception as error:
                if type(error).__name__ != 'RefConflict' or attempt == 4:
                    raise
    except Exception as error:  # never blocks delivery
        return dict(status='COVERAGE_UNAVAILABLE', reason=type(error).__name__)


def plain(summary):
    if not summary or 'identified' not in summary:
        return None
    last = summary.get('last_attempt') or {}
    gained = (f"This capture: +{last['newly_assessed']} newly assessed for {last.get('credits') or 0} credits. "
              if last.get('newly_assessed') is not None else '')
    return gained + (f"Today so far: {summary['assessed']} of {summary['identified']} races assessed by V6"
            f" ({summary.get('assessed_v7', 0)} by V7); "
            f"{summary['outstanding']} still to come or blocked ({summary['stale_prices']} stale prices, "
            f"{summary['not_on_price_board']} not yet priced, {summary['identity_conflicts']} runner-list conflicts); "
            f"{summary['not_covered_by_provider']} at meetings PuntersEdge doesn't price; {summary['closed_unassessed']} closed unassessed"
            + (f"; {summary['sponsored_duplicates_removed']} sponsor-name duplicates removed" if summary.get('sponsored_duplicates_removed') else '')
            + ". "
            f"Automatic recovery picks these up as they enter the 3-hour live-pricing window; RMR forces a check.")
