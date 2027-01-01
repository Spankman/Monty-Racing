"""Rebuild today's day board from retained forecasts with the current approved rules (owner, 12 Dec).

A deferred RMA used to return the last stored slip, built with the rules of its own run (12 Dec: a pre-#691/#697
board with no roughies). This recomputes every whole-day run's candidate pool from its retained forecast.json
with the current code, reranks nationally, and publishes a new day board plus the daily latest pointer.
No provider calls; no credits.
"""
import json
from datetime import timezone
from hashlib import sha256


def rebuild(day, *, sink=None, now=None, branch=None):
    from monty_operations import utcnow
    from operations import day_board as board_mod, win_strategy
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
        if not forecast_raw:
            continue
        forecast = json.loads(forecast_raw)
        if win_strategy.active(day) and (
                sha256(forecast_raw).hexdigest() != receipt.get('forecast_sha256')
                or any((record.get('date'), record.get('run_id')) != (day, run_id)
                       for record in (receipt, forecast))):
            continue
        runs.append(dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt,
                         pool=board_mod.pool_document(forecast, now), starts={}))
    if not runs:
        return None
    from operations.sweet_fallback import protections
    from operations.v7_form_ledger import enabled as v7_form_enabled
    if not v7_form_enabled():
        runs = board_mod.without_form_runs(runs)
    protected = protections(sink, day)
    boards = {v: board_mod.board(runs, now, v, sweet_protected=protected) for v in board_mod.ENGINES}
    merged, view, render_options = board_mod.publication(day, boards, runs)
    board_mod.preserve_at_exclusions(day, boards, runs, now, merged, sweet_protected=protected)
    from operations.black_book_slip import attach
    attach(sink, day, runs, now, merged, view)
    from operations import best_exotics
    best_exotics.attach(day, runs, now, merged, view)   # owner 15 Dec 19:04
    from operations import silks
    silks.prepare(day, sink, silks.needed(view.get('sweet_spot'), view.get('daily_ruffies'), view.get('best_exotics')))
    stamp = now.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    prefix = f'runs/{day}/rebuild-{stamp}/'
    doc = dict(schema='monty.day-board.v2', rebuilt_from_retained_forecasts=True, rebuilt_at=now.isoformat(),
               selection_rule='sweet_spot_roughies_win.v1' if render_options else 'national_tied_groups.v1', runs=[r['run_id'] for r in runs], engines=boards,
               combined=merged)
    files = {prefix + 'day-board.json': encoded(doc),
             prefix + 'day-board-audit.txt': board_mod.audit(boards).encode(),
             prefix + 'day-board.txt': render_text(view, now, historical=True, **render_options).encode(),
             prefix + 'day-board.png': render_png(view, now, historical=True, **render_options)}
    for name, blob in board_mod.tickets(day, merged, boards, now, render_png, render_text).items():
        files[prefix + name] = blob                                              # owner 12 Dec: Sweet Spot + merged
    ledger = board_mod.sweet_ledger(day, boards, f'rebuild-{stamp}', now, sink.read(f'sweet-spot/{day}.json'), combined=merged)
    if ledger:
        files[f'sweet-spot/{day}.json'] = encoded(ledger)
    roughie_path = f'daily-roughies/{day}.json'
    roughie_ledger = board_mod.roughie_ledger(day, merged, f'rebuild-{stamp}', now, sink.read(roughie_path))
    if roughie_ledger:
        files[roughie_path] = encoded(roughie_ledger)
    summary = dict(runs=len(runs), best_bets=len(merged['best_bets']), roughies=len(merged['roughies']),
                   sweet_spot=len(merged.get('sweet_spot', [])),
                   standalone_sweet_spot=len(boards['V6'].get('sweet_spot', [])),
                   earlier_prices=merged['earlier_prices'], rebuilt_at=now.isoformat(), path=prefix,
                   latest_capture=max(r['captured_at'] or '' for r in runs),
                   v6=dict(best_bets=len(boards['V6']['best_bets']), roughies=len(boards['V6']['roughies']),
                           races=boards['V6']['races_considered']),
                   v7=dict(best_bets=len(boards['V7']['best_bets']), roughies=len(boards['V7']['roughies']),
                           races=boards['V7']['races_considered']))
    latest_path = f'daily/{day}/latest.json'
    latest = json.loads(sink.read(latest_path) or b'{}')
    if latest:
        board_files = {path.removeprefix(prefix): path for path in files
                       if path.startswith(prefix) and path.endswith(('.png', '.txt'))}
        latest.setdefault('tickets', {}).update(board_files)
        latest['board_sha256'] = {name: sha256(files[path]).hexdigest() for name, path in board_files.items()}
        if 'black_book' in merged or 'at_baseline' in merged:
            latest['board_sha256']['day-board.json'] = sha256(files[prefix + 'day-board.json']).hexdigest()
        latest['day_board'] = dict(summary, status='REBUILT_FROM_RETAINED_FORECASTS')
        files[latest_path] = encoded(latest)
    files[f'daily/{day}/day-board-latest.json'] = encoded(dict(summary, png=prefix + 'day-board.png',
                                                               txt=prefix + 'day-board.txt',
                                                               sweet_spot_png=prefix + 'sweet-spot.png',
                                                               sweet_spot_txt=prefix + 'sweet-spot.txt',
                                                               plus_sweet_png=prefix + ('day-board.png' if render_options else 'day-board-plus-sweet.png'),
                                                               plus_sweet_txt=prefix + ('day-board.txt' if render_options else 'day-board-plus-sweet.txt')))
    summary['commit'] = sink.commit(files)
    summary['ticket_sha256'] = {name: sha256(raw).hexdigest() for path, raw in files.items()
                                if path.startswith(prefix) and (name := path.removeprefix(prefix)).endswith('.txt')}
    return summary


