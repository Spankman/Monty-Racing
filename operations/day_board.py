"""Day board: today's V6 best bets and roughies merged across every whole-day run, globally reranked.

Each run's receipt already holds its selected best bets and roughies. Because every run keeps all
STANDARD rows and fills RELAXED rows up to three by the same score, the union of the runs' selections
ranked again by that score gives the same daily top three as ranking all candidates together.

Rules kept: at least 3 best bets and 3 roughies where possible; roughies $10+, at most one per race,
none in a best-bet race; races that have jumped are dropped. A selection from an earlier capture keeps
its earlier price and is labelled with that capture time; it is never shown as a current price.
"""
from datetime import datetime, timedelta, timezone

BRISBANE = timezone(timedelta(hours=10))


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def _key(row):
    return row.get('country', 'AU'), row['meeting'].casefold(), str(row['race'])


def _bb_score(row):
    return row.get('provisional_intelligence', {}).get('pi_probability', row['probability'])


def _ruffy_score(row):
    return row.get('provisional_intelligence', {}).get('pi_ruffy_score', row.get('ruffy_score', 0))


def _top(rows, score):
    rows = sorted(rows, key=lambda r: (-score(r), r['meeting'].casefold(), int(r['race'])))
    standards = [r for r in rows if r.get('qualification') == 'STANDARD']
    relaxed = [r for r in rows if r.get('qualification') != 'STANDARD']
    return standards + relaxed[:max(0, 3 - len(standards))]


def merge(runs, now, current_run=None):
    """runs: [dict(run_id, captured_at, receipt, starts={race_key: scheduled_start})]. Returns the board."""
    best, rough = {}, {}
    for run in sorted(runs, key=lambda r: r['captured_at'] or ''):
        receipt = run['receipt']
        assessed = run['captured_at']
        for row in (receipt.get('daily_best_bet_tracking') or {}).get('V6') or []:
            start = row.get('scheduled_start') or run.get('starts', {}).get(_key(row))
            best[_key(row)] = dict(row, scheduled_start=start, assessed_at=assessed, run_id=run['run_id'])
        for row in (receipt.get('daily_roughie_tracking') or {}).get('V6') or []:
            if (row.get('odds') or 0) >= 10:
                rough.setdefault(_key(row), {})[str(row['number'])] = dict(row, assessed_at=assessed, run_id=run['run_id'])

    def open_(row):
        return bool(row.get('scheduled_start')) and _ts(row['scheduled_start']) > now

    best_rows = _top([r for r in best.values() if open_(r)], _bb_score)
    taken = {_key(r) for r in best_rows}
    per_race = []
    for key, rows in rough.items():
        if key in taken:
            continue
        latest = max(r['assessed_at'] for r in rows.values())
        candidates = [r for r in rows.values() if r['assessed_at'] == latest and open_(r)]
        if candidates:
            per_race.append(max(candidates, key=_ruffy_score))
    rough_rows = _top(per_race, _ruffy_score)

    def label(row, valid_until):
        current = row['run_id'] == current_run and valid_until and now < _ts(valid_until)
        return '' if current else f"  ({_ts(row['assessed_at']).astimezone(BRISBANE):%-I:%M} price)"

    for row in best_rows:
        row['note'] = label(row, row.get('capture_valid_until'))
    for row in rough_rows:
        row['note'] = label(row, row.get('price_valid_until'))
    return dict(best_bets=best_rows, roughies=rough_rows,
                earlier_prices=sum(bool(r['note']) for r in best_rows + rough_rows))


def view(day, board):
    """A slip view for operations.ticket_png (render with historical=True; closed races already dropped)."""
    races = [dict(country=r.get('country', 'AU'), meeting=r['meeting'], race=str(r['race']),
                  scheduled_start=r['scheduled_start'], captured_at=r['assessed_at'], note=r['note'],
                  result=dict(ordered_selections=r['selections'], progression_bet_type=r['assessment_type']))
             for r in board['best_bets']]
    status = 'Day board — provisional selections, no approved wagers'
    if board['earlier_prices']:
        status += ' · bracketed times are earlier prices, recheck before betting'
    return dict(date=day, version='V6', races=races, daily_ruffies=board['roughies'], status_text=status)


def gather(sink, day, current, *, branch):
    """Read today's earlier whole-day receipts from the private archive; current = (run_id, receipt, races)."""
    import json
    runs = []
    listing = sink.api(f'contents/runs/{day}?ref={branch}', optional=True) or []
    for entry in listing:
        run_id = entry.get('name')
        if entry.get('type') != 'dir' or run_id == current[0]:
            continue
        raw = sink.read(f'runs/{day}/{run_id}/receipt.json')
        if not raw:
            continue
        receipt = json.loads(raw)
        if receipt.get('daily_selection_rule') != 'best_bet_race_precedence.v1':
            continue  # single-race runs are not part of the day board
        starts = {}
        if any(not row.get('scheduled_start') for row in (receipt.get('daily_best_bet_tracking') or {}).get('V6') or []):
            forecast = sink.read(f'runs/{day}/{run_id}/forecast.json')
            if forecast:
                starts = {_key(r): r.get('scheduled_start') for r in json.loads(forecast).get('races', [])}
        runs.append(dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt, starts=starts))
    run_id, receipt, races = current
    runs.append(dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt,
                     starts={_key(r): r.get('scheduled_start') for r in races}))
    return runs
