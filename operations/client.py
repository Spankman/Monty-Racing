"""Request and retrieval contract. C and SC only use read operations."""
import argparse
from datetime import timedelta
import hashlib
import json
import os
import re
import subprocess
import sys
from time import monotonic, sleep

from monty_operations import MAX_AGE_SECONDS, TZ, command, freshness, projection, selectable, ticket, timestamp, utcnow
from operations import transport
from operations.render import render
from operations.single_race import handoffs, research_request


RETRIEVAL_ERRORS = (RuntimeError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError)
DELIVERY_TIMEOUT_SECONDS = 120


def with_form_handoff(result, req):
    if req and req.get('meeting'):
        blockers = result.get('blockers') or [result['semantic_outcome']]
        reason = 'FAILED' if result['request_status'] == 'FAILED' else result['semantic_outcome'] or result.get('delivery_status')
        result['form_assessment_requests'] = [research_request(req, blockers, reason)]
    return result


def archived_rankings(forecast, req, now):
    """Deliver a scored single-race record without presenting old odds or a live ticket."""
    if not req.get('meeting'):
        return []
    records = []
    for race in forecast.get('races', []):
        if (race['meeting'].casefold() != req['meeting'].casefold() or str(race['race']) != str(req['race'])
                or req.get('country') not in (None, race['country'])):
            continue
        result = race['models'][req['version']]
        if result['status'] != 'SCORED' or not result.get('ranked_runners'):
            continue
        captured, decided, jump = map(timestamp, (race['captured_at'], result['decision_at'], race['scheduled_start']))
        if not (captured <= decided < jump and decided <= now and (decided - captured).total_seconds() < MAX_AGE_SECONDS):
            continue
        records.append(dict(label='HISTORICAL PRE-RACE ASSESSMENT — NO BET', meeting=race['meeting'],
                            race=race['race'], version=req['version'], decision_at=result['decision_at'],
                            scheduled_start=race['scheduled_start'],
                            rankings=[{key: row[key] for key in ('number', 'horse')} for row in result['ranked_runners']]))
    return records


