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
Officially abandoned races and scratched selections are VOID (refunded, no stake);
boxed combinations containing a scratched runner are refunded. A WIN dead heat for
first returns the dividend divided by the number of dead-heaters.
"""
import json
import hashlib
import itertools
import math
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import rq_form
from operations.race_publications import individual_picks
from operations.selection_register import register, timestamp as publication_clock

EXOTIC = {'QUINELLA': ('QN', 2, False), 'TRIFECTA': ('TF', 3, True), 'FIRST FOUR': ('FF', 4, True),
          'FIRST 4': ('FF', 4, True)}


def race_key(meeting, race):
    return rq_form.fold(str(meeting)), str(int(race))


def index_results(results):
    out, conflicts = {}, set()
    for race in results:
        if race.get('status') not in ('final', 'abandoned') or race.get('country') != 'AU':
            continue
        key = race_key(race.get('venue_canonical') or race.get('venue'), race['race_number'])
        if key in out and race != out[key]:
            conflicts.add(key)
        out[key] = race
    return {key: race for key, race in out.items() if key not in conflicts}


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
    if race.get('status') == 'abandoned':
        return 'VOID', 0.0, 0.0  # Official abandonment: every bet is refunded.
    place = placings(race)
    scratched = {int(n) for n in race.get('scratched') or []}
    # Started but did not finish (fell, lost rider, pulled up): ran and unplaced, so a loss.
    unplaced = {int(n) for n in race.get('non_finishers') or []}
    winner = [n for n, p in place.items() if p == 1]
    if kind == 'WIN':
        n = numbers[0]
        if n in scratched:
            return 'VOID', 0.0, 0.0  # Late scratching: refunded (deductions are not modelled).
        if not winner or (n not in place and n not in unplaced):
            return 'UNSETTLED', 0.0, 0.0
        won = n in winner
        price = win_price(race, n) if won else 0.0
        if won and not (price and math.isfinite(price) and price > 1):
            return 'UNSETTLED', 0.0, 0.0
        # Dead heat for first: the dividend is divided by the number of dead-heaters.
        return ('WIN' if won else 'LOSE'), 1.0, ((price or 0.0) / len(winner))
    code, legs, ordered = next((v for k, v in EXOTIC.items() if k in kind), (None, None, None))
    if not code:
        return 'UNSUPPORTED', 0.0, 0.0
    # Boxed combinations containing a scratched runner are refunded.
    numbers = [n for n in numbers if n not in scratched]
    if len(numbers) < legs:
        return 'VOID', 0.0, 0.0
    if len(winner) != 1 or any(n not in place and n not in unplaced for n in numbers):
        return 'UNSETTLED', 0.0, 0.0
    k = len(numbers)
    stake = math.perm(k, legs) if ordered else math.comb(k, legs)
    top = {n for n, p in place.items() if p <= legs}
    if len(top) != legs or {place[n] for n in top} != set(range(1, legs + 1)):
        return 'UNSETTLED', 0.0, 0.0
    hit = top <= set(numbers)
    dividends = {float(d['amount']) for d in (race.get('dividends') or {}).get('exotics') or []
                 if d.get('code') == code and d.get('amount') is not None}
    dividend = next(iter(dividends)) if len(dividends) == 1 else None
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
# Bump when scoring rules change: a cached late run then re-settles each day once from its
# unchanged official snapshot. v2 adds owner-requested individual race selections.
SCORER_VERSION = 'monty.scorer.v3'


def attribute_legacy(card, archive):
    """Add engine attribution only for an exact unique archived selection match."""
    day = date.fromisoformat(card['date']).isoformat()
    by_run = {}
    for row in card['rows']:
        if row.get('model') or row.get('source') not in ('overlay', 'baseline'):
            continue
        run = row['run']
        if not isinstance(run, str) or not run or not all(c.isascii() and (c.isalnum() or c in '_-') for c in run):
            continue
        if run not in by_run:
            path = archive / 'runs' / day / run / 'receipt.json'
            receipt = json.loads(path.read_text()) if path.is_file() else {}
            valid = (receipt.get('date') == day and receipt.get('run_id') == run
                     and receipt.get('schema') == 'monty.private-delivery-receipt.v1')
            by_run[run] = list(selections(receipt)) if valid else []
        models = set()
        for model, source, kind, pick in by_run[run]:
            if (source, kind, race_key(pick['meeting'], pick['race'])) != (
                    row['source'], row['kind'], race_key(row['meeting'], row['race'])):
                continue
            if row['bet'] == 'WIN':
                numbers = [pick.get('number') if kind == 'roughie' else pick.get('primary_number')]
            elif row['bet'] == pick.get('assessment_type'):
                numbers = [leg['number'] for leg in pick.get('selections', [])]
            else:
                continue
            if (sorted(map(str, numbers)) == sorted(map(str, row['numbers']))
                    and (row.get('odds') is None or row.get('odds') == pick.get('odds'))):
                models.add(model)
        if len(models) == 1:
            row['model'] = models.pop()
            row['engine_attribution'] = 'UNIQUE_ARCHIVE_RECEIPT_MATCH'


def favourites(forecast):
    """Market favourite (lowest odds) per race from a run's forecast, for the benchmark."""
    out = {}
    for race in (forecast or {}).get('races') or []:
        prices = [(float(r['odds']), int(r['number'])) for r in
                  ((race.get('market_integrity') or {}).get('market_only_baseline') or []) if r.get('odds')]
        if prices:
            out.setdefault(race_key(race['meeting'], race['race']), min(prices)[1])
    return out


