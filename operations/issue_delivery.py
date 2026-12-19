"""Deliver and recover bounded Monty status and results on the originating issue."""
import hashlib
import json
import os
import subprocess

from monty_operations import projection, ticket, utcnow
from operations import transport


BOT = 'github-actions[bot]'
DELIVERY_ERRORS = (RuntimeError, ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError)


PLAIN = [
    ('TAB poll observation expired', 'PuntersEdge prices were out of date (older than 5 minutes)'),
    ('TAB poll observation future', 'PuntersEdge price times were in the future (provider clock problem)'),
    ('TAB poll observation unavailable', 'PuntersEdge gave no price time for some runners'),
    ('Declared runner absent', "runner list didn't match the official acceptances"),
    ('runner gap', "runner list didn't match the official acceptances"),
    ('Acceptance field mismatch', "runner list didn't match the official acceptances"),
    ('identit', "runner list didn't match the official acceptances"),
    ('closed or in play', 'race already closed or running'),
    ('quarantined', 'venue is not a confirmed thoroughbred track'),
]


def plain_reasons(forecast):
    """One line explaining, in plain words, why races were not scored."""
    from collections import Counter
    diagnostics = forecast.get('provider_acquisition_diagnostics') or {}
    counts = Counter()
    for item in diagnostics.get('omissions') or []:
        reason = str(item.get('reason', ''))
        counts[next((text for key, text in PLAIN if key.lower() in reason.lower()), reason or 'unspecified')] += 1
    if counts:
        text = 'Why: ' + '; '.join(f'{n} race{"s" if n != 1 else ""}: {text}' for text, n in counts.most_common()) + '.'
        stale = {o.get('race_id') for o in diagnostics.get('omissions') or [] if 'expired' in str(o.get('reason', ''))}
        starts = sorted(r['scheduled_start'] for r in diagnostics.get('discovered_races') or []
                        if r.get('race_id') in stale and r.get('scheduled_start'))
        if starts:
            from datetime import datetime, timedelta, timezone
            first = datetime.fromisoformat(starts[0].replace('Z', '+00:00')).astimezone(timezone(timedelta(hours=10)))
            text += (f' Stale prices usually refresh close to the jump: try a single-race request a few minutes '
                     f'before a race (next affected race {first:%H:%M} Brisbane).')
        return text
    if any('IncompleteFields' in str(b) for b in forecast.get('blockers') or []):
        return 'Why: no race had a complete, current field with prices, so nothing could be scored safely.'
    return None


def enabled():
    return os.getenv('OPERATIONS_ISSUE_COMMENTS') == '1'


def marker(issue, phase):
    return f'<!-- monty-request:{issue}:{phase} -->'


def find(issue, phase):
    rows = transport.api(f'issues/{issue}/comments?per_page=100')
    tag = marker(issue, phase)
    return next((row for row in rows if (row.get('user') or {}).get('login') == BOT
                 and (row.get('body') or '').startswith(tag)), None)


def send(issue, phase, body):
    """Keep one bot comment per phase, including when a POST response is lost."""
    def write():
        existing = find(issue, phase)
        if existing:
            return existing
        # Retained tickets can expire during lookup or a lost-response retry.
        message = body() if callable(body) else body
        return transport.api(f'issues/{issue}/comments', 'POST', {'body': marker(issue, phase) + '\n' + message})

    return transport.retry(write)


def report(issue, phase, body):
    try:
        return send(issue, phase, body)
    except DELIVERY_ERRORS as exc:
        print(json.dumps(dict(request_id=issue, phase=phase, issue_delivery_error=type(exc).__name__,
                              github_status=getattr(exc, 'status', None))))
        return None


def links(index):
    lines = []
    for label, key in [('Forecast', 'forecast_path'), ('Receipt', 'receipt_path')]:
        if index.get(key):
            lines.append(f"[{label}](https://github.com/{transport.REPO}/blob/{transport.BRANCH}/{index[key]})")
    return ' · '.join(lines)