def retrieve(index, request_id=None, req=None, now=None):
    state = transport.request_state(index)
    result = dict(request_id=request_id, request_status=state, run_id=None, workflow_url=None,
                  workflow_status=None, workflow_conclusion=None, semantic_outcome=None,
                  captured_at=None, capture_age_seconds=None,
                  valid_until=None, receipt=None)
    if index is None:
        return result
    result.update(run_id=index.get('run_id'), workflow_url=index.get('workflow_url'),
                  blockers=index.get('blockers', []))
    if state in transport.PENDING:
        return result
    result['semantic_outcome'] = index['status']
    if index.get('private_rebuilt_board'):
        result.update(private_rebuilt_board=index['private_rebuilt_board'], requested_view=req or index.get('request'))
    if not index.get('receipt_path') or not index.get('forecast_path'):
        return with_form_handoff(result, req) if state == 'FAILED' else result
    try:
        raw = transport.read_bytes(index['forecast_path'])
        if index.get('receipt_sha256'):
            receipt_bytes = transport.read_bytes(index['receipt_path'])
            if not receipt_bytes or hashlib.sha256(receipt_bytes).hexdigest() != index['receipt_sha256']:
                raise ValueError('Invalid receipt hash')
            receipt = json.loads(receipt_bytes)
        else:
            receipt = transport.read(index['receipt_path'])
        if not raw or not receipt or hashlib.sha256(raw).hexdigest() != index['forecast_sha256']:
            raise ValueError('Invalid forecast')
        if (receipt.get('forecast_sha256'), receipt.get('run_id'), receipt.get('status')) != (
            index['forecast_sha256'], index['run_id'], index['status']
        ):
            raise ValueError('Invalid receipt')
        forecast = json.loads(raw)
        if forecast['run_id'] != index['run_id'] or forecast['status'] != index['status']:
            raise ValueError('Forecast references another run')
    except (ValueError, KeyError, TypeError):
        return with_form_handoff(dict(result, semantic_outcome='INTEGRITY_CHECK_FAILED'), req)
    result.update(receipt=receipt, receipt_path=index['receipt_path'],
                  captured_at=forecast.get('captured_at'), valid_until=forecast.get('valid_until'),
                  blockers=forecast.get('blockers', []), source_mode=forecast.get('source_mode'),provider=forecast.get('provider'),
                  models=forecast.get('models', {}))
    if forecast.get('operational_outcome'):
        result.update(semantic_outcome=forecast['operational_outcome'],
                      operational_reason=forecast.get('operational_reason'),
                      operational_evidence=forecast.get('operational_evidence'))
    now = now or utcnow()
    captured = result['captured_at']
    if captured:
        try:
            capture = timestamp(captured)
            age = (now - capture).total_seconds()
            result['capture_age_seconds'] = age
            valid_until = min(timestamp(result['valid_until']), capture + timedelta(seconds=MAX_AGE_SECONDS))
            result['freshness'] = 'FRESH' if age >= 0 and now < valid_until else 'EXPIRED'
        except (ValueError, TypeError):
            result['freshness'] = 'UNVERIFIED'
    if forecast.get('delivery_visibility')=='PRIVATE_RESULTS_AVAILABLE':
        try:
            private=forecast['private_delivery']
            validity=private.get('race_validity',[])
            if req and req.get('meeting'):
                validity=[v for v in validity if v['meeting'].casefold()==req['meeting'].casefold() and str(v['race'])==str(req['race']) and req.get('country') in (None,v['country'])]
                if not validity:result.update(semantic_outcome='REQUEST_SCOPE_NOT_PRESENT',freshness='UNVERIFIED')
            if req and req.get('version'):
                scored=[v for v in validity if v.get('model_status',{}).get(req['version'])=='SCORED']
                if validity and not scored:
                    result['semantic_outcome']='EXECUTION FAILED' if forecast.get('models',{}).get(req['version'],{}).get('status')=='FAILED' else 'DATA BLOCKED'
                validity=scored
            available=sum(timestamp(v['captured_at'])<=now<timestamp(v['valid_until']) for v in validity)
            if validity and not available:result['freshness']='EXPIRED'
            ages=[(now-timestamp(v.get('price_observed_at') or v['captured_at'])).total_seconds() for v in validity]
            result.update(fresh_race_assessments=available,oldest_offer_age_seconds=max(ages) if ages else None,requested_view=req,
                delivery_status='PRIVATE_RESULTS_AVAILABLE' if result.get('freshness')=='FRESH' else 'PRIVATE_RESULTS_EXPIRED' if result.get('freshness')=='EXPIRED' else 'PRIVATE_REQUEST_SCOPE_UNAVAILABLE',
                private_delivery=private,selections_available=result.get('freshness')=='FRESH' and available>0)
        except (ValueError,TypeError,KeyError):
            result.update(delivery_status='PRIVATE_RECEIPT_METADATA_INVALID',semantic_outcome='DELIVERY FAILED',selections_available=False)
        return result
    if forecast.get('delivery_visibility')=='PRIVATE_EVIDENCE_ONLY':
        # Execution succeeded separately from delivery rights/access. Never hide
        # valid model execution as scope-missing, NO BET or a manual form handoff.
        result.update(model_execution_outcome=result['semantic_outcome'],
                      delivery_status='PRIVATE_DELIVERY_BLOCKED',
                      semantic_outcome='PRIVATE_DELIVERY_BLOCKED',
                      privacy_notice=forecast.get('privacy_notice'),
                      evidence=forecast.get('evidence'),selections_available=False)
        return result
    if req and req.get('meeting') and result.get('freshness')=='FRESH':
        pending=handoffs(projection(forecast,req,now))
        if pending:result['form_assessment_requests']=pending
    if req and req.get('meeting') and state=='FAILED' and not result.get('form_assessment_requests'):
        with_form_handoff(result, req)
    if state == 'COMPLETED' and result.get('freshness') == 'FRESH' and req:
        view = projection(forecast, req, now)
        if view['races'] and all(race['result']['freshness_at_retrieval'] != 'FRESH AT CHECK TIME'
                                 for race in view['races']):
            result['freshness'] = 'EXPIRED' if all(
                race['result']['freshness_at_retrieval'].startswith(('CLOSED', 'STALE'))
                for race in view['races']) else 'UNVERIFIED'
        elif not view['races'] and not forecast.get('operational_outcome'):
            result.update(semantic_outcome='REQUEST_SCOPE_NOT_PRESENT', freshness='UNVERIFIED')
        elif view['races']:
            result.update(view=view, ticket=ticket(view, now=now), html=render(view, now=now))
    if state == 'COMPLETED' and req and result.get('freshness') == 'EXPIRED':
        try:
            historical = archived_rankings(forecast, req, now)
        except (ValueError, TypeError, KeyError):
            historical = []
        if historical:
            result['archived_assessments'] = historical
    return result


