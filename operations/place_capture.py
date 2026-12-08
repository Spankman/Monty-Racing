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

CHUNK = 5
TRANSIENT = (TimeoutError, OSError, ValueError)   # URLError/HTTP errors are OSErrors; bad JSON is ValueError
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
    # 8 Dec first live run: one 10-market request timed out mid-read and stopped the whole capture.
    # Smaller requests (weight 15 x 5 = 75 of Betfair's 200), one retry, and a failed chunk is skipped.
    # SP_TRADED is kept so projected near/far BSP is always returned.
    for i in range(0, len(ids), CHUNK):
        for attempt in (1, 2):
            try:
                for b in ex.call('SportsAPING/v1.0/listMarketBook', dict(
                        marketIds=ids[i:i + CHUNK],
                        priceProjection=dict(priceData=['EX_BEST_OFFERS', 'SP_AVAILABLE', 'SP_TRADED']))):
                    books[b['marketId']] = b
                break
            except TRANSIENT as exc:
                print(json.dumps(dict(stage='place_capture_retry', attempt=attempt, error=type(exc).__name__)))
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
            try:
                markets, fetched = catalogue(ex, now), now
            except TRANSIENT as exc:      # keep the previous catalogue; try again next poll
                print(json.dumps(dict(stage='place_capture_catalogue_retry', error=type(exc).__name__)))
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


def local_store(directory, day_fn=lambda: datetime.now(timezone.utc).date().isoformat()):
    """Home runner (Windows, no openssl/gh): gzip batches into a work folder. The workflow uploads them as a
    short-lived private artifact; a hosted job encrypts them to the owner certificate, commits them to the
    private archive and the plaintext is deleted (see seal())."""
    from pathlib import Path

    def store(rows):
        if not rows:
            return
        stamp = rows[0]['taken_at'][11:19].replace(':', '')
        out = Path(directory) / day_fn()
        out.mkdir(parents=True, exist_ok=True)
        (out / f'{stamp}.json.gz').write_bytes(gzip.compress(json.dumps(rows, separators=(',', ':')).encode(), mtime=0))
    return store


def seal(directory, sink, encrypt=None):
    """Encrypt every captured batch to the owner certificate and commit in one private-archive commit."""
    from pathlib import Path
    if encrypt is None:
        from operations.quote_archive import encrypt
    files = {f'place-capture/{p.parent.name}/{p.name}.cms': encrypt(p.read_bytes())
             for p in sorted(Path(directory).glob('*/*.json.gz'))}
    if files:
        sink.commit(files, message=f'IDEA-028 place capture: {len(files)} encrypted batches (read-only) [skip ci]')
    return len(files)


def main():
    import os
    import sys
    if sys.argv[1:2] == ['seal']:
        from operations.private_delivery import Sink
        print(json.dumps(dict(stage='place_capture_seal', batches=seal(sys.argv[2], Sink(branch='place-capture')))))
        return
    from operations.betfair_exchange import Exchange
    ex = Exchange(os.environ['BETFAIR_APP_KEY'], os.environ['BETFAIR_USERNAME'], os.environ['BETFAIR_PASSWORD'])
    end = datetime.now(timezone.utc) + timedelta(hours=float(os.environ.get('CAPTURE_HOURS', '5.5')))
    if os.environ.get('CAPTURE_DIR'):
        store = local_store(os.environ['CAPTURE_DIR'])
    else:
        from operations.private_delivery import Sink
        store = encrypted_store(Sink(branch='place-capture'))
    print(json.dumps(dict(stage='place_capture', snapshots=run(ex, store, until=end))))


if __name__ == '__main__':
    main()