def result_body(request, forecast, receipt, index):
    view = projection(forecast, request, utcnow())
    status = index['request_status']
    lines = [f"**Monty {status} — {forecast['status']}**", '',
             f"Requested view: `{request['command']}` · {forecast['date']} (Brisbane)",
             f"Run: `{forecast['run_id']}` · [Workflow]({index['workflow_url']})", '']
    model = forecast.get('models', {}).get(request['version'], {})
    lines.append(f"Requested model: {request['version']} · {model.get('status', 'NOT RUN')} · "
                 f"{model.get('scored_races', 0)} races scored · Source mode: {forecast.get('source_mode', 'UNKNOWN')}")
    fallback = forecast.get('provider_fallback') or {}
    if fallback.get('outcome') == 'USED':
        lines.append(f"**Prices: KROK FALLBACK** — PuntersEdge could not cover this race (`{fallback.get('primary_reason')}`). "
                     "Data provided by Krok Odds.")
    elif fallback.get('outcome') == 'NOT_ATTEMPTED':
        lines.append(f"Krok fallback not attempted ({fallback.get('reason')}).")
    elif fallback.get('outcome'):
        lines.append(f"Krok fallback tried: {fallback['outcome']} ({fallback.get('reason')}).")
    if forecast.get('provider_snapshot_sha256'):
        source = 'Krok' if fallback.get('outcome') == 'USED' else forecast.get('evidence',{}).get('source','Provider')
        lines.append('Field and odds data: '+source+' snapshot · SHA-256 `' + forecast['provider_snapshot_sha256'] + '`')
    if index.get('reused_from_request'):
        lines.append(f"Shared verified forecast from request #{index['reused_from_request']}.")
    if forecast.get('captured_at'):
        lines += [f"Captured: {forecast['captured_at']} · Valid until: {forecast.get('valid_until')}",
                  'Recheck the five-minute limit and race jump at retrieval. Expired slips are historical.', '']
    if forecast.get('delivery_visibility')=='PRIVATE_RESULTS_AVAILABLE':
        from monty_operations import timestamp
        current=utcnow()
        fresh=sum(timestamp(r['captured_at'])<=current<timestamp(r['valid_until']) for r in forecast['private_delivery'].get('race_validity',[]))
        lines += ['**PRIVATE RESULTS AVAILABLE**' if fresh else '**PRIVATE RESULTS EXPIRED — fresh inference required**',
                  f'Current race assessments: {fresh}. Read the private receipt and recheck each race expiry before showing selections.']
    elif forecast.get('delivery_visibility')=='PRIVATE_EVIDENCE_ONLY':
        lines += ['**PRIVATE DELIVERY BLOCKED — not a predictive NO BET**', forecast.get('privacy_notice','Detailed model output requires authorised private delivery.')]
    if view['races']:
        lines.append(ticket(view))
    for race in view['races']:
        lines.append(f"{race['meeting']} R{race['race']} scheduled jump: {race.get('scheduled_start')}")
    if forecast.get('operational_outcome'):
        outcome = forecast['operational_outcome']
        evidence = forecast.get('operational_evidence')
        lines.append(f"Operational outcome: {outcome}" + (f" · {evidence}" if evidence else ''))
    if forecast.get('blockers'):
        lines.append('Outcome details: ' + '; '.join(forecast['blockers']))
    if forecast.get('blockers') and (reason := plain_reasons(forecast)):
        lines.append(reason)
    if forecast.get('credit_ledger'):
        from operations.credit_ledger import plain as ledger_plain
        if (line := ledger_plain(forecast['credit_ledger'])):
            lines.append(line)
    from operations.win_strategy import active, board_coverage
    new_strategy = active(request.get('date') or forecast.get('date'))
    default_day = new_strategy and (request.get('recovery') or request.get('consolidated'))
    if forecast.get('coverage_register') and not default_day:
        from operations.coverage import plain as coverage_plain
        if (line := coverage_plain(forecast['coverage_register'])):
            lines.append(line)
    if forecast.get('delivery_visibility') not in ('PRIVATE_EVIDENCE_ONLY','PRIVATE_RESULTS_AVAILABLE') and request.get('meeting') and not any(r['result'].get('ordered_selections') for r in view['races']):
        lines.append('No current Monty model selections for this race. See the model status and blockers above.')
    if forecast.get('private_delivery'):
        private=index.get('private_publication') or forecast['private_delivery']
        lines += ['Private results: https://github.com/'+private['repository']+'/blob/'+private['ref']+'/'+private['receipt_path'],
                  'Private receipt SHA-256: `'+private['receipt_sha256']+'`']
        tickets = private.get('tickets', {})
        stem = 'research-slip' if request.get('meeting') and request['version'] == 'V7' else 'combined-assessments'
        png = tickets.get(stem + '.png')
        expiry = private.get('png_valid_until')
        same_intent = bool(request.get('exotics_requested')) == bool(private.get('exotics_requested'))
        if png and not default_day and (not new_strategy or same_intent) and expiry and private.get('commit') and utcnow() < timestamp(expiry):
            url = 'https://github.com/'+private['repository']+'/raw/'+private['commit']+'/'+png
            text = tickets[stem + '.txt']
            text_url = 'https://github.com/'+private['repository']+'/raw/'+private['commit']+'/'+text
            lines.append(f'[Download private Monty Racing Smart Tipping Slip PNG]({url}) · [Copyable text]({text_url}) · expires {expiry}.')
        research = tickets.get('research-slip.png')
        if (request.get('meeting') and (not new_strategy or same_intent) and stem != 'research-slip' and research and expiry and private.get('commit')
                and utcnow() < timestamp(expiry)):
            raw = 'https://github.com/'+private['repository']+'/raw/'+private['commit']+'/'
            lines.append(f"V7 research slip (not official): [PNG]({raw + research})"
                         + (f" · [Copyable text]({raw + tickets['research-slip.txt']})" if tickets.get('research-slip.txt') else ''))
        board = private.get('day_board') or {}
        if default_day and private.get('commit'):
            requested = {'sweet-spot': ('sweet-spot', 'Sweet Spot'),
                         'traditional-best-bets': ('traditional-best-bets', 'Traditional Best Bets')}
            stem, label = requested.get(request.get('ticket'), ('day-board', 'Sweet Spot & Roughies'))
            if (private.get('board_sha256') or {}).get(stem + '.txt') and tickets.get(stem + '.png'):
                raw = 'https://github.com/'+private['repository']+'/raw/'+private['commit']+'/'
                coverage = board_coverage(board)
                if coverage:
                    lines.append(coverage + '.')
                lines.append(f"**{label}** · [PNG]({raw + tickets[stem + '.png']}) · "
                             f"[Copyable text]({raw + tickets[stem + '.txt']})")
            elif not index.get('private_rebuilt_board'):
                lines.append(f'**{label} delivery unavailable.** A current-policy private board is required.')
        elif tickets.get('day-board.png') and private.get('commit') and board.get('best_bets') is not None:
            raw = 'https://github.com/'+private['repository']+'/raw/'+private['commit']+'/'
            lines.append(f"**Day board** (all of today's runs, reranked: {board['best_bets']} best bets, {board['roughies']} roughies"
                         + (f"; {board['earlier_prices']} at earlier prices — recheck" if board['earlier_prices'] else '')
                         + f"): [PNG]({raw + tickets['day-board.png']}) · [Copyable text]({raw + tickets['day-board.txt']})")
            # Owner 12 Dec: SS / RMA SS ask for the Sweet Spot or merged ticket; always listed when present.
            for stem, label in (('day-board-plus-sweet', 'Best bets · roughies · Sweet Spot'), ('sweet-spot', 'Sweet Spot ($4–$10 win)')):
                if tickets.get(stem + '.png'):
                    line = f"**{label}**: [PNG]({raw + tickets[stem + '.png']}) · [Copyable text]({raw + tickets[stem + '.txt']})"
                    wanted = {'plus-sweet': 'day-board-plus-sweet', 'sweet-spot': 'sweet-spot'}.get(request.get('ticket'))
                    lines.append(('➡️ ' + line) if wanted == stem else line)
    if index.get('forecast_path'):
        lines += ['', links(index)]
    else:
        lines += ['', 'Results-branch publication unavailable. The verified slip is above; see the workflow artifact for files.']
    lines += [f"Forecast SHA-256: `{receipt['forecast_sha256']}`",
              f"Receipt SHA-256: `{index['receipt_sha256']}`"]
    return '\n'.join(lines)


