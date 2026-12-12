"""Rebuild today's day board from retained forecasts with the current approved rules (owner, 12 Dec).

A deferred RMA used to return the last stored slip, built with the rules of its own run (12 Dec: a pre-#691/#697
board with no roughies). This recomputes every whole-day run's candidate pool from its retained forecast.json
with the current code, reranks nationally, and publishes a new day board plus the daily latest pointer.
No provider calls; no credits.
"""
import json
from hashlib import sha256
from datetime import timezone


def rebuild(day, *, sink=None, now=None, branch=None):
    from monty_operations import utcnow
    from operations import day_board as board_mod
    from operations.private_delivery import BRANCH, Sink, encoded
    from operations.ticket_png import render_png, render_text
    sink = sink or Sink()
    branch = branch or BRANCH
    now = now or utcnow()
    runs = []
    for entry in sink.api(f'contents/runs/{day}?ref={branch}', optional=True) or []:
        run_id = entry.get('name')
        if entry.get('type') != 'dir' or str(run_id).startswith('rebuild-'):
            continue
        raw = sink.read(f'runs/{day}/{run_id}/receipt.json')
        if not raw:
            continue
        receipt = json.loads(raw)
        if receipt.get('daily_selection_rule') != 'best_bet_race_precedence.v1':
            continue                                   # single-race runs are not part of the day board
        forecast_raw = sink.read(f'runs/{day}/{run_id}/forecast.json')
        if not forecast_raw or sha256(forecast_raw).hexdigest() != receipt.get('forecast_sha256'):
            continue
        forecast = json.loads(forecast_raw)
        if forecast.get('date') != day or str(forecast.get('run_id')) != str(run_id):
            continue
        runs.append(dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt,
                         pool=board_mod.pool_document(forecast, now), starts={}))
    if not runs:
        return None
    boards = {v: board_mod.board(runs, now, v) for v in board_mod.ENGINES}
    merged = board_mod.combined(boards)
    view = board_mod.daily_view(day, merged, boards)
    stamp = now.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    prefix = f'runs/{day}/rebuild-{stamp}/'
    doc = dict(schema='monty.day-board.v2', rebuilt_from_retained_forecasts=True, rebuilt_at=now.isoformat(),
               selection_rule=(board_mod.STRATEGY_ID if board_mod.strategy_active(day) else 'national_tied_groups.v1'), runs=[r['run_id'] for r in runs], engines=boards,
               combined=merged)
    files = {prefix + 'day-board.json': encoded(doc),
             prefix + 'day-board-audit.txt': board_mod.audit(boards).encode(),
             prefix + 'day-board.txt': render_text(view, now, historical=True).encode(),
             prefix + 'day-board.png': render_png(view, now, historical=True)}
    for name, blob in board_mod.tickets(day, merged, boards, now, render_png, render_text).items():
        files[prefix + name] = blob                                              # owner 12 Dec: Sweet Spot + merged
    ledger = board_mod.sweet_ledger(day, boards, f'rebuild-{stamp}', now, sink.read(f'sweet-spot/{day}.json'))
    if ledger:
        files[f'sweet-spot/{day}.json'] = encoded(ledger)
    summary = dict(runs=len(runs), best_bets=0 if board_mod.strategy_active(day) else len(merged['best_bets']), roughies=len(view['daily_ruffies']),
                                  strategy=board_mod.strategy_active(day),
                   sweet_spot=len(boards['V6'].get('sweet_spot', [])),
                   earlier_prices=merged['earlier_prices'], rebuilt_at=now.isoformat(), path=prefix,
                   latest_capture=max(r['captured_at'] or '' for r in runs),
                   v6=dict(best_bets=len(boards['V6']['best_bets']), roughies=len(boards['V6']['roughies']),
                           races=boards['V6']['races_considered']),
                   v7=dict(best_bets=len(boards['V7']['best_bets']), roughies=len(boards['V7']['roughies']),
                           races=boards['V7']['races_considered']))
    latest_path = f'daily/{day}/latest.json'
    latest = json.loads(sink.read(latest_path) or b'{}')
    if latest:
        latest.setdefault('tickets', {}).update(
            {name: prefix + name for name in ('day-board.txt', 'day-board.png', 'day-board-audit.txt',
                                              'sweet-spot.txt', 'sweet-spot.png',
                                              'day-board-plus-sweet.txt', 'day-board-plus-sweet.png')})
        latest['day_board'] = dict(summary, status='REBUILT_FROM_RETAINED_FORECASTS')
        files[latest_path] = encoded(latest)
    files[f'daily/{day}/day-board-latest.json'] = encoded(dict(summary, png=prefix + 'day-board.png',
                                                               txt=prefix + 'day-board.txt',
                                                               sweet_spot_png=prefix + 'sweet-spot.png',
                                                               sweet_spot_txt=prefix + 'sweet-spot.txt',
                                                               plus_sweet_png=prefix + 'day-board-plus-sweet.png',
                                                               plus_sweet_txt=prefix + 'day-board-plus-sweet.txt'))
    summary['commit'] = sink.commit(files)
    return summary


TICKET_FILES = {'sweet-spot': ('SWEET SPOT ($4–$10 win)', 'sweet-spot'),
                'plus-sweet': ('BEST BETS · ROUGHIES · SWEET SPOT', 'day-board-plus-sweet')}


def links(summary, branch=None, ticket=None):
    from operations.private_delivery import BRANCH
    base = f"https://github.com/Spankman/Monty-Private-Archive/blob/{branch or BRANCH}/{summary['path']}"
    if summary.get('strategy'):
        stem = 'sweet-spot' if ticket == 'sweet-spot' else 'day-board'
        label = 'Sweet Spot' if stem == 'sweet-spot' else 'Sweet Spot & Roughies'
        return (f'**{label}** · rebuilt from retained forecasts: '
                f'[PNG]({base}{stem}.png) · [Copyable text]({base}{stem}.txt). No credits spent.')
    if ticket in TICKET_FILES:
        label, stem = TICKET_FILES[ticket]
        return (f"**{label} — rebuilt now from today's retained forecasts with the current rules** "
                f"({summary['v6']['races']} races considered; Sweet Spot {summary.get('sweet_spot', 0)}, best bets "
                f"{summary['best_bets']}, roughies {summary['roughies']}): [PNG]({base}{stem}.png) · "
                f"[Copyable text]({base}{stem}.txt). Prices are from each race's latest capture; recheck before betting. "
                "No credits spent.")
    return _links(summary, base)


def _links(summary, base):
    return (f"**Current day board — rebuilt now from today's retained forecasts with the current rules** "
            f"({summary['v6']['races']} races considered; {summary['best_bets']} best bets, {summary['roughies']} roughies; "
            f"latest capture {summary['latest_capture'][11:16]} UTC): [PNG]({base}day-board.png) · "
            f"[Copyable text]({base}day-board.txt) · Sweet Spot ($4–$10, {summary.get('sweet_spot', 0)}): "
            f"[PNG]({base}sweet-spot.png) · [Text]({base}sweet-spot.txt). "
            "Prices are from each race's latest capture; recheck before betting. "
            "No credits spent.")
