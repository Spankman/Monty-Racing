"""Cumulative manual runs (owner 13 Dec 2026 11:50–11:51).

Only the owner's own daily requests (RMA / SS / RMA SS issues) count as runs. Run 1R publishes the day's Sweet Spot &
Roughies; each later manual run keeps every earlier pick and adds only the selections on its own slip that are not
already there (owner 11:52: never dig for extras; an unchanged run adds nothing). A race holds one pick.
Automatic updates never add picks. Every pick is labelled with the run that added it (1R, 2R, ...), and the slip
header shows the latest run.

The cumulative picks become the day's scored Sweet Spot and roughie ledgers, so the results ticket settles every
pick from every run. Picks keep the price and time they were published with. No provider calls; no credits.

Private files: slips/<day>.json (the run ledger) and slips/<day>/<n>R.{png,txt}.
"""
import json
from datetime import datetime
from hashlib import sha256

def _key(row):
    from operations.scorecard import race_key
    return race_key(row['meeting'], row['race'])


def latest_board(sink, day):
    """The combined Sweet Spot & Roughies of today's latest verified board (the same one the owner was just sent)."""
    index = json.loads(sink.read(f'daily/{day}/latest.json') or b'{}')
    txt = (index.get('tickets') or {}).get('day-board.txt')
    if not txt or not txt.startswith(f'runs/{day}/'):
        return None
    raw_txt = sink.read(txt)
    expected = (index.get('board_sha256') or {}).get('day-board.txt')
    if not raw_txt or (expected and sha256(raw_txt).hexdigest() != expected):
        return None
    raw = sink.read(txt.removesuffix('day-board.txt') + 'day-board.json')
    if not raw:
        return None
    combined = json.loads(raw).get('combined') or {}
    if 'black_book' in combined or 'at_baseline' in combined:
        if sha256(raw).hexdigest() != (index.get('board_sha256') or {}).get('day-board.json'):
            return None
    return dict(path=txt.removesuffix('day-board.txt'), sweet=combined.get('sweet_spot') or [],
                roughies=combined.get('roughies') or [], tips_label=combined.get('tips_label'),
                **({'black_book': combined['black_book']} if 'black_book' in combined else {}),
                **({'black_book_status': combined['black_book_status']} if 'black_book_status' in combined else {}),
                **({'best_exotics': combined['best_exotics']} if 'best_exotics' in combined else {}),
                **({'at_baseline': combined['at_baseline']} if 'at_baseline' in combined else {}))


def add_run(ledger, board, issue, now):
    """Return the ledger with one more run; earlier picks are never removed or changed."""
    ledger = dict(ledger or dict(schema='monty.slip-runs.v1', runs=[]))
    runs = list(ledger.get('runs', []))
    if any(run.get('issue') == issue for run in runs):
        return None                                  # this request was already recorded
    used = {_key(p) for run in runs for p in run['sweet'] + run['roughies']}
    run_no = len(runs) + 1
    sweet, roughies = [], []
    def open_(row):          # Astra audit #7: a new run never adds a race that has already started
        try:
            return datetime.fromisoformat(str(row['scheduled_start']).replace('Z', '+00:00')) > now
        except (KeyError, TypeError, ValueError):
            return True
    for row in board['sweet']:
        if _key(row) not in used and open_(row):
            sweet.append(dict(row, run_no=run_no))
            used.add(_key(row))
    for row in board['roughies']:
        if _key(row) not in used and open_(row):
            roughies.append(dict(row, run_no=run_no))
            used.add(_key(row))
    runs.append(dict(run_no=run_no, issue=issue, published_at=now.isoformat(), board=board['path'],
                     sweet=sweet, roughies=roughies, **({'tips_label': board['tips_label']} if board.get('tips_label') else {})))
    for field in ('black_book', 'black_book_status', 'best_exotics'):
        if field in board:
            runs[-1][field] = board[field]
    if 'at_baseline' in board:
        previous = [dict(run, **run.get('at_baseline', {})) for run in runs[:-1]]
        baseline = add_run({'runs': previous}, dict(path=board['path'], **board['at_baseline']), issue, now)
        if baseline:
            runs[-1]['at_baseline'] = {key: baseline['runs'][-1][key] for key in ('sweet', 'roughies')}
    ledger['runs'] = runs
    return ledger


def picks(ledger, day=None):
    sweet = [p for run in ledger['runs'] for p in run['sweet']]
    roughies = [p for run in ledger['runs'] for p in run['roughies']]
    if day and day >= TOP3_COMBINED_FROM:
        sweet, roughies = top3_combined(sweet, roughies)
    elif day and day >= '2026-12-15':
        roughies = top_roughies(roughies)
    return sweet, roughies


TOP3_COMBINED_FROM = '2026-12-16'


