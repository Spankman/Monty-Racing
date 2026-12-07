"""IDEA-028 prospective capture (research/PLACE_01_PREREGISTRATION.md): read-only Betfair snapshots of AU
thoroughbred WIN and PLACE markets at T-300, T-180 and T-60 seconds, including projected BSP (near/far).

Runs only on the owner's home runner: Betfair refuses logins from GitHub-hosted runners. It is read-only
(betfair_exchange.READ_ONLY allows catalogue and book reads only) and never bets. Logged-in data is kept for the
owner's personal use in the private archive, encrypted to the owner certificate (Betfair written reply, 8 Dec 2026).
"""
import gzip
import json
import time
from datetime import datetime, timedelta, timezone

OFFSETS = (300, 180, 60)            # seconds before scheduled start
TOLERANCE = 25                       # a snapshot counts for an offset if taken within +/-25 s of it
POLL = 15


def catalogue(ex, now):
    window = dict(eventTypeIds=['7'], marketCountries=['AU'], marketTypeCodes=['WIN', 'PLACE'],
                  marketStartTime={'from': (now - timedelta(minutes=2)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                   'to': (now + timedelta(minutes=10)).strftime('%Y-%m-%dT%H:%M:%SZ')})
    return ex.call('SportsAPING/v1.0/listMarketCatalogue', dict(
        filter=window, marketProjection=['EVENT', 'MARKET_START_TIME', 'RUNNER_DESCRIPTION', 'MARKET_DESCRIPTION'],
        maxResults=200))


def due(markets, now, taken):
    """(market, offset) pairs whose offset moment is within tolerance and not yet captured."""
    out = []
    for m in markets:
        start = datetime.fromisoformat(m['marketStartTime'].replace('Z', '+00:00'))
        for off in OFFSETS:
            if (m['marketId'], off) not in taken and abs((start - now).total_seconds() - off) <= TOLERANCE:
                out.append((m, off))
    return out


def snapshot(ex, pairs, now):
    ids = sorted({m['marketId'] for m, _ in pairs})
    books = {}
    for i in range(0, len(ids), 10):
        for b in ex.call('SportsAPING/v1.0/listMarketBook', dict(
                marketIds=ids[i:i + 10],
                priceProjection=dict(priceData=['EX_BEST_OFFERS', 'SP_AVAILABLE', 'SP_TRADED']))):
            books[b['marketId']] = b
    rows = []
    for m, off in pairs:
        b = books.get(m['marketId'])
        if not b:
            continue
        desc = m.get('description') or {}
        rows.append(dict(
            taken_at=now.isoformat(), offset=off, market_id=m['marketId'],
            market_type=desc.get('marketType'), places=b.get('numberOfWinners'),
            market_name=m.get('marketName'), venue=(m.get('event') or {}).get('venue'),
            start=m['marketStartTime'], status=b.get('status'), inplay=b.get('inplay'),
            delayed=b.get('isMarketDataDelayed'), last_match=b.get('lastMatchTime'),
            total_matched=b.get('totalMatched'),
            runners=[dict(selection_id=r['selectionId'], status=r.get('status'),
                          near=(r.get('sp') or {}).get('nearPrice'), far=(r.get('sp') or {}).get('farPrice'),
                          back=[(x['price'], x['size']) for x in (r.get('ex') or {}).get('availableToBack', [])[:3]],
                          lay=[(x['price'], x['size']) for x in (r.get('ex') or {}).get('availableToLay', [])[:3]],
                          matched=r.get('totalMatched'))
                     for r in b.get('runners', [])]))
    return rows


def run(ex, store, *, clock=lambda: datetime.now(timezone.utc), sleep=time.sleep, until=None, refresh=120):
    """Poll until `until`; store each batch of snapshots. Returns the number of snapshots taken."""
    taken, markets, fetched, count = set(), [], None, 0
    while until is None or clock() < until:
        now = clock()
        if fetched is None or (now - fetched).total_seconds() >= refresh:
            markets, fetched = catalogue(ex, now), now
        pairs = due(markets, now, taken)
        if pairs:
            rows = snapshot(ex, pairs, now)
            store(rows)
            taken |= {(r['market_id'], r['offset']) for r in rows}
            count += len(rows)
        sleep(POLL)
    return count


def encrypted_store(sink, day_fn=lambda: datetime.now(timezone.utc).date().isoformat()):
    """Append-only: one encrypted file per batch in the private archive (branch place-capture)."""
    from operations.quote_archive import encrypt

    def store(rows):
        if not rows:
            return
        raw = gzip.compress(json.dumps(rows, separators=(',', ':')).encode(), mtime=0)
        stamp = rows[0]['taken_at'][11:19].replace(':', '')
        sink.commit({f'place-capture/{day_fn()}/{stamp}.json.gz.cms': encrypt(raw)},
                    message='IDEA-028 place capture (encrypted, read-only) [skip ci]')
    return store


def main():
    import os
    from operations.betfair_exchange import Exchange
    from operations.private_delivery import Sink
    ex = Exchange(os.environ['BETFAIR_APP_KEY'], os.environ['BETFAIR_USERNAME'], os.environ['BETFAIR_PASSWORD'])
    end = datetime.now(timezone.utc) + timedelta(hours=float(os.environ.get('CAPTURE_HOURS', '5.5')))
    print(json.dumps(dict(stage='place_capture', snapshots=run(ex, encrypted_store(Sink(branch='place-capture')), until=end))))


if __name__ == '__main__':
    main()