def with_workflow_status(result, req=None, now=None):
    run_id = (result['run_id'] or '').split('-', 1)[0]
    if not re.fullmatch(r'[0-9]+', run_id):
        return result
    try:
        run = transport.api(f'actions/runs/{run_id}', optional=True)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError):
        run = None
    result.update(workflow_status=run.get('status') if run else None,
                  workflow_conclusion=run.get('conclusion') if run else None)
    if result['request_id'] is not None and result['request_status'] in transport.PENDING and result['workflow_status'] == 'completed':
        # The worker may have published between the initial read and the Actions query.
        index = transport.read(f"requests/{result['request_id']}.json")
        if transport.request_state(index) not in transport.PENDING:
            return dict(retrieve(index, result['request_id'], req if req and req['view'] != 'status' else None, now),
                        workflow_status=result['workflow_status'],
                        workflow_conclusion=result['workflow_conclusion'])
        result.update(request_status='FAILED', semantic_outcome='WORKFLOW_ENDED_WITHOUT_PUBLICATION')
        with_form_handoff(result, req)
    return result


def scope(req):
    # Each execution already computes both frozen versions and all views.
    return (req['date'], (req.get('meeting') or '').casefold(), req.get('race'), req.get('country') or 'AU')


def issue_delivery_status(result, now):
    """Give C a bounded acknowledgement status even if no index was written."""
    try:
        issue = transport.api(f"issues/{result['request_id']}", optional=True)
        if issue is None or transport.parse_request(issue) is None:
            return dict(result, request_status='FAILED', semantic_outcome='MONTY_REQUEST_NOT_FOUND')
        if issue.get('state') == 'closed':
            return dict(result, request_status='FAILED', semantic_outcome='REQUEST_CLOSED_WITHOUT_RESULT')
        age = (now - timestamp(issue['created_at'])).total_seconds()
    except RETRIEVAL_ERRORS:
        return dict(result, delivery_status='GITHUB_ISSUE_READ_UNAVAILABLE')
    if age >= DELIVERY_TIMEOUT_SECONDS:
        result['delivery_status'] = 'WORKER_ACKNOWLEDGEMENT_TIMEOUT'
    return result


def wait_for_request(request_id, req, *, timeout=DELIVERY_TIMEOUT_SECONDS, interval=3):
    """Poll exactly the accepted issue. A local timeout never changes its state."""
    deadline = monotonic() + timeout
    result = retrieve(None, request_id)
    while True:
        try:
            index = transport.read(f'requests/{request_id}.json')
            result = retrieve(index, request_id, req)
            if result['request_status'] not in transport.PENDING:
                return result
        except RETRIEVAL_ERRORS:
            result['delivery_status'] = 'RESULT_READ_UNAVAILABLE'
        remaining = deadline - monotonic()
        if remaining <= 0:
            try:
                result = with_workflow_status(result, req)
            except RETRIEVAL_ERRORS:
                pass
            if result['request_status'] not in transport.PENDING:
                return result
            reason = ('GITHUB_RESULT_READ_TIMEOUT' if result.get('delivery_status') else
                      'RESULT_PUBLICATION_TIMEOUT' if result.get('run_id') else 'WORKER_ACKNOWLEDGEMENT_TIMEOUT')
            return with_form_handoff(dict(result, delivery_status=reason, blockers=[reason]), req)
        sleep(min(interval, remaining))