def top3_combined(sweet, roughies):
    """Owner 16 Dec 10:09: top 3 overall, V6 and V7 together, whole ties at third included (4 decimals), for both
    sections. Sweet Spot ranks by win probability, roughies by Ruffy score. Replaces 3-roughies-per-engine (#768)
    and keep-every-Sweet-Spot-qualifier (#760)."""
    from operations.daily_best_bets import tied_groups
    by = lambda key: (lambda r: r.get(key) or 0)
    sweet = tied_groups(sorted(sweet, key=lambda r: -(r.get('probability') or 0)), by('probability'))
    roughies = tied_groups(sorted(roughies, key=lambda r: -(r.get('ruffy_score') or 0)), by('ruffy_score'))
    return sweet, roughies


def top_roughies(roughies):
    """Owner 15 Dec 08:48: only the top three roughies (whole ties at third included) per engine, across every run
    of the day, ranked by Ruffy score. Earlier runs' lower picks drop off the slip and the scored ledger."""
    from operations.daily_best_bets import tied_groups
    out = []
    for engine in ('V6', 'V7'):
        rows = [r for r in roughies if (r.get('model_version') or 'V6') == engine]
        ranked = sorted(rows, key=lambda r: -(r.get('ruffy_score') or 0))
        out += tied_groups(ranked, lambda r: r.get('ruffy_score') or 0)
    return out


def view(day, ledger):
    """A win-strategy slip view of every pick so far; each row's note carries its run label."""
    sweet, roughies = picks(ledger, day)
    tag = lambda row: dict(row, note=(row.get('note') or '') + f"  {row['run_no']}R")
    latest = max((p.get('captured_at') or p.get('assessed_at') or '' for p in sweet + roughies), default='')
    status = ''
    if latest:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        try:
            stamp = datetime.fromisoformat(latest.replace('Z', '+00:00')).astimezone(ZoneInfo('Australia/Brisbane'))
            status = f'latest capture {stamp:%H:%M:%S} AEST'
        except ValueError:
            pass
    tips_label = next((r['tips_label'] for r in reversed(ledger['runs']) if r.get('tips_label')), None)
    current = ledger['runs'][-1]
    black_book = {k: current[k] for k in ('black_book', 'black_book_status') if k in current}
    if any('best_exotics' in run for run in ledger['runs']):
        from operations.best_exotics import first_of_day
        black_book['best_exotics'] = first_of_day(ledger['runs'])
    from operations.owner_system import slip_rows
    at_rows = slip_rows(ledger.get('owner_system'))      # owner 16 Dec 11:15: the private system's pick, tag only
    return dict(date=day, version='V6', races=[], daily_ruffies=[tag(r) for r in roughies] + at_rows,
                sweet_spot=[tag(r) for r in sweet], win_strategy=True, status_text=status,
                run_label=f"{len(ledger['runs'])}R", **black_book, **({'tips_label': tips_label} if tips_label else {}))


def scored_ledgers(day, ledger, now):
    """Sweet Spot and roughie ledgers (scorecard inputs) holding every pick from every manual run."""
    sweet, roughies = picks(ledger, day)
    first = ledger['runs'][0]
    sweet_doc = dict(schema='monty.sweet-spot-ledger.v1', date=day, first_published_at=first['published_at'],
                     run_id=f"slip-runs-{len(ledger['runs'])}R", rule='SWEET_SPOT_4_10_TIED_GROUPS',
                     cumulative_manual_runs=len(ledger['runs']), updated_at=now.isoformat(),
                     picks=[dict(model=r.get('model_version') or 'V6', meeting=r['meeting'], race=str(r['race']),
                                 primary_number=str(r['primary_number']), odds=r.get('odds'),
                                 probability=r.get('probability'), qualification=r.get('qualification'),
                                 assessment_type='WIN', selections=(r.get('selections') or [])[:1], run_no=r['run_no'],
                                 **({'sweet_spot_tier': r['sweet_spot_tier']} if r.get('sweet_spot_tier') else {}))
                            for r in sweet])
    rough_doc = dict(schema='monty.daily-roughies-ledger.v1', date=day, first_published_at=first['published_at'],
                     run_id=f"slip-runs-{len(ledger['runs'])}R", cumulative_manual_runs=len(ledger['runs']),
                     updated_at=now.isoformat(), picks=roughies)
    return sweet_doc, rough_doc