TICKET_FILES = {'traditional-best-bets': ('TRADITIONAL BEST BETS', 'traditional-best-bets'),
                'sweet-spot': ('SWEET SPOT ($4–$10 win)', 'sweet-spot'),
                'plus-sweet': ('BEST BETS · ROUGHIES · SWEET SPOT', 'day-board-plus-sweet')}


def links(summary, branch=None, ticket=None):
    from operations.private_delivery import BRANCH
    base = f"https://github.com/Spankman/Monty-Private-Archive/blob/{summary.get('commit') or branch or BRANCH}/{summary['path']}"
    from operations.win_strategy import active, board_coverage
    current_strategy = active(summary['path'].split('/')[1])
    if current_strategy and ticket in (None, 'plus-sweet'):
        coverage = board_coverage(summary)
        return (f"**Sweet Spot & Roughies** · {coverage} · {summary['sweet_spot']} Sweet Spot, {summary['roughies']} roughies · "
                f"[PNG]({base}day-board.png) · [Copyable text]({base}day-board.txt). No credits spent.")
    if ticket in TICKET_FILES:
        label, stem = TICKET_FILES[ticket]
        return (f"**{label} — rebuilt now from today's retained forecasts with the current rules** "
                f"({summary['v6']['races']} races considered; Sweet Spot {summary.get('standalone_sweet_spot', summary.get('sweet_spot', 0))}, best bets "
                f"{summary['best_bets']}, roughies {summary['roughies']}): [PNG]({base}{stem}.png) · "
                f"[Copyable text]({base}{stem}.txt). Prices are from each race's latest capture; recheck before betting. "
                "No credits spent.")
    return _links(summary, base)


def _links(summary, base):
    return (f"**Current day board — rebuilt now from today's retained forecasts with the current rules** "
            f"({summary['v6']['races']} races considered; {summary['best_bets']} best bets, {summary['roughies']} roughies; "
            f"latest capture {summary['latest_capture'][11:16]} UTC): [PNG]({base}day-board.png) · "
            f"[Copyable text]({base}day-board.txt) · Sweet Spot ($4–$10, {summary.get('standalone_sweet_spot', summary.get('sweet_spot', 0))}): "
            f"[PNG]({base}sweet-spot.png) · [Text]({base}sweet-spot.txt). "
            "Prices are from each race's latest capture; recheck before betting. "
            "No credits spent.")