def local_result(req, issue, run_id, workflow_url, public):
    raw = (public / 'forecast.json').read_bytes()
    receipt_raw = (public / 'receipt.json').read_bytes()
    forecast, receipt = json.loads(raw), json.loads(receipt_raw)
    if (forecast['run_id'] != run_id or receipt['run_id'] != run_id
            or forecast['date'] != req['date'] or receipt['date'] != req['date']
            or forecast['status'] != receipt['status']
            or hashlib.sha256(raw).hexdigest() != receipt['forecast_sha256']):
        raise ValueError('Issue result integrity mismatch')
    index = dict(request_id=issue, run_id=run_id, workflow_url=workflow_url, request=req,
                 status=forecast['status'], request_status='FAILED' if forecast['status'] == 'FAILED' else 'COMPLETED',
                 forecast_integrity_verified=True, forecast_sha256=receipt['forecast_sha256'],
                 receipt_sha256=hashlib.sha256(receipt_raw).hexdigest())
    return forecast, receipt, index


def archived_result(req, index):
    """Project a shared existing capture in the requested issue's model/view."""
    raw = transport.read_bytes(index['forecast_path'])
    receipt_raw = transport.read_bytes(index['receipt_path'])
    if hashlib.sha256(raw).hexdigest() != index['forecast_sha256'] or hashlib.sha256(receipt_raw).hexdigest() != index['receipt_sha256']:
        raise ValueError('Stored issue result integrity mismatch')
    forecast, receipt = json.loads(raw), json.loads(receipt_raw)
    if receipt['forecast_sha256'] != index['forecast_sha256'] or forecast['run_id'] != index['run_id']:
        raise ValueError('Stored issue result run mismatch')
    return result_body(req, forecast, receipt, index)

