"""Nightly results scorecard for Monty's delivered selections (private).

Results: PuntersEdge /v1/racing/results (2 credits per call, up to 50 races):
placings, fixed win prices, SP and official exotic dividends. Selections:
every receipt under runs/<date>/ in the private archive (overlay picks in
daily_best_bet_tracking / daily_roughie_tracking, unchanged-baseline picks in
baseline_selection_tracking).

All returns are HYPOTHETICAL $1 level stakes for research; no wager is
implied and no result is invented: unsettled races stay UNSETTLED.
  WIN              fixed win price if the horse won (SP if no fixed price)
  QUINELLA BOXED   QN dividend if the first two are among the selections
  TRIFECTA BOXED   TF dividend if the first three are among the selections
  FIRST FOUR BOXED FF dividend if the first four are among the selections
Box cost is the number of $1 combinations.
"""
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import rq_form

EXOTIC = {'QUINELLA': ('QN', 2, False), 'TRIFECTA': ('TF', 3, True), 'FIRST FOUR': ('FF', 4, True),
          'FIRST 4': ('FF', 4, True)}


def race_key(meeting, race):
    return rq_form.fold(str(meeting)), str(int(race))


def index_results(results):
    out = {}
    for race in results:
        if race.get('status') != 'final' or race.get('country') != 'AU':
            continue
        out[race_key(race.get('venue_canonical') or race.get('venue'), race['race_number'])] = race
    return out


def placings(race):
    return {int(p['number']): int(p['position']) for p in race.get('placings') or [] if p.get('position')}


def win_price(race, number):
    for d in (race.get('dividends') or {}).get('straight') or []:
        if d.get('market') == 'WIN' and d.get('product') == 'FIXED' and int(d.get('number', 0)) == number:
            return float(d['amount'])
    for p in race.get('placings') or []:
        if int(p.get('number', 0)) == number:
            return float(p.get('win_price') or p.get('sp') or 0) or None
    return None


def settle_bet(race, kind, numbers):
    """Return (outcome, stake, hypothetical return) for one $1-per-combination bet."""
    if race is None:
        return 'UNSETTLED', 0.0, 0.0
    place = placings(race)
    winner = [n for n, p in place.items() if p == 1]
    if kind == 'WIN':
        n = numbers[0]
        won = n in winner
        price = win_price(race, n) if won else 0.0
        return ('WIN' if won else 'LOSE'), 1.0, (price or 0.0)
    code, legs, ordered = next((v for k, v in EXOTIC.items() if k in kind), (None, None, None))
    if not code:
        return 'UNSUPPORTED', 0.0, 0.0
    k = len(numbers)
    stake = math.perm(k, legs) if ordered else math.comb(k, legs)
    top = {n for n, p in place.items() if p <= legs}
    hit = len(top) >= legs and top <= set(numbers)
    dividend = next((float(d['amount']) for d in (race.get('dividends') or {}).get('exotics') or []
                     if d.get('code') == code), None)
    if hit and dividend is None:
        return 'HIT_NO_DIVIDEND', float(stake), 0.0
    return ('HIT' if hit else 'MISS'), float(stake), (dividend if hit else 0.0)


def selections(receipt):
    """Yield (source, kind, row) for overlay and baseline picks in one receipt."""
    for source, block in (('overlay', dict(best=receipt.get('daily_best_bet_tracking') or {},
                                           roughie=receipt.get('daily_roughie_tracking') or {})),
                          ('baseline', dict(best={v: x.get('daily_best_bets', []) for v, x in
                                                  (receipt.get('baseline_selection_tracking') or {}).items()},
                                            roughie={v: x.get('daily_ruffies', []) for v, x in
                                                     (receipt.get('baseline_selection_tracking') or {}).items()}))):
        for kind, by_version in block.items():
            for version in MODELS:
                for row in by_version.get(version, []) if isinstance(by_version, dict) else []:
                    yield version, source, kind, row