def score(receipts, results, forecasts=None, individual=None, *, ledger=None):
    """receipts: [(run, receipt)]; forecasts: optional {run: forecast} for the favourite benchmark;
    individual: [(run, model, kind, pick)] owner-requested single-race publications."""
    races = index_results(results)
    favs, starts = {}, {}
    for run in sorted(forecasts or {}):
        for key, number in favourites(forecasts[run]).items():
            favs.setdefault(key, number)
        for race in (forecasts[run] or {}).get('races') or []:
            if race.get('scheduled_start'):
                starts.setdefault(race_key(race['meeting'], race['race']), race['scheduled_start'])
    rows, seen = [], set()
    daily = ((run, model, source, kind, pick) for run, receipt in receipts
             for model, source, kind, pick in selections(receipt))
    origins = {run: receipt.get('publication_origin') for run, receipt in receipts}
    def request_source(run):
        origin = origins.get(run)
        if origin == 'owner_request' or (origin is None and (ledger is None or
                re.fullmatch(r'[0-9]+-[0-9]+-[0-9]+', run))):
            return 'individual'
        return origin or 'historical_origin_unverified'

    requested = ((run, model, request_source(run), kind, pick)
                 for run, model, kind, pick in individual or [])
    candidates = []
    for run, model, source, kind, pick in itertools.chain(daily, requested):
        key = race_key(pick['meeting'], pick['race'])
        if kind == 'best':
            bet = str(pick.get('assessment_type') or 'WIN').upper()
            numbers = [int(s['number']) for s in pick.get('selections') or []] or [int(pick['primary_number'])]
            if 'BOX' not in bet:
                bet, numbers = 'WIN', [int(pick.get('primary_number') or numbers[0])]
        else:
            bet, numbers = 'WIN', [int(pick['number'])]
        candidates.append((run, model, source, kind, pick, bet, numbers))
    if ledger is not None:
        tracked = [(run, model, source, kind, pick, bet, legs)
                   for run, model, source, kind, pick, bet, legs in candidates if source != 'baseline']
        receipt_index = dict(receipts)

        def clock(run):
            receipt, forecast = receipt_index.get(run, {}), (forecasts or {}).get(run, {})
            for value, basis in ((receipt.get('rendered_at'), 'receipt_render_clock'),
                                 (forecast.get('generated_at'), 'legacy_forecast_clock')):
                if (stamp := publication_clock(value)) is not None:
                    return stamp, basis
            return None, None

        ledger.update(register(ledger['date'], tracked, clock, race_key, ledger))
        candidates = [candidate for candidate in candidates if candidate[2] == 'baseline']
        ids = {}
        for entry in ledger['entries'].values():
            original = entry['original']
            run, model, scope, kind = (original[k] for k in ('run', 'engine', 'scope', 'kind'))
            pick, bet, legs = (original[k] for k in ('selection', 'bet', 'legs'))
            candidates.append((run, model, scope, kind, pick, bet, legs))
            ids[(run, model, scope, kind, race_key(pick['meeting'], pick['race']))] = original['selection_id']
    else:
        ids = {}
    for run, model, source, kind, pick, bet, numbers in candidates:
        key = race_key(pick['meeting'], pick['race'])
        # The same pick on several slips in a day counts once.
        ident = (model, source, kind, key, bet, tuple(sorted(numbers)))
        if ident in seen:
            continue
        seen.add(ident)
        qualification = pick.get('qualification') or pick.get('label', '')
        outcome, stake, ret = settle_bet(races.get(key), bet, numbers)
        rows.append(dict(run=run, model=model, source=source, kind=kind, meeting=pick['meeting'],
                         race=str(pick['race']), bet=bet, numbers=numbers, qualification=qualification,
                         odds=pick.get('odds'), outcome=outcome, stake=stake, hypothetical_return=round(ret, 2),
                         scheduled_start=starts.get(key),
                         selection_id=ids.get((run, model, source, kind, key))))
        # Market benchmark: $1 win on the favourite in the same race, once per model/type/race.
        bench = (model, 'benchmark', kind, key)
        if source in ('overlay', 'baseline') and key in favs and bench not in seen:
            seen.add(bench)
            outcome, stake, ret = settle_bet(races.get(key), 'WIN', [favs[key]])
            rows.append(dict(run=run, model=model, source='market_favourite', kind=kind, meeting=pick['meeting'],
                             race=str(pick['race']), bet='WIN', numbers=[favs[key]], qualification=qualification,
                             odds=None, outcome=outcome, stake=stake, hypothetical_return=round(ret, 2),
                             scheduled_start=starts.get(key)))
    return rows, group_rows(rows)


