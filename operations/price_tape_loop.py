"""Self-renewing driver for the research price tape (PRICE-01). Owner request 7 Dec 2026, 21:10.

GitHub's schedule fired the tape once in four days, and a 6-hour run exceeds the 360-minute job limit,
so it was cancelled. This loop doesn't depend on cron:
- Inside the daily window (12:04-18:04 Brisbane), it tapes every 15 minutes until the window closes or the
  hand-over point.
- Outside the window, it sleeps until the window opens or the hand-over point.
- At the hand-over point (5h30 per run, inside the job limit), it dispatches a fresh run of itself.
Reads stay on the 15-minute grid inside the window, so the daily cost stays <= 24 reads x 2 credits = 48,
the approved cap, however runs are split. Actions minutes are free for this public repository.
"""
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo('Australia/Brisbane')
START, HOURS, EVERY_MIN = (12, 4), 6, 15
HANDOVER = timedelta(hours=5, minutes=30)


def window(now):
    local = now.astimezone(TZ)
    start = local.replace(hour=START[0], minute=START[1], second=0, microsecond=0)
    if local >= start + timedelta(hours=HOURS):
        start += timedelta(days=1)
    return start.astimezone(timezone.utc), (start + timedelta(hours=HOURS)).astimezone(timezone.utc)


def plan(now, deadline):
    """('tape', hours, budget) or ('sleep', seconds) for the next stage of this run."""
    start, end = window(now)
    if start <= now < end:
        until = min(end, deadline)
        hours = max(0.0, (until - now).total_seconds() / 3600)
        reads = max(0, math.ceil(hours * 60 / EVERY_MIN))
        return ('tape', round(hours, 3), min(48, 2 * reads)) if reads else ('sleep', 60)
    return ('sleep', max(0, (min(start, deadline) - now).total_seconds()))


def redispatch():
    subprocess.run(['gh', 'workflow', 'run', 'monty-price-tape.yml', '-f', 'mode=loop'], check=False)


def main(clock=lambda: datetime.now(timezone.utc), sleep=time.sleep, tape=None, handoff=redispatch):
    if tape is None:
        from operations import price_tape
        tape = price_tape.main
    began = clock()
    deadline = began + HANDOVER
    while clock() < deadline:
        step = plan(clock(), deadline)
        print(json.dumps(dict(stage='price_tape_loop', step=step[0], detail=step[1:], at=clock().isoformat())), flush=True)
        if step[0] == 'tape':
            tape(['--hours', str(step[1]), '--every', str(EVERY_MIN), '--budget', str(step[2])])
        else:
            sleep(min(step[1], (deadline - clock()).total_seconds()) or 1)
    handoff()
    return 0


if __name__ == '__main__':
    sys.exit(main())