def handle(text, *, date=None, country=None, request_id=None, now=None):
    if text.strip().casefold() == 'sc':
        from operations.scorecard_readback import retrieve as scorecard_retrieve
        if any(value is not None for value in (date, country, request_id)):
            raise ValueError('SC retrieves the latest cumulative scorecard without race filters')
        return scorecard_retrieve()
    day = date or (now or utcnow()).astimezone(TZ).date().isoformat()
    req = command(text, day, country)
    status_only=req['view']=='status'
    target=None
    if status_only and request_id is None:
        match=next(((n,item) for n,item in transport.requests(include_processed=True)
                    if item['date']==day and (not country or item['country']==country)),None)
        if match:request_id,target=match
        else:
            index=transport.read(f'daily/{day}/latest.json')
            return with_workflow_status(retrieve(index,req=index.get('request') if index else None,now=now))
    if request_id is not None:
        index=transport.read(f'requests/{request_id}.json')
        if status_only and index is None:
            return issue_delivery_status(retrieve(None, request_id), now or utcnow())
        target=(target or (index.get('request') if index else None)) if status_only else req
        if status_only and target is None:
            target=next((item for n,item in transport.requests(include_processed=True) if n==request_id),None)
        result=retrieve(index,request_id,target,now)
        if status_only and result['request_status'] in transport.PENDING and index.get('updated_at'):
            try:
                age = ((now or utcnow()) - timestamp(index['updated_at'])).total_seconds()
                if age >= DELIVERY_TIMEOUT_SECONDS:
                    result['delivery_status'] = 'RESULT_PUBLICATION_TIMEOUT'
            except (ValueError, TypeError):
                result['delivery_status'] = 'REQUEST_UPDATE_TIME_UNVERIFIED'
        return with_workflow_status(result,target,now) if status_only or result['request_status'] in transport.PENDING else result

    # C and explicit request readbacks have already returned. A new single
    # selection must not return an earlier completed assessment.
    if req.get('meeting') and not req.get('recovery'):
        pending = next(((n, item) for n, item in transport.requests(include_processed=True)
                        if scope(item) == scope(req)), None)
        if pending:
            number, item = pending
            index = transport.read(f'requests/{number}.json')
            if (transport.request_state(index) in transport.PENDING
                    and item.get('command') == req['command']
                    and item.get('exotics_requested') == req.get('exotics_requested')):
                return with_workflow_status(retrieve(index, number, req, now), req, now)
        return retrieve(None, transport.enqueue(req), now=now)

    # Reuse only the newest matching scope, never an unrelated/older request.
    # A failed/expired newest request does not fall back to earlier selections.
    match=next(((n,item) for n,item in transport.requests(include_processed=True)
                if scope(item)==scope(req)),None)
    if match:
        number,_=match
        saved=retrieve(transport.read(f'requests/{number}.json'),number,req,now)
        if saved['request_status'] in transport.PENDING:
            return with_workflow_status(saved,req,now)
        legacy_block=bool(req.get('meeting') and any(r['result'].get('status') in ('BLOCKED','FAILED') and not r['result'].get('assessment_level') for r in saved.get('view',{}).get('races',[])))
        if not legacy_block and saved['request_status']=='COMPLETED' and saved.get('source_mode')=='LIVE' and saved.get('provider')==os.getenv('MONTY_PRICE_PROVIDER','PuntersEdge') and ('view' in saved or 'form_assessment_requests' in saved or saved.get('private_delivery') and saved.get('freshness')=='FRESH'):return saved
    elif req['command'] in ('RM6','RM7') and not country:
        saved=retrieve(transport.read(f'daily/{day}/latest.json'),req=req,now=now)
        legacy_block=bool(req.get('meeting') and any(r['result'].get('status') in ('BLOCKED','FAILED') and not r['result'].get('assessment_level') for r in saved.get('view',{}).get('races',[])))
        if not legacy_block and saved['request_status']=='COMPLETED' and saved.get('source_mode')=='LIVE' and saved.get('provider')==os.getenv('MONTY_PRICE_PROVIDER','PuntersEdge') and ('view' in saved or 'form_assessment_requests' in saved or saved.get('private_delivery') and saved.get('freshness')=='FRESH'):return saved
    number=transport.enqueue(req)
    return retrieve(None,number,now=now)