def group_rows(rows):
    groups = defaultdict(lambda: dict(bets=0, settled=0, unsettled=0, void=0, hits=0, stake=0.0, returned=0.0))
    for r in rows:
        tag = 'RELAXED' if 'RELAX' in str(r['qualification']).upper() else 'STANDARD'
        for key in ((r['model'], r['source'], r['kind'], r['bet'], tag), (r['model'], r['source'], r['kind'], 'ALL', 'ALL')):
            g = groups[' | '.join(key)]
            g['bets'] += 1
            g['unsettled'] += r['outcome'] in ('UNSETTLED', 'UNSUPPORTED', 'HIT_NO_DIVIDEND')
            g['void'] += r['outcome'] == 'VOID'
            if r['outcome'] in ('WIN', 'LOSE', 'HIT', 'MISS'):
                g['settled'] += 1; g['stake'] += r['stake']; g['returned'] += r['hypothetical_return']
                g['hits'] += r['outcome'] in ('WIN', 'HIT', 'HIT_NO_DIVIDEND')
    for g in groups.values():
        g['strike_rate'] = round(g['hits'] / g['settled'], 3) if g['settled'] else None
        g['hypothetical_roi'] = round((g['returned'] - g['stake']) / g['stake'], 3) if g['stake'] else None
        g['stake'] = round(g['stake'], 2); g['returned'] = round(g['returned'], 2)
    return dict(sorted(groups.items()))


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


def cached_dates(directory, today):
    """Include unscored archive dates with a result snapshot, irrespective of age."""
    for path in directory.glob('????-??-??.json'):
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if day <= today:
            yield day


