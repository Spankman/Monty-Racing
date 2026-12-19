"""Exact, pre-setup reuse of already published owner tickets. No provider imports."""
import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from monty_operations import MAX_AGE_SECONDS, TZ, V7_COMMIT, V7_MODEL_SHA, timestamp, utcnow
from operations import issue_delivery, transport

V6_SHA = 'f44e31f74ed017f915963950b17f144fbf6c994854403a39ba197fe5923d3fb7'


def intent(req):
    # Different commands, categories, versions and exotic intent cannot share a ticket.
    return {k: v for k, v in req.items() if k != 'requested_at'}


def key(req):
    # One latest pointer per race, so a later blocked request supersedes all views.
    identity = [req.get(k) for k in ('date','country','meeting','race')]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return 'single/v1/' + digest + '.json'


def checked(index, req, now):
    run = index['run_id']
    if (index.get('private_publication') or index.get('request_id') is None
            or not re.fullmatch(r'[0-9]+-[0-9]+-[0-9]+', run)
            or intent(index['request']) != intent(req) or not req.get('meeting')
            or index['date'] != req['date'] or req['date'] != now.astimezone(TZ).date().isoformat()
            or index.get('forecast_integrity_verified') is not True
            or not transport.reusable(index, req, now) or index['provider'] != 'PuntersEdge'
            or now >= timestamp(index['valid_until'])):
        return
    prefix = f"runs/{req['date']}/{run}/"
    paths = [prefix + name + '.json' for name in ('forecast', 'receipt')]
    if paths != [index['forecast_path'], index['receipt_path']]:
        return
    with ThreadPoolExecutor(2) as pool:
        raw, proof = pool.map(transport.read_bytes, paths)
    if (hashlib.sha256(raw).hexdigest() != index['forecast_sha256']
            or hashlib.sha256(proof).hexdigest() != index['receipt_sha256']):
        return
    f, receipt = json.loads(raw), json.loads(proof)
    if (any(doc[k] != index[k] for doc in (f, receipt)
            for k in ('run_id', 'date', 'status', 'provider', 'source_mode', 'models'))
            or receipt['forecast_sha256'] != index['forecast_sha256']
            or receipt.get('model_artifacts_unchanged') is not True
            or f.get('delivery_visibility') != 'PRIVATE_RESULTS_AVAILABLE'
            or f.get('provider_fallback') or f.get('races') or index.get('blocker_codes')):
        return
    models = f['models']
    if (models['V6']['model_sha256'] != V6_SHA or models['V7']['model_sha256'] != V7_MODEL_SHA
            or models['V7']['commit'] != V7_COMMIT or not os.getenv('GITHUB_SHA')
            or models['V6']['commit'] != os.environ['GITHUB_SHA']
            or models[req['version']]['status'] != 'SCORED'):
        return
    p = f['private_delivery']
    if (p['repository'] != 'Spankman/Monty-Private-Archive' or p['run_id'] != run
            or p['ref'] != 'monty-operational-private-results'
            or p['date'] != req['date'] or p['provider'] != 'PuntersEdge'
            or p['receipt_path'] != prefix + 'receipt.json' or p['forecast_path'] != prefix + 'forecast.json'
            or not re.fullmatch('[0-9a-f]{40}', p['commit'])
            or not all(re.fullmatch('[0-9a-f]{64}', p[k]) for k in ('receipt_sha256','forecast_sha256'))
            or len(p['race_validity']) != 1 or p['png_delivery_status'] != 'AVAILABLE'
            or p['exotics_requested'] != bool(req.get('exotics_requested'))):
        return
    stem = 'research-slip' if req['version'] == 'V7' else 'combined-assessments'
    if any(p['tickets'].get(stem + ext) != prefix + stem + ext for ext in ('.png', '.txt')):
        return
    race = p['race_validity'][0]
    if (any(race[k] != req[k] for k in ('country', 'meeting', 'race'))
            or race['model_status'][req['version']] != 'SCORED'):
        return
    captured = timestamp(race['captured_at'])
    observed = timestamp(race['price_observed_at'])
    until = min(timestamp(race['scheduled_start']), timestamp(race['valid_until']),
                timestamp(p['png_valid_until']), timestamp(f['valid_until']), timestamp(index['valid_until']),
                observed + timedelta(seconds=MAX_AGE_SECONDS), captured + timedelta(seconds=MAX_AGE_SECONDS))
    if (observed <= captured <= now < until
            and captured == timestamp(f['captured_at']) == timestamp(index['captured_at'])):
        return f, receipt, until


def serve(req, number):
    if not req.get('meeting') or req.get('recovery') or req.get('view') in ('status', 'results'):
        return False
    try:
        index = transport.read(key(req))
        if not index or index.get('request_id') == number:
            return False
        if not transport.reusable(index, req, utcnow()):
            return False
        with ThreadPoolExecutor(2) as pool:
            current = pool.submit(transport.request_for_issue, number)
            terminal = pool.submit(issue_delivery.find, number, 'terminal')
            hit = checked(index, req, utcnow())
            if terminal.result():
                return True
            if not hit or current.result() != req:
                return False
        forecast, receipt, until = hit
        reused = dict(index, request_id=number, request=req, reused_from_request=index['request_id'])
        if utcnow() + timedelta(seconds=5) >= until:
            return False
        # The source is immutable. Reserve this request before any terminal comment.
        transport.write_index(f'requests/{number}.json', reused, immutable_terminal=True)

        def message():
            if utcnow() >= until:
                return 'Monty retained slip expired before delivery. No live ticket issued.'
            return issue_delivery.result_body(req, forecast, receipt, reused)

        return bool(issue_delivery.report(number, 'terminal', message))
    except (AttributeError, OverflowError, *issue_delivery.DELIVERY_ERRORS) as exc:
        print(json.dumps(dict(stage='retained_single_deferred', error=type(exc).__name__)))
        return False
