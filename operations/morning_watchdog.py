"""One dated RMA attempt in the serialized operations lane, with private readback."""
from datetime import datetime, time, timedelta
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo

BRISBANE = ZoneInfo('Australia/Brisbane')
RUN_ID = re.compile(r'[A-Za-z0-9_-]{1,100}')


def decide(now, public_read, private_read):
    now = now.astimezone(BRISBANE)
    day = now.date().isoformat()
    if not time(8, 10) <= now.time() < time(12):
        return 'OUTSIDE_MORNING_WINDOW', None
    pointer = json.loads(private_read(f'daily/{day}/latest.json') or b'{}')
    claim = public_read(f'morning/{day}.json')
    latest = public_read(f'daily/{day}/latest.json')
    # A crash can leave a valid run but no private latest pointer. The dated
    # reservation identifies the only run we can recover without acquisition.
    if not pointer and claim and claim.get('date') == day:
        run = claim.get('run_id')
        if isinstance(run, str) and RUN_ID.fullmatch(run):
            prefix = f'runs/{day}/{run}/'
            receipt = json.loads(private_read(prefix + 'receipt.json') or b'{}')
            raw = private_read(prefix + 'forecast.json')
            if (raw and receipt.get('date') == day and receipt.get('run_id') == run
                    and sha256(raw).hexdigest() == receipt.get('forecast_sha256')
                    and not (json.loads(raw).get('request_scope') or {}).get('meeting')):
                return 'REPAIR_EXISTING_PUBLICATION', run
    run = pointer.get('run_id')
    if run:
        if pointer.get('date') != day or not RUN_ID.fullmatch(run):
            raise ValueError('Invalid private morning pointer')
        prefix = f'runs/{day}/{run}/'
        raw = private_read(prefix + 'forecast.json')
        forecast = json.loads(raw or b'{}')
        if not (forecast.get('request_scope') or {}).get('meeting'):
            has_board = bool(private_read(prefix + 'day-board.txt'))
            has_index = bool(private_read(f'index/{day}.json'))
            has_early = bool(private_read(f'early/{day}.json'))
            if raw and (not has_index or (pointer.get('status') != 'DATA_BLOCKED' and not has_early)):
                return 'REPAIR_EXISTING_PUBLICATION', run
            return ('PRIVATE_BOARD_PRESENT' if has_board else 'PRIVATE_RUN_PRESENT'), run
    if (claim and claim.get('date') == day and claim.get('status') == 'ATTEMPT_RESERVED'
            and claim.get('attempt') == 1 and not latest):
        try:
            reserved_at = datetime.fromisoformat(claim['reserved_at'])
        except (KeyError, TypeError, ValueError):
            reserved_at = None
        if reserved_at and reserved_at.utcoffset() is not None and now - reserved_at >= timedelta(minutes=30):
            return 'REACQUIRE_UNSTARTED', None
    if claim or (latest and not (latest.get('request') or {}).get('meeting')):
        return 'EXISTING_ATTEMPT_REQUIRES_RECOVERY', None
    return 'ACQUIRE_ONCE', None