def read_private_bytes(path, commit):
    """Read an immutable owner-private blob with the caller's gh credentials."""
    from operations.private_delivery import REPO
    endpoint = f'repos/{REPO}/contents/{path}?ref={commit}'
    response = subprocess.run(
        ['gh', 'api', endpoint, '--method', 'GET', '-H', 'Accept: application/vnd.github.raw+json'],
        capture_output=True, timeout=10)
    if response.returncode:
        raise RuntimeError('Private archive read failed')
    return response.stdout


def _board_text_name(request):
    return {'sweet-spot': 'sweet-spot.txt', 'traditional-best-bets': 'traditional-best-bets.txt'}.get(
        request.get('ticket'), 'day-board.txt')


def retrieve_combined_private(result, *, reader=read_private_bytes, clock=utcnow):
    """Materialize a combined ticket from verified private bytes at read time."""
    from operations.private_delivery import REPO
    from operations.tickets import combined
    from operations.ticket_png import render_text

    pointer = result.get('private_delivery')
    request = result.get('requested_view') or {}
    from operations.win_strategy import active
    rebuilt = result.get('private_rebuilt_board')
    if rebuilt and result.get('request_status') == 'COMPLETED' and active(request.get('date')):
        try:
            day = request['date']
            prefix, commit = rebuilt['path'], rebuilt['commit']
            if (not re.fullmatch(rf'runs/{re.escape(day)}/rebuild-\d{{8}}T\d{{6}}Z/', prefix)
                    or not re.fullmatch(r'[0-9a-f]{40}', commit)):
                raise ValueError('Invalid rebuilt board locator')
            name = _board_text_name(request)
            raw = reader(prefix + name, commit)
            if hashlib.sha256(raw).hexdigest() != rebuilt['ticket_sha256'][name]:
                raise ValueError('Invalid rebuilt board hash')
            return dict(result, combined_ticket=raw.decode('utf-8'), selections_available=False,
                        delivery_status='PRIVATE_PUBLISHED_BOARD_RETRIEVED', combined_retrieved_at=clock().isoformat())
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
            return dict(result, delivery_status='PRIVATE_COMBINED_READ_FAILED', selections_available=False)
    default_board = bool(pointer and active(pointer.get('date')) and (request.get('consolidated') or request.get('recovery')))
    if not pointer or result.get('request_status') != 'COMPLETED' or not (result.get('selections_available') or default_board or (active(pointer.get('date')) and request.get('meeting'))):
        return result
    try:
        run, day, commit = pointer['run_id'], pointer['date'], pointer['commit']
        if (pointer['repository'] != REPO or run != result['run_id']
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', run)
                or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day)
                or not re.fullmatch(r'[0-9a-f]{40}', commit)):
            raise ValueError('Invalid private locator')
        prefix = f'runs/{day}/{run}/'
        if (pointer['receipt_path'], pointer['forecast_path']) != (
                prefix + 'receipt.json', prefix + 'forecast.json'):
            raise ValueError('Invalid private paths')
        raw = reader(pointer['receipt_path'], commit)
        if hashlib.sha256(raw).hexdigest() != pointer['receipt_sha256']:
            raise ValueError('Invalid private receipt hash')
        receipt = json.loads(raw)
        raw = reader(pointer['forecast_path'], commit)
        digest = hashlib.sha256(raw).hexdigest()
        if digest != pointer['forecast_sha256'] or digest != receipt['files']['forecast.json']:
            raise ValueError('Invalid private forecast hash')
        forecast = json.loads(raw)
        for record in (receipt, forecast):
            if (record['run_id'], record['date'], record['provider'], record['status']) != (
                    run, day, 'PuntersEdge', pointer['status']):
                raise ValueError('Private run metadata mismatch')
        if not receipt.get('personal_owner_only') or forecast['source_mode'] != 'LIVE':
            raise ValueError('Invalid private delivery scope')
        now = clock()
        if default_board:
            name = _board_text_name(request)
            if ((pointer.get('tickets') or {}).get(name) != prefix + name
                    or not (pointer.get('board_sha256') or {}).get(name)):
                raise ValueError('Current-policy private ticket unavailable')
            raw = reader(prefix + name, commit)
            if hashlib.sha256(raw).hexdigest() != pointer['board_sha256'][name]:
                raise ValueError('Invalid private board hash')
            return dict(result, combined_ticket=raw.decode('utf-8'),
                        combined_retrieved_at=now.isoformat(), selections_available=False,
                        delivery_status='PRIVATE_PUBLISHED_BOARD_RETRIEVED')
        single = bool(request.get('meeting')) or any(r.get('single_race_assessment') for r in forecast['races'])
        # Owner 11 Dec: a single-race request needs the latest prices (5-minute rule kept); the daily best bets
        # and roughies use whatever is known when asked.
        validity = {(row['country'], row['meeting'].casefold(), str(row['race']))
                    for row in pointer['race_validity']
                    if timestamp(row['captured_at']) <= now}

        def wanted(row, fresh_only):
            return ((row['country'], row['meeting'].casefold(), str(row['race'])) in validity
                    and (freshness(row, now) == 'FRESH AT CHECK TIME' if fresh_only else selectable(row, now))
                    and request.get('country') in (None, row['country'])
                    and (not request.get('meeting') or (row['meeting'].casefold(), str(row['race'])) ==
                         (request['meeting'].casefold(), str(request['race']))))
        # Owner 11 Dec 11:18: a single race prefers the latest prices; if none are current, fall back to the best we have.
        races = [row for row in forecast['races'] if wanted(row, single)]
        if single and not races:
            races = [row for row in forecast['races'] if wanted(row, False)]
            result = dict(result, price_fallback='OLDER PRICE — LATEST UNAVAILABLE')
        scoped = request.get('meeting') or any(race.get('single_race_assessment') for race in races)
        source = dict(forecast, races=races)
        if scoped:
            research = request.get('version') == 'V7'
            view = projection(source, dict(exotics_requested=bool(request.get('exotics_requested')),
                                           version='V7' if research else 'V6',
                                           view='shadow' if research else 'provisional',
                                           allow_older=bool(result.get('price_fallback'))), now)
        else:
            view = combined(source, now, private_daily_ruffies=True)
        if not races:
            return dict(result, freshness='EXPIRED', delivery_status='PRIVATE_RESULTS_EXPIRED',
                        selections_available=False, fresh_race_assessments=0)
        if not view['races'] and not view.get('daily_ruffies'):
            return dict(result, delivery_status='PRIVATE_NO_CURRENT_ASSESSMENTS',
                        selections_available=False, fresh_race_assessments=0)
        options = {}
        if scoped and active(day):
            options['headline'] = 'REQUESTED EXOTICS' if request.get('exotics_requested') else 'SINGLE RACE SELECTION'
        return dict(result, combined_ticket=render_text(view, now, **options),
                    delivery_status='PRIVATE_OLDER_ASSESSMENT_RETRIEVED' if result.get('price_fallback')
                    else result.get('delivery_status', 'PRIVATE_RESULTS_AVAILABLE'),
                    fresh_race_assessments=len(races), displayed_best_bet_races=len(view['races']),
                    combined_retrieved_at=now.isoformat())
    except (RuntimeError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return dict(result, delivery_status='PRIVATE_COMBINED_READ_FAILED', selections_available=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command')
    parser.add_argument('--date')
    parser.add_argument('--country', choices=['AU', 'NZ'])
    parser.add_argument('--request-id', type=int)
    parser.add_argument('--no-wait', action='store_true')
    parser.add_argument('--combined-private', action='store_true', help='Render a private combined ticket using read-only C')
    args = parser.parse_args()
    if args.combined_private and args.command.strip().upper() != 'C':
        parser.error('--combined-private requires read-only C')
    result = handle(args.command, date=args.date, country=args.country, request_id=args.request_id)
    if args.command.strip().casefold() == 'sc':
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    req = command(args.command, args.date, args.country)
    if (req['view'] != 'status' and not args.no_wait and result['request_id'] is not None
            and result['request_status'] in transport.PENDING):
        print(f"Monty request #{result['request_id']} — {result['request_status']}", file=sys.stderr, flush=True)
        result = wait_for_request(result['request_id'], req)
    if args.combined_private:
        result = retrieve_combined_private(result)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
