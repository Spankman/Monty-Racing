"""Prospective price tape for market-movement research (owner approval 4 Dec 2026).

Every --every minutes until --hours have passed, reads PuntersEdge
next-to-go for the next 20 AU horse races (2 credits per read) and keeps the
raw board with its read time. Each race is seen several times in its last
hour (about 60/45/30/15 minutes before the jump at the default 15-minute
interval), which builds timestamped prices for decision-point studies.
Daily credit cap (--budget, default 48). Raw boards are licensed: stored on Monty-Private-Archive branch
`price-tape` only, gzip then CMS AES-256-CBC encrypted to the owner recovery certificate (owner approval
31f5d88, same mechanism as operations/quote_archive.py). No permission or no encryption -> nothing is read
or stored (fail closed); boards are never written in plaintext.

python -m operations.price_tape --hours 6 --every 15 --budget 48
"""
import argparse
import gzip
import json
import os
import time
from datetime import datetime, timedelta, timezone

from operations.acquire_rq_form import commit

BRANCH = 'price-tape'


DAILY_CAP = 48


def main(argv=None, sleep=time.sleep, now=lambda: datetime.now(timezone.utc)):
    parser = argparse.ArgumentParser()
    parser.add_argument('--hours', type=float, default=6)
    parser.add_argument('--every', type=float, default=15)
    parser.add_argument('--budget', type=int, default=48)
    args = parser.parse_args(argv)
    from puntersedge_adapter import Client
    import operations.acquire_rq_form as rq
    rq.BRANCH = BRANCH
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    ready = preflight()
    if ready is not True:   # before any paid read: no credits spent when storage would be refused
        print(json.dumps(dict(status='BLOCKED', reason=ready, credits_reserved=0)))
        return
    from operations import metered
    try:        # Astra audit #12: one 48-credit allowance per Brisbane day across every window, retry and handover
        allowance = max(0, DAILY_CAP - metered.spent_today('puntersedge next-to-go price tape'))
    except Exception as error:  # noqa: BLE001 - unknown spend: buy nothing
        print(json.dumps(dict(status='BLOCKED', reason=f'daily spend unknown ({type(error).__name__})', credits_reserved=0)))
        return
    args.budget = min(args.budget, allowance)
    if args.budget < 2:
        print(json.dumps(dict(status='DAILY_CAP_REACHED', credits_reserved=0)))
        return
    client = Client(budget=args.budget)
    metered.estimate('puntersedge next-to-go price tape', int(args.hours * 60 / args.every) + 1, args.budget)
    end = now() + timedelta(hours=args.hours)
    reads = []
    while now() < end and client.reserved + 2 <= args.budget:
        at = now()
        try:
            board = client.get('/v1/racing/next-to-go', dict(num_races=20, categories='horse', country='AU'),
                               command='PRICE_TAPE')
            reads.append(dict(read_at=at.isoformat(), board=board))
        except Exception as error:  # noqa: BLE001 - keep taping
            reads.append(dict(read_at=at.isoformat(), error=type(error).__name__))
        if len(reads) >= 4:
            flush(reads, token)
            reads = []
        sleep(args.every * 60)
    if reads:
        flush(reads, token)
    metered.spent(client, 'puntersedge next-to-go price tape')
    print(json.dumps(dict(credits_reserved=client.reserved)))


def preflight(now=None):
    """True when retention is permitted, the review is current and encryption works; otherwise the reason."""
    from operations import quote_archive
    policy = quote_archive._policy()
    if not policy['permitted'] or not policy['reference'] or not policy['review_expires_at']:
        return 'PuntersEdge retention permission missing'
    expires = datetime.fromisoformat(policy['review_expires_at'].replace('Z', '+00:00'))
    if quote_archive.now_utc(now) >= expires:
        return 'PuntersEdge permission review expired'
    try:
        quote_archive.encrypt(b'monty price tape preflight')
    except Exception as error:  # noqa: BLE001
        return f'encryption unavailable ({type(error).__name__})'
    return True


def flush(reads, token, encrypt=None):
    from operations import quote_archive
    first = reads[0]['read_at']
    day, stamp = first[:10], first[11:16].replace(':', '')
    raw = gzip.compress(json.dumps(reads, separators=(',', ':')).encode(), mtime=0)
    try:
        cipher = (encrypt or quote_archive.encrypt)(raw)
    except Exception as error:  # noqa: BLE001 - fail closed: never store plaintext
        print(json.dumps(dict(status='NOT_STORED', reason=f'encryption unavailable ({type(error).__name__})')))
        return False
    commit({f'price-tape/{day}/{stamp}.json.gz.cms': cipher}, f'Price tape {day} {stamp} (encrypted) [skip ci]', token)
    return True


if __name__ == '__main__':
    main()
