"""Horse-history V6 inputs from the official Betfair ANZ monthly files.

V6's "observed history" is earlier retained Australian Betfair races
(monty_v6/FEATURES.md), with the market probability taken from
BEST_AVAIL_BACK_AT_SCHEDULED_OFF normalised within the race
(betfair_history.convert). This module rebuilds that history from the
free monthly files in the private archive and computes, for today's runners,
the frozen formulas (history_features.statistics / residual):

  observed_starts_log, observed_win_rate, observed_market_residual,
  year_starts_log, year_win_rate, year_market_residual,
  last3_win_rate, last5_win_rate, last3_market_residual, last5_market_residual,
  track_win_residual, distance_win_residual, track_distance_residual

and, where PuntersEdge form (going and rider per run, from mid-2025) or the RQ
guide (going per start) supplied the horse's recent runs, the Betfair-matched
records:

  going_win_residual (runs on today's going category), horse_jockey_residual
  (runs with today's rider). Runs are matched to Betfair by date and track.

Identity: folded horse name (rq_form.fold). Betfair's monthly SELECTION_ID is
not stable per horse, so V6 training effectively saw shorter histories than a
name-keyed lookup gives; values here describe the horse's true retained
Betfair record. Names seen in two races on the same day are ambiguous and
skipped, and after any gap over two years only the later record is used (names
can be re-registered). History ends at the last published month (the files are monthly).

Precedence: never overwrites an input already set (RQ, then PuntersEdge form
come first). A horse with no Betfair record gets values only when PuntersEdge
form confirms it has no prior runs (a debutant), so a name mismatch is never
mistaken for an empty history. Opt-in: MONTY_BETFAIR_HISTORY=on (all) or
'context' (going and horse/jockey records only), and
MONTY_BETFAIR_HISTORY_PATH=<history_events.csv.gz>. Never raises.
"""
import csv
import gzip
import io
import math
import os
from collections import defaultdict
from datetime import date

import race_day  # noqa: F401  (puts the frozen monty package on the path)
import rq_form
from history_features import residual, statistics

FEATURES = ('observed_starts_log', 'observed_win_rate', 'observed_market_residual', 'year_starts_log',
            'year_win_rate', 'year_market_residual', 'last3_win_rate', 'last5_win_rate', 'last3_market_residual',
            'last5_market_residual', 'track_win_residual', 'distance_win_residual', 'track_distance_residual')
CONTEXT = ('going_win_residual', 'horse_jockey_residual')
GOINGS = ('good', 'soft', 'heavy', 'firm', 'synthetic')
HEADER = ['horse', 'ordinal', 'track', 'band', 'y', 'mp']
REUSE_GAP_DAYS = 730


ALIASES = {'randwickkensington': 'randwick'}  # Betfair files label Kensington meetings "Randwick"


def track_key(name):
    key = ''.join(ch for ch in str(name).lower() if ch.isalnum())
    return ALIASES.get(key, key)


def band(distance_m):
    return int(distance_m) // 400 if distance_m and math.isfinite(distance_m) else -1


def build_store(frames):
    """frames: betfair_history.convert outputs. Returns gzip CSV bytes of retained runner events."""
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(HEADER)
    rows = []
    for d in frames:
        for r in d.itertuples():
            rows.append((rq_form.fold(r.SELECTION_NAME), date.fromisoformat(r.date).toordinal(), track_key(r.TRACK),
                         band(float(r.DISTANCE)), int(r.y), round(float(r.market_probability), 5)))
    rows.sort()
    w.writerows(rows)
    return gzip.compress(out.getvalue().encode(), mtime=0)


def load_store(raw):
    """{horse: [(ordinal, track, band, y, mp)]} from build_store bytes; ambiguous names removed."""
    events, ambiguous = defaultdict(list), set()
    reader = csv.reader(io.StringIO(gzip.decompress(raw).decode()))
    if next(reader) != HEADER:
        raise ValueError('Unexpected Betfair history store header')
    for horse, ordinal, track, b, y, mp in reader:
        e = events[horse]
        o = int(ordinal)
        if e and e[-1][0] == o:
            ambiguous.add(horse)
        e.append((o, track, int(b), int(y), float(mp)))
    for horse in ambiguous:
        events.pop(horse, None)
    for horse, e in events.items():
        # Names can be re-registered years later: keep only the record after any gap over two years.
        cut = max((i for i in range(1, len(e)) if e[i][0] - e[i - 1][0] > REUSE_GAP_DAYS), default=0)
        if cut:
            events[horse] = e[cut:]
    return events


def features(day, history, track, distance_m):
    """Frozen V6 formulas over a horse's retained events strictly before day."""
    ordinal = (day if isinstance(day, date) else date.fromisoformat(str(day))).toordinal()
    h = [(o, y, mp) for o, _, _, y, mp in history if o < ordinal]
    n, wr, res = statistics(h, ordinal)
    n365, w365, res365 = statistics(h, ordinal, 365)
    r3, r5 = h[-3:], h[-5:]
    b = band(distance_m)
    tk = track_key(track)
    on_track = [(o, y, mp) for o, t, _, y, mp in history if o < ordinal and t == tk]
    at_dist = [(o, y, mp) for o, _, bb, y, mp in history if o < ordinal and bb == b and b >= 0]
    both = [(o, y, mp) for o, t, bb, y, mp in history if o < ordinal and t == tk and bb == b and b >= 0]
    return dict(observed_starts_log=math.log1p(n), observed_win_rate=wr, observed_market_residual=res,
                year_starts_log=math.log1p(n365), year_win_rate=w365, year_market_residual=res365,
                last3_win_rate=(sum(e[1] for e in r3) + .3) / (len(r3) + 3),
                last5_win_rate=(sum(e[1] for e in r5) + .5) / (len(r5) + 5),
                last3_market_residual=sum(e[1] - e[2] for e in r3) / (len(r3) + 3),
                last5_market_residual=sum(e[1] - e[2] for e in r5) / (len(r5) + 5),
                track_win_residual=residual(on_track, ordinal, 3650, 3),
                distance_win_residual=residual(at_dist, ordinal, 3650, 3),
                track_distance_residual=residual(both, ordinal, 3650, 3))