MODELS = ('V6', 'V7')


def favourites(forecast):
    """Market favourite (lowest odds) per race from a run's forecast, for the benchmark."""
    out = {}
    for race in (forecast or {}).get('races') or []:
        prices = [(float(r['odds']), int(r['number'])) for r in
                  ((race.get('market_integrity') or {}).get('market_only_baseline') or []) if r.get('odds')]
        if prices:
            out.setdefault(race_key(race['meeting'], race['race']), min(prices)[1])
    return out


def score(receipts, results, forecasts=None):
    """receipts: [(run, receipt)]; forecasts: optional {run: forecast} for the favourite benchmark."""
    races = index_results(results)
    favs = {}
    for run in sorted(forecasts or {}):
        for key, number in favourites(forecasts[run]).items():
            favs.setdefault(key, number)
    rows, seen = [], set()
    for run, receipt in receipts:
        for model, source, kind, pick in selections(receipt):
            key = race_key(pick['meeting'], pick['race'])
            if kind == 'best':
                bet = str(pick.get('assessment_type') or 'WIN').upper()
                numbers = [int(s['number']) for s in pick.get('selections') or []] or [int(pick['primary_number'])]
                if 'BOX' not in bet:
                    bet, numbers = 'WIN', [int(pick.get('primary_number') or numbers[0])]
            else:
                bet, numbers = 'WIN', [int(pick['number'])]
            # The same pick on several slips in a day counts once.
            ident = (model, source, kind, key, bet, tuple(numbers))
            if ident in seen:
                continue
            seen.add(ident)
            qualification = pick.get('qualification') or pick.get('label', '')
            outcome, stake, ret = settle_bet(races.get(key), bet, numbers)
            rows.append(dict(run=run, model=model, source=source, kind=kind, meeting=pick['meeting'],
                             race=str(pick['race']), bet=bet, numbers=numbers, qualification=qualification,
                             odds=pick.get('odds'), outcome=outcome, stake=stake, hypothetical_return=round(ret, 2)))
            # Market benchmark: $1 win on the favourite in the same race, once per model/type/race.
            bench = (model, 'benchmark', kind, key)
            if key in favs and bench not in seen:
                seen.add(bench)
                outcome, stake, ret = settle_bet(races.get(key), 'WIN', [favs[key]])
                rows.append(dict(run=run, model=model, source='market_favourite', kind=kind, meeting=pick['meeting'],
                                 race=str(pick['race']), bet='WIN', numbers=[favs[key]], qualification=qualification,
                                 odds=None, outcome=outcome, stake=stake, hypothetical_return=round(ret, 2)))
    groups = defaultdict(lambda: dict(bets=0, settled=0, unsettled=0, hits=0, stake=0.0, returned=0.0))
    for r in rows:
        tag = 'RELAXED' if 'RELAX' in str(r['qualification']).upper() else 'STANDARD'
        for key in ((r['model'], r['source'], r['kind'], r['bet'], tag), (r['model'], r['source'], r['kind'], 'ALL', 'ALL')):
            g = groups[' | '.join(key)]
            g['bets'] += 1
            g['unsettled'] += r['outcome'] in ('UNSETTLED', 'UNSUPPORTED')
            if r['outcome'] in ('WIN', 'LOSE', 'HIT', 'MISS', 'HIT_NO_DIVIDEND'):
                g['settled'] += 1; g['stake'] += r['stake']; g['returned'] += r['hypothetical_return']
                g['hits'] += r['outcome'] in ('WIN', 'HIT', 'HIT_NO_DIVIDEND')
    for g in groups.values():
        g['strike_rate'] = round(g['hits'] / g['settled'], 3) if g['settled'] else None
        g['hypothetical_roi'] = round((g['returned'] - g['stake']) / g['stake'], 3) if g['stake'] else None
        g['stake'] = round(g['stake'], 2); g['returned'] = round(g['returned'], 2)
    return rows, dict(sorted(groups.items()))


