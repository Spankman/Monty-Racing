"""Private per-bookmaker quote archive from operational captures (owner approval 6 Dec 2026).

Monty's PuntersEdge board already carries every bookmaker's win quote; until now only the named book's
price survived into the forecast. This keeps a compact summary of every book's quotes for each race on
the board -- private archive only (`quotes/<day>/<run>.json.gz`), no extra provider calls -- so IDEA-011
(independent bookmaker consensus) and IDEA-012 (bet timing) have data for every live capture.
Licensed data: never written to the public repository or issue replies. Never raises into delivery.
"""
import gzip
import json

FIELDS = ('win_price', 'place_price', 'age_seconds', 'stale', 'refresh_tier', 'last_update')


def summarize(snapshot):
    races = []
    for race in (snapshot or {}).get('board') or []:
        if not isinstance(race, dict):
            continue
        runners = []
        for r in race.get('runners') or []:
            books = {b['key']: {k: b.get(k) for k in FIELDS if b.get(k) is not None}
                     for b in r.get('bookmakers') or [] if isinstance(b, dict) and b.get('key')}
            runners.append(dict(number=r.get('number'), name=r.get('name'), books=books))
        races.append(dict(race_id=race.get('race_id'), meeting=race.get('venue'), race=race.get('race_number'),
                          start_time=race.get('start_time'), refresh_tier=race.get('refresh_tier'),
                          market_closed_at=race.get('market_closed_at'), scratchings=race.get('scratchings'),
                          track_condition=race.get('track_condition'),
                          track_condition_changed_at=race.get('track_condition_changed_at'), runners=runners))
    return dict(schema='monty.quote-archive.v1', read_at=(snapshot or {}).get('read_at'), races=races)


def store(day, run_id, *, snapshot=None, sink=None):
    try:
        if snapshot is None:
            import puntersedge_adapter
            snapshot = puntersedge_adapter.LAST_BOARD
        if not snapshot or not snapshot.get('board'):
            return dict(status='NO_BOARD')
        summary = summarize(snapshot)
        raw = gzip.compress(json.dumps(summary, separators=(',', ':')).encode())
        if sink is None:
            from operations.private_delivery import Sink
            sink = Sink()
        path = f'quotes/{day}/{run_id}.json.gz'
        sink.commit({path: raw}, message='Monty quote archive [skip ci]')
        return dict(status='STORED', races=len(summary['races']), bytes=len(raw))
    except Exception as error:
        return dict(status='QUOTE_ARCHIVE_UNAVAILABLE', reason=type(error).__name__)