def context_features(day, history, recent, going_today, jockey_today):
    """going_win_residual / horse_jockey_residual over PE-listed runs matched to Betfair events (frozen formulas)."""
    from monty.normalization import condition
    from operations.pe_form_enrichment import person
    ordinal = (day if isinstance(day, date) else date.fromisoformat(str(day))).toordinal()
    # A horse runs at most once a day: match on date (RQ guides abbreviate venues).
    by_day = {o: (y, mp) for o, t, _, y, mp in history if o < ordinal}
    going, rider, out = [], [], {}
    named = any(j for _, _, _, j in recent)
    for run_date, venue, cond, jockey in recent:
        o = date.fromisoformat(run_date).toordinal()
        hit = by_day.get(o)
        if o >= ordinal or hit is None:
            continue
        event = (o, hit[0], hit[1])
        if going_today and condition(cond) == going_today:
            going.append(event)
        if jockey_today and person(jockey) == jockey_today:
            rider.append(event)
    if going_today:
        out['going_win_residual'] = residual(sorted(going), ordinal, 3650, 3)
    if jockey_today and named:
        out['horse_jockey_residual'] = residual(sorted(rider), ordinal, 3650, 3)
    return out


def enrich(snapshot, day, *, store=None, debutants=()):
    """Fill missing horse-history inputs in snapshot['runners'] rows. debutants: folded names PE confirms unraced."""
    audit = dict(status='DISABLED', features_added=0, runners_matched=0, runners_debut=0, runners_unmatched=0)
    mode = os.environ.get('MONTY_BETFAIR_HISTORY', '').lower()
    if mode not in ('on', 'context') and store is None:
        return audit
    # 'context': owner decision 4 Dec 2026 after the 2026 out-of-sample test (research/refit_full_history.py):
    # the 13 horse-history inputs did not help frozen V6 against the market, so only the going and
    # horse/jockey records are filled.
    wanted = CONTEXT if mode == 'context' else FEATURES + CONTEXT
    audit['mode'] = mode or 'on'
    try:
        if store is None:
            with open(os.environ['MONTY_BETFAIR_HISTORY_PATH'], 'rb') as handle:
                store = load_store(handle.read())
        audit['horses_in_store'] = len(store)
        debut = set(debutants)
        for row in snapshot.get('runners', []):
            horse = rq_form.fold(row.get('horse', ''))
            history = store.get(horse)
            if history is None:
                if horse in debut or row.get('_pe_runs_held') == 0:
                    history = []
                    audit['runners_debut'] += 1
                else:
                    audit['runners_unmatched'] += 1
                    continue
            else:
                audit['runners_matched'] += 1
            distance = row['distance_km'] * 1000 if isinstance(row.get('distance_km'), (int, float)) else None
            values = features(day, history, row.get('meeting', ''), distance)
            recent = row.get('_recent_runs', row.get('_pe_recent'))
            if recent is not None:
                from operations.pe_form_enrichment import person
                going = next((g for g in GOINGS if row.get('going_' + g) == 1.0), None)
                rider = row.get('_pe_jockey') or row.get('_jockey')
                values.update(context_features(day, history, recent, going, person(rider)))
            for name in wanted:
                if name not in values:
                    continue
                current = row.get(name)
                if isinstance(current, (int, float)) and math.isfinite(current):
                    continue
                row[name] = values[name]
                audit['features_added'] += 1
        audit['status'] = 'ENRICHED'
    except Exception as error:  # Never block selections.
        audit.update(status='BETFAIR_HISTORY_UNAVAILABLE', reason=type(error).__name__)
    return audit


STORE_PATH = 'betfair/history_events.csv.gz'


def main(argv=None):
    """Build the store from a folder of monthly files.

    python -m operations.betfair_history_enrichment SRC_DIR OUT.csv.gz        (local file)
    python -m operations.betfair_history_enrichment SRC_DIR --publish         (private archive, betfair-research)
    """
    import json
    import sys
    from pathlib import Path
    import pandas as pd
    from betfair_history import convert
    src, out = (argv or sys.argv[1:])[:2]
    frames = [convert(pd.read_csv(p, dtype=str, keep_default_na=False))[0] for p in sorted(Path(src).glob('*.csv*'))]
    raw = build_store(frames)
    info = dict(months=len(frames), runners=sum(len(f) for f in frames), bytes=len(raw),
                last_date=max(f.date.max() for f in frames if len(f)))
    if out == '--publish':
        from operations.acquire_betfair_monthly import commit_branch
        commit_branch({STORE_PATH: raw, 'betfair/history_events.json': json.dumps(info, indent=1).encode()},
                      'Betfair history store for V6 inputs [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
    else:
        Path(out).write_bytes(raw)
    print(json.dumps(info))


if __name__ == '__main__':
    main()