def main(argv=None):
    """Read archived cards or reconcile one eligible private results day."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', help='checkout of the private results branch')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--rescore', action='append', default=[], help='date to settle again (replaces its scorecard)')
    parser.add_argument('--archived-report', choices=('json', 'markdown'),
                        help='read-only rollup; uses no results endpoint or private writer')
    parser.add_argument('--replay-read-only', action='store_true')
    parser.add_argument('--cleanup-dry-run', action='store_true')
    parser.add_argument('--cached-results', type=Path,
                        help='read dated result snapshots only; never call the provider')
    args = parser.parse_args(argv)
    if args.replay_read_only and (not args.cached_results or args.cleanup_dry_run):
        parser.error('Read-only replay requires cached results and forbids cleanup writes')
    root = Path(args.archive)
    today = datetime.now(timezone(timedelta(hours=10))).date()
    done = []
    days = [today - timedelta(days=back) for back in range(args.days)]
    from operations.scorecard_rollup import mobile, rollup
    cards = {p.stem: json.loads(p.read_text()) for p in (root / 'scorecards').glob('????-??-??.json')}
    if args.archived_report:
        for card in cards.values():
            attribute_legacy(card, root)
        report = rollup(cards)
        print(mobile(report, str(today)) if args.archived_report == 'markdown'
              else json.dumps(report, indent=1))
        return 0
    if args.cached_results and not args.rescore:
        # Cache refresh can revisit any retained pending card without paid calls.
        days = sorted(set(days) | set(cached_dates(args.cached_results, today)))
    if not args.cached_results and not args.rescore:
        # If a late race was still pending at the race-day pass, give it the
        # next evening's existing paid slot once. Keep the one-date budget.
        late = []
        for day in days[1:]:
            saved = cards.get(str(day)) or {}
            last = publication_clock(saved.get('created_at'))
            if (last and last.astimezone(timezone(timedelta(hours=10))).date() == day
                    and any(row.get('outcome') in ('UNSETTLED', 'HIT_NO_DIVIDEND')
                            for row in saved.get('rows', []))):
                late.append(day)
        if late:
            next_evening = min(late)
            days = [next_evening, *(day for day in days if day != next_evening)]
    if args.rescore:
        days = [date.fromisoformat(x) for x in args.rescore]
    for day in days:
        if args.cached_results and not (args.cached_results / f'{day}.json').is_file():
            continue
        runs = sorted((root / 'runs' / str(day)).glob('*/receipt.json'))
        saved = cards.get(str(day))
        evidence_path = root / 'black-book' / f'{day}-verified-starts.json'
        starts_raw = evidence_path.read_bytes() if evidence_path.is_file() else None
        starts_hash = hashlib.sha256(starts_raw).hexdigest() if starts_raw else None
        starts_changed = starts_hash != (saved or {}).get('black_book_start_sha256')
        pending = any(row['outcome'] in ('UNSETTLED', 'HIT_NO_DIVIDEND') for row in (saved or {}).get('rows', []))
        if not runs:
            continue
        receipt_hashes = {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in runs}
        # A new or changed cached settlement snapshot can correct a settled card
        # (scratchings, abandonments, dead heats); an unchanged one is skipped below.
        new_snapshot = bool(args.cached_results and (args.cached_results / f'{day}.json').is_file())
        if (saved and not pending and not new_snapshot and not starts_changed and str(day) not in args.rescore
                and saved.get('receipt_hashes') == receipt_hashes and saved.get('scorer') == SCORER_VERSION):
            continue
        receipts, forecasts, unverified, individual = [], {}, 0, []
        for receipt_path in runs:
            run = receipt_path.parent.name
            entry = json.loads(receipt_path.read_text())
            forecast_path = receipt_path.parent / 'forecast.json'
            if not forecast_path.is_file():
                unverified += 1
                continue
            raw = forecast_path.read_bytes()
            if (hashlib.sha256(raw).hexdigest() != entry.get('forecast_sha256')
                    or entry.get('date') != str(day) or entry.get('run_id') != run):
                unverified += 1
                continue
            receipts.append((run, entry))
            forecasts[run] = json.loads(raw)
            individual.extend((run, model, kind, pick) for model, kind, pick in
                              individual_picks(receipt_path.parent, forecasts[run], entry.get('files') or {}))
        if not receipts:
            continue
        snapshot_hash = None
        if args.cached_results:
            path = args.cached_results / f'{day}.json'
            if not path.is_file():
                continue
            raw = path.read_bytes()
            snapshot_hash = hashlib.sha256(raw).hexdigest()
            if (saved and not starts_changed and snapshot_hash == saved.get('results_snapshot_sha256')
                    and receipt_hashes == saved.get('receipt_hashes')
                    and saved.get('scorer') == SCORER_VERSION):
                continue
            snapshot = json.loads(raw)
            if (snapshot.get('date') != str(day) or snapshot.get('country') != 'AU'
                    or not snapshot.get('source_reference') or not isinstance(snapshot.get('results'), list)):
                raise ValueError('Invalid cached settlement snapshot provenance')
            results, truncated = snapshot['results'], snapshot.get('truncated', True)
        else:
            results, truncated = fetch_results(day)
        ledger_path = root / 'register' / f'{day}.json'
        ledger = json.loads(ledger_path.read_text()) if ledger_path.is_file() else {'date': str(day)}
        rows, groups = score(receipts, results, forecasts, individual, ledger=ledger)
        payload = dict(schema='monty.scorecard.v1', scorer=SCORER_VERSION, date=str(day), results_races=len(results),
                       results_truncated=truncated, hypothetical=True, groups=groups, rows=rows,
                       verified_receipt_links=len(receipts), unverified_receipt_links=unverified,
                       results_snapshot_sha256=snapshot_hash, receipt_hashes=receipt_hashes,
                       black_book_start_sha256=starts_hash,
                       created_at=datetime.now(timezone.utc).isoformat())
        if saved:
            # An interim or truncated provider response cannot erase a known result.
            old = {(r['run'], r.get('model'), r['source'], r['kind'], r['meeting'], r['race'],
                    r['bet'], tuple(sorted(r['numbers']))): r for r in saved['rows']}
            for row in rows:
                key = (row['run'], row['model'], row['source'], row['kind'], row['meeting'],
                       row['race'], row['bet'], tuple(sorted(row['numbers'])))
                previous = old.pop(key, None)
                if (previous and previous['outcome'] in ('WIN', 'LOSE', 'HIT', 'MISS', 'VOID')
                        and row['outcome'] in ('UNSETTLED', 'HIT_NO_DIVIDEND')):
                    row.update(previous)
            # A legacy row without an engine is superseded by any receipt-attributed row for the
            # same pick; keeping both would count one published selection twice.
            attributed = {(r['source'], r['kind'], race_key(r['meeting'], r['race']), r['bet'],
                           tuple(sorted(r['numbers']))) for r in rows}
            rows.extend(dict(previous, model=previous.get('model') or 'ENGINE_UNVERIFIED')
                        for previous in old.values()
                        if not any(previous['source'] == original['scope']
                                   and previous['kind'] == original['kind']
                                   and previous.get('model') == original['engine']
                                   and race_key(previous['meeting'], previous['race']) == tuple(original['race_identity'][1:])
                                   for original in (entry['original'] for entry in ledger['entries'].values()))
                        and (previous.get('model') or (previous['source'], previous['kind'],
                                                     race_key(previous['meeting'], previous['race']),
                                                     previous['bet'], tuple(sorted(previous['numbers'])))
                        not in attributed))
        payload['groups'] = groups = group_rows(rows)
        cards[str(day)] = payload
        for card in cards.values():
            attribute_legacy(card, root)
        cumulative = rollup(cards)
        if not args.replay_read_only:
            events = sorted((item for _, receipt in receipts for item in receipt.get('black_book_nominations', [])),
                            key=lambda item: (item['recorded_at'], item['run']))
            nominations = {}
            for item in events:
                nominations.setdefault(item['nomination_id'], item)
            black_book = {}
            if nominations:
                from operations.black_book import track
                register_path = root / 'black-book' / f'{day}.json'
                old_nominations = json.loads(register_path.read_text()) if register_path.is_file() else {}
                nominations.update({item['nomination_id']: item for item in old_nominations.get('nominations', [])})
                evidence = json.loads(starts_raw) if starts_raw else {}
                rows_black_book = list(track(nominations.values(), evidence.get('starts', [])))
                black_book[f'black-book/{day}.json'] = json.dumps(
                    dict(date=str(day), research_only=True, nominations=rows_black_book), indent=1).encode()
            from operations.private_delivery import Sink
            Sink().commit({**black_book, f'register/{day}.json': json.dumps(ledger, indent=1).encode(),
                         'scorecards/cumulative.json': json.dumps(cumulative, indent=1).encode(),
                         'scorecards/latest.md': mobile(cumulative, str(today)).encode(),
                         f'scorecards/{day}.json': json.dumps(payload, indent=1).encode(),
                         f'scorecards/{day}.md': markdown(day, rows, groups, len(index_results(results))).encode()},
                        message=f'Monty scorecard {day} [skip ci]')
        done.append(str(day))
        print(json.dumps(dict(date=str(day), picks=len(rows), races=len(results))))
        if not args.cached_results:
            break  # At most one provider results date per invocation; cached snapshots cost nothing.
    if args.cached_results and not args.replay_read_only:
        from operations.black_book import cached_followups
        followups = cached_followups(root, skip=done)
        if followups:
            from operations.private_delivery import Sink
            Sink().commit(followups, message='Monty verified Blackbook follow-ups [skip ci]')
    if args.cleanup_dry_run and args.cached_results:
        from operations.settlement_cleanup import scheduled
        report = scheduled(root, today)
        if report is not None:
            from operations.private_delivery import Sink
            Sink().commit({f'cleanup-manifests/{today}.json': json.dumps(report, indent=1).encode()},
                          message=f'Monty cleanup dry-run manifest {today} [skip ci]')
    print(json.dumps(dict(scored=done)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
