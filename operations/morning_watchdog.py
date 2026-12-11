"""One dated RMA attempt in the serialized operations lane, with private readback."""
from datetime import datetime, time, timedelta
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo

BRISBANE = ZoneInfo('Australia/Brisbane')
RUN_ID = re.compile(r'[A-Za-z0-9_-]{1,100}')


def verified_bundle(day, run, read, pointer=None):
    if not RUN_ID.fullmatch(run):
        raise ValueError('Invalid run identifier')
    prefix = f'runs/{day}/{run}/'
    receipt_raw, forecast_raw = (read(prefix + name) for name in ('receipt.json', 'forecast.json'))
    if not receipt_raw and not forecast_raw and pointer is None:
        return None, None, None, None
    if not receipt_raw or not forecast_raw:
        raise ValueError('Incomplete original private bundle')
    receipt, forecast = json.loads(receipt_raw), json.loads(forecast_raw)
    receipt_hash, forecast_hash = sha256(receipt_raw).hexdigest(), sha256(forecast_raw).hexdigest()
    if (receipt.get('schema') != 'monty.private-delivery-receipt.v1'
            or forecast.get('schema') != 'monty.operations.v1'
            or not all(doc.get('date') == day and doc.get('run_id') == run
                       for doc in (receipt, forecast))
            or receipt.get('status') != forecast.get('status')
            or receipt.get('forecast_sha256') != forecast_hash
            or receipt.get('files', {}).get('forecast.json') != forecast_hash):
        raise ValueError('Private receipt/forecast mismatch')
    if pointer and (pointer.get('receipt_path'), pointer.get('forecast_path'), pointer.get('receipt_sha256'),
                    pointer.get('forecast_sha256'), pointer.get('status')) != (
            prefix + 'receipt.json', prefix + 'forecast.json', receipt_hash, forecast_hash, forecast['status']):
        raise ValueError('Private pointer mismatch')
    return receipt, forecast, receipt_hash, forecast_hash


def restore_pointer(day, run, sink):
    """Regenerate the canonical pointer without re-rendering original views."""
    from operations.private_delivery import BRANCH, REPO, encoded
    path = f'daily/{day}/latest.json'
    if sink.read(path):
        return False
    receipt, forecast, receipt_hash, forecast_hash = verified_bundle(day, run, sink.read)
    if not receipt or (forecast.get('request_scope') or {}).get('meeting'):
        return False
    prefix = f'runs/{day}/{run}/'
    allowed = ('combined-assessments.png', 'combined-assessments.txt', 'combined-qualified.txt',
               'v6-official.txt', 'v6-provisional.txt', 'v7-shadow.txt', 'v7-provisional.txt')
    tickets = {}
    for name in allowed:
        expected = receipt['files'].get(name)
        if expected:
            raw = sink.read(prefix + name)
            if raw and sha256(raw).hexdigest() == expected:
                tickets[name] = prefix + name
    png_present = 'combined-assessments.png' in tickets
    pointer = dict(schema='monty.private-result-index.v1', repository=REPO, ref=BRANCH,
                   date=day, run_id=run, status=forecast['status'], provider=forecast.get('provider'),
                   forecast_path=prefix + 'forecast.json', receipt_path=prefix + 'receipt.json',
                   forecast_sha256=forecast_hash, receipt_sha256=receipt_hash, tickets=tickets,
                   captured_at=forecast.get('captured_at'), valid_until=forecast.get('valid_until'),
                   png_delivery_status='AVAILABLE' if png_present else 'UNAVAILABLE',
                   png_valid_until=forecast.get('captured_at') if png_present else None,
                   recovered_pointer=True, original_live_window_unverified=True)
    sink.commit({path: encoded(pointer)}, create_only=(path,), retries=0,
                message=f'Restore verified Monty morning pointer {day} [skip ci]')
    return True


def unstarted_retry_due(claim, day, now):
    if (not claim or claim.get('date') != day or claim.get('status') != 'ATTEMPT_RESERVED'
            or claim.get('attempt') != 1):
        return False
    try:
        reserved_at = datetime.fromisoformat(claim['reserved_at'])
        return reserved_at.utcoffset() is not None and now - reserved_at >= timedelta(minutes=30)
    except (KeyError, TypeError, ValueError):
        return False


def decide(now, public_read, private_read):
    now = now.astimezone(BRISBANE)
    day = now.date().isoformat()
    if not time(8, 10) <= now.time() < time(12):
        return 'OUTSIDE_MORNING_WINDOW', None
    pointer = json.loads(private_read(f'daily/{day}/latest.json') or b'{}')
    claim = public_read(f'morning/{day}.json')
    latest = public_read(f'daily/{day}/latest.json')
    candidate = pointer or claim or {}
    run = candidate.get('run_id')
    if run:
        if candidate.get('date') != day or not isinstance(run, str) or not RUN_ID.fullmatch(run):
            return 'PRIVATE_BUNDLE_UNVERIFIED', None
        try:
            receipt, forecast, _, _ = verified_bundle(
                day, run, private_read, pointer if pointer else None)
        except (ValueError, TypeError, KeyError):
            return 'PRIVATE_BUNDLE_UNVERIFIED', run
        if receipt and not (forecast.get('request_scope') or {}).get('meeting'):
            if not pointer:
                return 'RESTORE_PRIVATE_POINTER', run
            has_index = bool(private_read(f'index/{day}.json'))
            has_early = bool(private_read(f'early/{day}.json'))
            if not has_index or (pointer.get('status') != 'DATA_BLOCKED' and not has_early):
                return 'REPAIR_EXISTING_PUBLICATION', run
            if not private_read(f'coverage/{day}.json'):
                return 'PRIVATE_COVERAGE_UNAVAILABLE', run
            png = (pointer.get('tickets') or {}).get('combined-assessments.png')
            if receipt.get('png_delivery_status') == 'AVAILABLE':
                if png != f'runs/{day}/{run}/combined-assessments.png':
                    return 'PRIVATE_PNG_UNAVAILABLE', run
                raw = private_read(png)
                if not raw or sha256(raw).hexdigest() != receipt.get('files', {}).get('combined-assessments.png'):
                    return 'PRIVATE_PNG_UNAVAILABLE', run
            has_board = bool(private_read(f'runs/{day}/{run}/day-board.txt'))
            return ('PRIVATE_BOARD_PRESENT' if has_board else 'PRIVATE_RUN_PRESENT'), run
        if pointer and not receipt:
            return 'PRIVATE_BUNDLE_UNVERIFIED', run
    if not latest and unstarted_retry_due(claim, day, now):
        return 'REACQUIRE_UNSTARTED', None
    if claim or (latest and not (latest.get('request') or {}).get('meeting')):
        return 'EXISTING_ATTEMPT_REQUIRES_RECOVERY', None
    return 'ACQUIRE_ONCE', None