def record_run(day, issue, *, sink=None, now=None, report=None):
    """Record one manual run and post the cumulative slip on its issue. Never raises into the worker."""
    import sys
    try:
        from monty_operations import utcnow
        from operations import issue_delivery
        from operations.private_delivery import BRANCH, Sink, encoded
        from operations.ticket_png import render_png, render_text
        from operations.win_strategy import HEADLINE, active
        if not active(day):
            return None
        sink = sink or Sink()
        now = now or utcnow()
        board = latest_board(sink, day)
        if board is None:
            return None
        forms = {}
        try:                 # owner 26 Dec: no top-4 in the last 5 starts (and not resuming) -> not added
            from operations import form_filter
            forms = form_filter.load(sink, day)
            if forms:
                board = dict(board, sweet=[r for r in board['sweet'] if form_filter.keep(r, forms, day)],
                             roughies=[r for r in board['roughies'] if form_filter.keep(r, forms, day)])
        except Exception as exc:
            print(json.dumps(dict(stage='form_filter', error=type(exc).__name__)), file=sys.stderr)
        ledger = add_run(json.loads(sink.read(f'slips/{day}.json') or b'null'), board, issue, now)
        if ledger is None:
            return None
        run_no = len(ledger['runs'])
        slip = view(day, ledger)
        from operations import silks               # owner 1 Jan 2027: jockey silks on every slip; never blocks it
        silks.prepare(day, sink, silks.needed(slip.get('sweet_spot'), slip.get('daily_ruffies'), slip.get('best_exotics')))
        prefix = f'slips/{day}/{run_no}R'
        sweet_doc, rough_doc = scored_ledgers(day, ledger, now)
        at_files, at_prefix = {}, None
        try:                 # owner 16 Dec: the owner's private system (loaded from the private archive); never blocks
            from operations import owner_system
            system = owner_system.load(sink)
            at_history = [dict(run, **run.get('at_baseline', {})) for run in ledger['runs']]
            shown_s, shown_r = picks({'runs': at_history}, day)
            shown = [(p['meeting'], p['race'], p.get('number') or p.get('primary_number')) for p in shown_s + shown_r]
            if system:
                at_files, at_ledger, at_prefix = system.record(sink, day, board['path'], run_no, now, shown)
            else:
                at_ledger = None
            if at_ledger:
                ledger['owner_system'] = at_ledger['picks']
                slip = view(day, ledger)
        except Exception as exc:
            print(json.dumps(dict(stage='owner_system', error=type(exc).__name__)), file=sys.stderr)
        place_files, place_prefix = {}, None
        try:                 # owner 23 Dec: BEST PLACE slip (blue); never blocks the main slip
            from operations import best_place
            forecast = best_place.forecast_for(sink, day, board['path'])
            if forecast is not None:
                from operations.v7_form_ledger import assessment_model
                options = {}
                if any(assessment_model(race) == 'V7' for race in forecast.get('races', ())):
                    from operations import tips_blend
                    options['v7_blended'], _ = tips_blend.apply(forecast)
                chosen = best_place.picks(forecast, now, keep=(lambda row: form_filter.keep(row, forms, day)) if forms else None, **options)
                ledger['runs'][-1]['best_place'] = chosen
                place_prefix = f'best-place/{day}/{run_no}R'
                place_files = {place_prefix + '.txt': best_place.render_text(day, chosen, now, run_no).encode(),
                               place_prefix + '.png': best_place.render_png(day, chosen, now, run_no)}
        except Exception as exc:
            print(json.dumps(dict(stage='best_place', error=type(exc).__name__)), file=sys.stderr)
            place_files, place_prefix = {}, None
        sink.commit({**at_files, **place_files, f'slips/{day}.json': encoded(ledger),
                     prefix + '.txt': render_text(slip, now, historical=True, headline=HEADLINE).encode(),
                     prefix + '.png': render_png(slip, now, historical=True, headline=HEADLINE),
                     f'sweet-spot/{day}.json': encoded(sweet_doc),
                     f'daily-roughies/{day}.json': encoded(rough_doc)},
                    message=f'Monty slip run {run_no}R {day} [skip ci]', ledger_overwrite=True)
        added = ledger['runs'][-1]
        base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/{prefix}'
        body = (f"**Monty slip {run_no}R** · Sweet Spot & Roughies, all runs so far · "
                f"+{len(added['sweet'])} Sweet Spot, +{len(added['roughies'])} roughies this run · "
                f"[PNG]({base}.png) · [Copyable text]({base}.txt)")
        if at_prefix:          # the owner's private second slip; the public reply names it only as "AT"
            ab = f"https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/{at_prefix}"
            body += f"\n\n**AT slip** · [PNG]({ab}.png) · [Copyable text]({ab}.txt)"
        if place_prefix:
            pb = f"https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/{place_prefix}"
            body += f"\n\n**BEST PLACE slip** · [PNG]({pb}.png) · [Copyable text]({pb}.txt)"
        return (report or issue_delivery.report)(issue, 'slip-run', body)
    except Exception as exc:
        print(json.dumps(dict(stage='slip_run', issue=issue, error=type(exc).__name__)), file=sys.stderr)
        return None


def current_link(sink, day):
    """Link to the latest cumulative slip, or None when the owner has made no manual run today."""
    from operations.private_delivery import BRANCH
    raw = sink.read(f'slips/{day}.json')
    if not raw:
        return None
    run_no = len(json.loads(raw).get('runs') or [])
    if not run_no:
        return None
    base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/slips/{day}/{run_no}R'
    return f"**Sweet Spot & Roughies · {run_no}R** (all runs so far) · [PNG]({base}.png) · [Copyable text]({base}.txt)."