def markdown(day, rows, groups, races_settled):
    lines = [f'# Monty scorecard {day}', '',
             f'Results: {races_settled} final AU races (PuntersEdge). Returns are hypothetical $1 level stakes, not wagers.', '',
             'Group = model | source (overlay = with Provisional Intelligence, baseline = unchanged, market_favourite = benchmark) | type | bet | qualification', '',
             '| Group | Bets | Settled | Unsettled | Hits | Strike | Stake | Return | Net | ROI |', '|---|---|---|---|---|---|---|---|---|---|']
    for name, g in groups.items():
        lines.append(f"| {name} | {g['bets']} | {g['settled']} | {g['unsettled']} | {g['hits']} | {g['strike_rate']} | "
                     f"{g['stake']} | {g['returned']} | {round(g['returned'] - g['stake'], 2)} | {g['hypothetical_roi']} |")
    lines += ['', '| Model | Source | Type | Race | Bet | Picks | Outcome | Return |', '|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f"| {r['model']} | {r['source']} | {r['kind']} | {r['meeting']} R{r['race']} | {r['bet']} | "
                     f"{','.join(map(str, r['numbers']))} | {r['outcome']} | {r['hypothetical_return']} |")
    return '\n'.join(lines) + '\n'


def fetch_results(day):
    from puntersedge_adapter import Client
    client = Client(budget=8)
    races, keys = [], set()
    for page in range(4):  # 50 races per call; busy days (Saturdays) need more than one page
        batch = client.get('/v1/racing/results', dict(date=str(day), categories='horse', country='AU',
                                                       limit=50, offset=50 * page))
        batch = batch if isinstance(batch, list) else []
        new = [r for r in batch if (r.get('venue'), r.get('race_number')) not in keys]
        keys.update((r.get('venue'), r.get('race_number')) for r in new)
        races += new
        if len(batch) < 50 or not new:  # last page, or the provider ignored offset
            return races, len(batch) >= 50 and not new
    return races, True


def main(argv=None):
    """Settle each of the last 7 days that has receipts but no scorecard."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', help='checkout of the private results branch')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--rescore', action='append', default=[], help='date to settle again (replaces its scorecard)')
    args = parser.parse_args(argv)
    from operations.private_delivery import Sink
    root = Path(args.archive)
    today = datetime.now(timezone(timedelta(hours=10))).date()
    sink, done = Sink(), []
    days = [today - timedelta(days=back) for back in range(1, args.days + 1)]
    # An explicitly requested date (e.g. tonight, before every race has run) is settled too.
    days += [d for d in (date.fromisoformat(x) for x in args.rescore) if d not in days]
    for day in days:
        runs = sorted((root / 'runs' / str(day)).glob('*/receipt.json'))
        if not runs or ((root / 'scorecards' / f'{day}.json').exists() and str(day) not in args.rescore):
            continue
        receipts = [(p.parent.name, json.loads(p.read_text())) for p in runs]
        forecasts = {p.parent.name: json.loads((p.parent / 'forecast.json').read_text())
                     for p in runs if (p.parent / 'forecast.json').exists()}
        results, truncated = fetch_results(day)
        rows, groups = score(receipts, results, forecasts)
        payload = dict(schema='monty.scorecard.v1', date=str(day), results_races=len(results),
                       results_truncated=truncated, hypothetical=True, groups=groups, rows=rows,
                       created_at=datetime.now(timezone.utc).isoformat())
        sink.commit({f'scorecards/{day}.json': json.dumps(payload, indent=1).encode(),
                     f'scorecards/{day}.md': markdown(day, rows, groups, len(index_results(results))).encode()},
                    message=f'Monty scorecard {day} [skip ci]')
        done.append(str(day))
        print(json.dumps(dict(date=str(day), picks=len(rows), races=len(results))))
    print(json.dumps(dict(scored=done)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
