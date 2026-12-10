"""One dated RMA attempt in the serialized operations lane, with private readback."""
from datetime import time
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
    latest = public_read(f'daily/{day}/latest.json')
    if public_read(f'morning/{day}.json') or (latest and not (latest.get('request') or {}).get('meeting')):
        return 'EXISTING_ATTEMPT_REQUIRES_RECOVERY', None
    return 'ACQUIRE_ONCE', None
