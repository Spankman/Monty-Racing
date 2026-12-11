"""Rebuild an open-race RMA board using retained private forecasts only."""
import json
import re
from hashlib import sha256

from operations import day_board
from operations.morning_watchdog import BRISBANE, RUN_ID, verified_bundle
from operations.private_delivery import BRANCH, REPO, encoded


def retained_runs(sink, day, now):
    runs = []
    for entry in sink.api(f'contents/runs/{day}?ref={BRANCH}', optional=True) or []:
        if entry.get('type') != 'dir':
            continue
        run = entry.get('name')
        if not isinstance(run, str) or not RUN_ID.fullmatch(run):
            continue
        header = sink.read(f'runs/{day}/{run}/receipt.json')
        if not header:
            continue
        if json.loads(header).get('daily_selection_rule') != 'best_bet_race_precedence.v1':
            continue
        receipt, forecast, _, _ = verified_bundle(day, run, sink.read)
        if not receipt or (forecast.get('request_scope') or {}).get('meeting'):
            continue
        if not receipt.get('captured_at'):
            continue
        # Never reuse a candidate-pool or image generated under older rules.
        runs.append(dict(run_id=run, captured_at=receipt['captured_at'],
                         pool=day_board.pool_document(forecast, now)))
    return runs


def publish(day, run, now, sink):
    from operations.ticket_png import render_png, render_text

    if (day != now.astimezone(BRISBANE).date().isoformat() or not RUN_ID.fullmatch(run)
            or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day)):
        raise ValueError('Invalid dated board replay identity')
    if sink.api('').get('private') is not True:
        raise ValueError('Private archive access unverified')
    prefix = f'replays/{day}/{run}/'
    path = prefix + 'index.json'
    prior = sink.read(path)
    if prior:
        saved = json.loads(prior)
        if saved.get('date') != day or saved.get('run_id') != run:
            raise ValueError('Replay identity mismatch')
        for name in ('day-board.txt', 'day-board.png'):
            data = sink.read(prefix + name)
            if not data or sha256(data).hexdigest() != saved['hashes'].get(name):
                raise ValueError('Saved replay artifact is unverified')
        # A retry reuses the exact original replay and never advances a daily pointer.
        return saved
    runs = retained_runs(sink, day, now)
    if not runs:
        return None
    boards = {v: day_board.board(runs, now, v) for v in day_board.ENGINES}
    combined = day_board.combined(boards)
    if not (combined['best_bets'] or combined['roughies']):
        return None
    view = day_board.view(day, combined)
    view['status_text'] = 'Retained-capture day board · earlier prices · no approved wagers'
    outputs = {
        'day-board.txt': render_text(view, now, historical=True).encode(),
        'day-board.png': render_png(view, now, historical=True),
        'day-board.json': encoded(dict(date=day, engines=boards, combined=combined)),
    }
    manifest = dict(date=day, run_id=run, replayed_at=now.isoformat(),
                    source_runs=sorted(row['run_id'] for row in runs),
                    hashes={name: sha256(body).hexdigest() for name, body in outputs.items()})
    sink.commit({**{prefix+n:b for n,b in outputs.items()}, path:encoded(manifest)},
                create_only=(path,), retries=0, message=f'Monty retained day board {day} [skip ci]')
    return manifest


def message(day, run, now, sink):
    result = publish(day, run, now, sink)
    if not result:
        return 'No verified open-race day board could be rebuilt from retained forecasts.'
    prefix = f'https://github.com/{REPO}/blob/{BRANCH}/replays/{day}/{run}/'
    return ('**Day board rebuilt from verified retained forecasts** · earlier prices; recheck before betting. '
            f'[PNG]({prefix}day-board.png) · [Copyable text]({prefix}day-board.txt). No credits spent.')
