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
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import rq_form
from operations.race_publications import individual_picks
from operations.win_strategy import active, confidence_arrow

EXOTIC = {'QUINELLA': ('QN', 2, False), 'TRIFECTA': ('TF', 3, True), 'FIRST FOUR': ('FF', 4, True),
          'FIRST 4': ('FF', 4, True)}


SLIP_HASH_FROM = '2026-12-22'     # earlier cards are not re-settled just because this hash is new


def race_key(meeting, race):
    return rq_form.fold(str(meeting)), str(int(race))


class RaceIndex(dict):
    """Results by race_key. A slip may carry a sponsored meeting name ("Beaumont Newcastle", 27 Dec: Falcon Lair
    won but stayed NO RESULT YET) while results use the plain venue ("Newcastle"), or the reverse. When the exact
    key is missing, accept the single result whose venue ends the other name (whole folded name), same race."""

    def get(self, key, default=None):
        if key in self:
            return self[key]
        try:
            meeting, race = key
        except (TypeError, ValueError):
            return default
        from operations.meeting_names import course_venue
        course = course_venue(meeting)
        wanted = {meeting} | ({rq_form.fold(course)} if course else set())
        found = [v for (m, r), v in self.items() if r == race and m and any(
            w == m or w.endswith(m) or m.endswith(w) for w in wanted)]
        return found[0] if len(found) == 1 else default


def index_results(results):
    out, conflicts = RaceIndex(), set()
    for race in results:
        if race.get('status') not in ('final', 'abandoned') or race.get('country') != 'AU':
            continue
        key = race_key(race.get('venue_canonical') or race.get('venue'), race['race_number'])
        if key in out and race != out[key]:
            conflicts.add(key)
        out[key] = race
    out = RaceIndex({key: race for key, race in out.items() if key not in conflicts})
    # 18 Dec (Stone Cold Stunner): the main feed named the meeting "Devonport Synthetic" while the slip said
    # "Devonport", so the ticket settled on a FormFav backup copy with no dividends. A surface-suffixed primary
    # result also serves the plain name, when that slot is empty or holds only a backup copy with the same winner.
    for key, race in list(out.items()):
        base = _surface_base(key[0])
        if not base or race.get('source') not in PRIMARY_SOURCES:
            continue
        plain = (base, key[1])
        other = out.get(plain)
        if other is None or (other.get('source') not in PRIMARY_SOURCES and _winners(other) == _winners(race)):
            out[plain] = race
    return out


PRIMARY_SOURCES = (None, 'puntersedge', 'PuntersEdge')
SURFACE_SUFFIXES = ('SYNTHETIC', 'POLYTRACK')     # race_key folds to upper case, no spaces


def _surface_base(folded):
    for suffix in SURFACE_SUFFIXES:
        if folded.endswith(suffix) and len(folded) > len(suffix):
            return folded[:-len(suffix)]
    return None


def _winners(race):
    return {int(p['number']) for p in race.get('placings') or [] if p.get('position') == 1}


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
    unresolved = {int(n) for n in race.get('unresolved') or []}     # Astra #10: backup feed couldn't say; wait
    if unresolved & {int(n) for n in numbers}:
        return 'UNSETTLED', 0.0, 0.0
    if kind == 'WIN':
        n = numbers[0]
        if n in scratched:
            return 'VOID', 0.0, 0.0  # Late scratching: refunded (deductions are not modelled).
        if not winner:
            return 'UNSETTLED', 0.0, 0.0
        if n not in place and n not in unplaced:
            # Owner 13 Dec: a FINAL result lists only the placegetters, so a starter (not scratched) missing from it
            # ran unplaced: a loss. Without an official final status it stays unknown (test_unknown_results_*).
            return ('LOSE', 1.0, 0.0) if race.get('status') == 'final' else ('UNSETTLED', 0.0, 0.0)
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
    if not winner or any(n not in place and n not in unplaced for n in numbers):
        return 'UNSETTLED', 0.0, 0.0
    k = len(numbers)
    stake = math.perm(k, legs) if ordered else math.comb(k, legs)
    hit = exotic_hit(race, numbers, legs)
    if hit is None:
        return 'UNSETTLED', 0.0, 0.0
    dividends = {float(d['amount']) for d in (race.get('dividends') or {}).get('exotics') or []
                 if d.get('code') == code and d.get('amount') is not None}
    dividend = next(iter(dividends)) if len(dividends) == 1 else None
    if hit and dividend is None:
        return 'HIT_NO_DIVIDEND', float(stake), 0.0
    return ('HIT' if hit else 'MISS'), float(stake), (dividend if hit else 0.0)


def exotic_hit(race, numbers, legs):
    """Astra audit #11: does a box of `numbers` cover a paying combination, dead heats included? True / False, or
    None while the placings don't reach the last paying position. Horses placed above the last paying position
    must all be in the box; enough of those dead-heating AT it must be too."""
    place = placings(race) if race else {}
    positions = sorted(place.values())
    if len(positions) < legs:
        return None
    cutoff = positions[legs - 1]
    box = {int(n) for n in numbers}
    must = {n for n, p in place.items() if p < cutoff}
    tied = {n for n, p in place.items() if p == cutoff}
    return must <= box and len(tied & box) >= legs - len(must)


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
SCORER_VERSION = 'monty.scorer.v2'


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


def owner_picks(ledger):
    """Owner 2 Jan 2027: a late update can swap a pick on the private second slip. That slip is scored on its last picks
    and prices before the race. The pick printed on the main slip is still scored there, at the price first published."""
    run = ledger.get('run_id') or 'owner-system'
    return [(run, pick) for pick in ledger.get('picks', []) + [p for p in ledger.get('replaced') or [] if p.get('main')]]


def score(receipts, results, forecasts=None, individual=None, sweet=None, roughies=None, *, day=None, owner=None):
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
             for model, source, kind, pick in selections(receipt)
             if source != 'overlay' or receipt.get('publication_policy') != 'sweet_spot_roughies_win.v1')
    requested = ((run, model, pick.get('_scorecard_source', 'individual'), kind, pick)
                 for run, model, kind, pick in sorted(individual or [], key=lambda row: row[3].get('_published_at') or ''))
    sweet_spot = ((run, pick.get('model', 'V6'), 'sweet_spot', 'best', pick) for run, pick in sweet or [])
    daily_roughies = ((run, pick.get('model_version') or 'V6', 'daily_roughie_win', 'roughie', pick)
                      for run, pick in roughies or [])   # owner 15 Dec: V7 roughies on the slip are scored as V7
    # Owner 16 Dec: the main-slip (AT) pick and, separately, every pick on the private AT slip.
    owner_rows = itertools.chain(        # owner's private system: its main-slip pick, and every pick on its own slip
        ((run, 'V6', 'owner_system', 'roughie', dict(pick, odds=pick.get('first_odds', pick.get('odds'))))
         for run, pick in owner or [] if pick.get('main')),
        ((run, 'V6', 'owner_system_slip', 'roughie', pick) for run, pick in owner or [] if not pick.get('replaced_at')))
    for run, model, source, kind, pick in itertools.chain(daily, requested, sweet_spot, daily_roughies, owner_rows):
        key = race_key(pick['meeting'], pick['race'])
        if kind == 'best':
            bet = str(pick.get('assessment_type') or 'WIN').upper()
            numbers = [int(s['number']) for s in pick.get('selections') or []] or [int(pick['primary_number'])]
            if 'BOX' not in bet:
                bet, numbers = 'WIN', [int(pick.get('primary_number') or numbers[0])]
        else:
            bet, numbers = 'WIN', [int(pick['number'])]
        # The same pick on several slips in a day counts once.
        ident = (model, source, kind, key, bet, tuple(sorted(numbers)))
        if source in ('individual_win', 'explicit_exotic'):
            ident = (model, source, key)
        if ident in seen:
            continue
        seen.add(ident)
        qualification = pick.get('qualification') or pick.get('label', '')
        outcome, stake, ret = settle_bet(races.get(key), bet, numbers)
        rows.append(dict(run=run, model=model, source=source, kind=kind, meeting=pick['meeting'],
                         race=str(pick['race']), bet=bet, numbers=numbers, qualification=qualification,
                         odds=pick.get('odds'), outcome=outcome, stake=stake, hypothetical_return=round(ret, 2),
                         scheduled_start=starts.get(key)))
        if source == 'sweet_spot' and pick.get('sweet_spot_tier'):
            rows[-1]['sweet_spot_tier'] = pick['sweet_spot_tier']
        if active(day) and source in ('sweet_spot', 'daily_roughie_win'):
            rows[-1]['confidence_arrow'] = confidence_arrow('sweet_spot' if source == 'sweet_spot' else kind, pick)
        # Market benchmark: $1 win on the favourite in the same race, once per model/type/race.
        bench = (model, 'benchmark', kind, key)
        if source not in ('individual', 'sweet_spot', 'individual_win', 'explicit_exotic', 'daily_roughie_win',
                          'owner_system', 'owner_system_slip') and key in favs and bench not in seen:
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


def confidence_rollup_cards(cards, root):
    """Join already-settled cutover roughies to their verified first-publication EV in memory."""
    output = dict(cards)
    for day, card in cards.items():
        if not active(day):
            continue
        missing = [row for row in card['rows'] if row['source'] == 'daily_roughie_win'
                   and row.get('qualification') == 'RELAXED' and 'confidence_arrow' not in row]
        digest = (card.get('receipt_hashes') or {}).get('daily-roughies-ledger')
        path = root / 'daily-roughies' / f'{day}.json'
        if not missing or not digest or not path.is_file():
            continue
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            continue
        ledger = json.loads(raw)
        if ledger.get('schema') != 'monty.daily-roughies-ledger.v1' or ledger.get('date') != day:
            continue
        picks = {(race_key(pick['meeting'], pick['race']), str(pick['number'])): pick
                 for pick in ledger.get('picks', []) if pick.get('qualification') == 'RELAXED'}
        matched = {}
        for row in missing:
            if row.get('model') == 'V6' and row['run'] == ledger.get('run_id') and len(row['numbers']) == 1:
                pick = picks.get((race_key(row['meeting'], row['race']), str(row['numbers'][0])))
                if pick:
                    matched[id(row)] = dict(row, confidence_arrow=confidence_arrow('roughie', pick))
        if matched:
            output[day] = dict(card, rows=[matched.get(id(row), row) for row in card['rows']])
    return output


def deliver_results_ticket(day, sink, issue=None, settled=True, extras=()):
    """Post the results ticket (private links only) once per issue; never fails scoring. Automatic delivery goes on the
    day's request issue when every pick is settled; an RS request gets it on its own issue, settled or not."""
    try:
        from operations import issue_delivery
        if not issue_delivery.enabled():
            return None
        from operations.private_delivery import BRANCH
        if issue is None:
            from operations.worker import day_request_issue
            issue = day_request_issue(day)
        if issue is None:
            return None
        base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/results/{day}'
        state = 'all races settled' if settled else 'some races still to run or settle'
        body = f'**Monty results ticket** · {day} · {state} · [PNG]({base}.png) · [Text]({base}.txt)'
        for suffix, label in extras:       # owner 23 Dec: separate AT and BEST PLACE results sheets
            body += f'\n\n**{label} results** · [PNG]({base}-{suffix}.png) · [Text]({base}-{suffix}.txt)'
        return issue_delivery.report(issue, f'results-{day}', body)
    except Exception as exc:
        print(json.dumps(dict(stage='results_ticket_delivery', error=type(exc).__name__)), file=sys.stderr)
        return None


def main(argv=None):
    """Read archived cards or reconcile one eligible private results day."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', help='checkout of the private results branch')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--rescore', action='append', default=[], help='date to settle again (replaces its scorecard)')
    parser.add_argument('--archived-report', choices=('json', 'markdown'),
                        help='read-only rollup; uses no results endpoint or private writer')
    parser.add_argument('--tips-root', type=Path, help='checkout of the expert-research branch (tips factor, research only)')
    parser.add_argument('--results-issue', type=int, help='RS request issue: post the results ticket there, settled or not')
    parser.add_argument('--cached-results', type=Path,
                        help='read dated result snapshots only; never call the provider')
    args = parser.parse_args(argv)
    root = Path(args.archive)
    today = datetime.now(timezone(timedelta(hours=10))).date()
    done = []
    days = [today - timedelta(days=back) for back in range(args.days)]
    from operations.scorecard_rollup import mobile, rollup
    cards = {p.stem: json.loads(p.read_text()) for p in (root / 'scorecards').glob('????-??-??.json')}
    if args.archived_report:
        for card in cards.values():
            attribute_legacy(card, root)
        report = rollup(confidence_rollup_cards(cards, root))
        print(mobile(report, str(today)) if args.archived_report == 'markdown'
              else json.dumps(report, indent=1))
        return 0
    if args.cached_results and not args.rescore:
        # Cache refresh can revisit any retained pending card without paid calls.
        days = sorted(set(days) | {date.fromisoformat(day) for day in cards})
    if args.rescore:
        days = [date.fromisoformat(x) for x in args.rescore]
    for day in days:
        runs = sorted((root / 'runs' / str(day)).glob('*/receipt.json'))
        saved = cards.get(str(day))
        pending = any(row['outcome'] in ('UNSETTLED', 'HIT_NO_DIVIDEND') for row in (saved or {}).get('rows', []))
        # Astra audit #14: a published exotic still waiting on its dividend keeps the day open (for 3 days).
        if saved and saved.get('ticket_settled') is False and (today - day).days <= 3:
            pending = True
        if not runs:
            continue
        receipt_hashes = {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in runs}
        # Owner 12 Dec: the first published Sweet Spot ticket of the day is scored separately.
        sweet_path = root / 'sweet-spot' / f'{day}.json'
        sweet = []
        if sweet_path.is_file():
            ledger = json.loads(sweet_path.read_text())
            if ledger.get('date') == str(day):
                sweet = [(ledger.get('run_id') or 'sweet-spot', pick) for pick in ledger.get('picks', [])]
            receipt_hashes['sweet-spot-ledger'] = hashlib.sha256(sweet_path.read_bytes()).hexdigest()
        roughie_path = root / 'daily-roughies' / f'{day}.json'
        roughies = []
        if roughie_path.is_file():
            ledger = json.loads(roughie_path.read_text())
            if ledger.get('date') == str(day) and ledger.get('schema') == 'monty.daily-roughies-ledger.v1':
                roughies = [(ledger['run_id'], pick) for pick in ledger.get('picks', [])]
            receipt_hashes['daily-roughies-ledger'] = hashlib.sha256(roughie_path.read_bytes()).hexdigest()
        slip_path = root / 'slips' / f'{day}.json'
        if slip_path.is_file() and str(day) >= SLIP_HASH_FROM:     # #14: new slip runs re-settle the day
            receipt_hashes['slip-ledger'] = hashlib.sha256(slip_path.read_bytes()).hexdigest()
        owner_path = root / 'owner-system' / f'{day}.json'
        owner = []
        if owner_path.is_file():          # owner 16 Dec: the owner's private system, its own scorecard lines
            ledger = json.loads(owner_path.read_text())
            if ledger.get('schema') == 'monty.owner-system-ledger.v1':
                owner = owner_picks(ledger)
            receipt_hashes['owner-system-ledger'] = hashlib.sha256(owner_path.read_bytes()).hexdigest()
        # A new or changed cached settlement snapshot can correct a settled card
        # (scratchings, abandonments, dead heats); an unchanged one is skipped below.
        new_snapshot = bool(args.cached_results and (args.cached_results / f'{day}.json').is_file())
        if (saved and not pending and not new_snapshot and str(day) not in args.rescore
                and (not saved.get('receipt_hashes') or saved['receipt_hashes'] == receipt_hashes)):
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
                              individual_picks(receipt_path.parent,
                                               forecasts[run] if entry.get('publication_policy') else
                                               dict(forecasts[run], date=None), entry.get('files') or {},
                                               publication_at=entry.get('publication_at')))
        if not receipts:
            continue
        snapshot_hash = None
        if args.cached_results:
            path = args.cached_results / f'{day}.json'
            if not path.is_file():
                continue
            raw = path.read_bytes()
            snapshot_hash = hashlib.sha256(raw).hexdigest()
            if (saved and snapshot_hash == saved.get('results_snapshot_sha256')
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
            # Owner 13 Dec 21:31: PuntersEdge returns only part of each day; Krok fills the races it missed.
            from operations import results_fallback
            results, added = results_fallback.fill_missing(results, results_fallback.krok_results(day), race_key)
            have = results_fallback.settled_keys(results, race_key)
            results, added_ff = results_fallback.fill_missing(
                results, results_fallback.formfav_results(
                    day, have, race_key, wanted=[(p['meeting'], p['race']) for _, p in sweet + roughies]), race_key)
            print(json.dumps(dict(stage='results_sources', races=len(results), krok_added=added,
                                  formfav_added=added_ff,
                                  not_final=sum(r.get('status') not in ('final', 'abandoned') for r in results))))
        rows, groups = score(receipts, results, forecasts, individual, sweet, roughies, day=str(day), owner=owner)
        payload = dict(schema='monty.scorecard.v1', scorer=SCORER_VERSION, date=str(day), results_races=len(results),
                       results_truncated=truncated, hypothetical=True, groups=groups, rows=rows,
                       verified_receipt_links=len(receipts), unverified_receipt_links=unverified,
                       results_snapshot_sha256=snapshot_hash, receipt_hashes=receipt_hashes,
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
            # Ledger picks (Sweet Spot, daily roughies) are re-issued under a new run id when the owner makes a later
            # manual run (13 Dec: 1R+2R). The same pick under an old run id is the same selection: carry its known
            # result across, never count it twice.
            ledger_sources = ('sweet_spot', 'daily_roughie_win')
            pick = lambda r: (r['source'], r['kind'], race_key(r['meeting'], r['race']), r['bet'],
                              tuple(sorted(r['numbers'])))
            for previous in [p for p in old.values() if p['source'] in ledger_sources]:
                for row in rows:
                    if (pick(row) == pick(previous) and row['outcome'] in ('UNSETTLED', 'HIT_NO_DIVIDEND')
                            and previous['outcome'] in ('WIN', 'LOSE', 'HIT', 'MISS', 'VOID')):
                        row.update({k: previous[k] for k in ('outcome', 'stake', 'hypothetical_return') if k in previous})
            # The current ledger is the full set of published Sweet Spot / roughie picks (manual runs are cumulative);
            # a ledger pick that is no longer in it was replaced by the owner's slip (14 Dec: the automatic 08:10
            # board's roughies), so it is never carried forward.
            rows.extend(dict(previous, model=previous.get('model') or 'ENGINE_UNVERIFIED')
                        for previous in old.values()
                        if previous['source'] not in ledger_sources
                        and (previous.get('model') or pick(previous) not in attributed))
        payload['groups'] = groups = group_rows(rows)
        cards[str(day)] = payload
        for card in cards.values():
            attribute_legacy(card, root)
        cumulative = rollup(confidence_rollup_cards(cards, root))
        from operations.private_delivery import Sink
        files = {'scorecards/cumulative.json': json.dumps(cumulative, indent=1).encode(),
                 'scorecards/latest.md': mobile(cumulative, str(today)).encode(),
                 f'scorecards/{day}.json': json.dumps(payload, indent=1).encode(),
                 f'scorecards/{day}.md': markdown(day, rows, groups, len(index_results(results))).encode()}
        if not args.cached_results:
            # Owner 17 Dec 12:07: keep each day's full results (every race, every placing) so model accuracy
            # (V6 vs V7 vs market) can be scored on all races, not only on the picks. Private archive only.
            files[f'results-history/{day}.json'] = json.dumps(dict(
                schema='monty.results-history.v1', date=str(day), country='AU', truncated=truncated,
                saved_at=datetime.now(timezone.utc).isoformat(), results=results), indent=1).encode()
        tips_doc = None
        if args.tips_root:
            # Owner 14 Dec: expert tips at 10% in V7 research, settled with these same results (no extra calls).
            try:
                from operations import tips_factor
                tips_doc = tips_factor.settle(tips_factor.build(str(day), list(forecasts.values()),
                                                                tips_factor.load_tips(args.tips_root, str(day))), results)
                if tips_doc['races_with_tips']:
                    files[f'tips-factor/{day}.json'] = json.dumps(tips_doc, indent=1).encode()
                    files[f'scorecards/{day}.md'] += ('\n' + tips_factor.markdown(tips_doc)).encode()
                    # Owner 15 Dec 14:36: experts' consensus 1st-3rd vs Monty vs market, won/2nd/3rd/unplaced.
                    files[f'scorecards/{day}.md'] += ('\n' + tips_factor.card_markdown(
                        tips_doc['finish_card'], f'Experts vs Monty vs market · {day}')).encode()
                    previous = [json.loads(p.read_text()) for p in sorted((root / 'tips-factor').glob('*.json'))
                                if p.stem != str(day)] if (root / 'tips-factor').is_dir() else []
                    total, days = tips_factor.cumulative(previous + [tips_doc])
                    files['tips-factor/cumulative.md'] = tips_factor.card_markdown(
                        total, f'Experts vs Monty vs market · cumulative · {days} days').encode()
            except Exception as exc:   # research only: never blocks the scorecard
                print(json.dumps(dict(stage='tips_factor', error=type(exc).__name__)), file=sys.stderr)
        # Owner 15 Dec 15:39: closing-line value vs starting price, research only (same results, no calls).
        try:
            from operations import clv
            clv_doc = clv.build(day, rows, results, tips_doc)
            if clv_doc['groups']:
                files[f'clv/{day}.json'] = json.dumps(clv_doc, indent=1).encode()
                files[f'scorecards/{day}.md'] += ('\n' + clv.markdown(clv_doc['groups'], f'Closing-line value · {day}')).encode()
                total, days = clv.cumulative(root, clv_doc)
                files['clv/cumulative.md'] = clv.markdown(total, f'Closing-line value · cumulative · {days} days').encode()
        except Exception as exc:
            print(json.dumps(dict(stage='clv', error=type(exc).__name__)), file=sys.stderr)
        ticket = None
        if active(str(day)) and (sweet or roughies or owner):
            # Owner 13 Dec 11:37: results ticket for the published Sweet Spot & Roughies, same look as the slip.
            from operations import results_ticket, silks
            silks.load_file(root / 'silks' / f'{day}.json')
            ledgers = [json.loads(p.read_text()) for p in (sweet_path, roughie_path, owner_path) if p.is_file()]
            try:     # the results ticket must never stop the scorecard itself
                slip_path = root / 'slips' / f'{day}.json'      # owner 16 Dec 20:48: exotics + Black Book on the ticket
                slip_ledger = json.loads(slip_path.read_text()) if slip_path.is_file() else None
                ticket = results_ticket.build(day, rows, results, horses=results_ticket.horse_names(ledgers),
                                              slip_ledger=slip_ledger)
                files[f'results/{day}.txt'] = results_ticket.text(ticket).encode()
                files[f'results/{day}.png'] = results_ticket.png(ticket)
            except Exception as exc:
                ticket = None
                files.pop(f'results/{day}.txt', None)
                print(json.dumps(dict(stage='results_ticket', error=type(exc).__name__)), file=sys.stderr)
            extras = []      # owner 23 Dec: AT and BEST PLACE get their own results sheets
            for suffix, label, make in (
                    ('at', 'AT', lambda: results_ticket.build_at(
                        day, results, json.loads(owner_path.read_text()) if owner_path.is_file() else None)),
                    ('place', 'BEST PLACE', lambda: results_ticket.build_place(day, results, slip_ledger))):
                try:
                    doc = make()
                    if doc:
                        files[f'results/{day}-{suffix}.txt'] = results_ticket.text(doc).encode()
                        files[f'results/{day}-{suffix}.png'] = results_ticket.png(doc)
                        extras.append((suffix, label))
                        if ticket is not None:
                            ticket['settled'] = ticket['settled'] and doc['settled']
                except Exception as exc:
                    print(json.dumps(dict(stage=f'results_ticket_{suffix}', error=type(exc).__name__)), file=sys.stderr)
        if ticket is not None:
            payload['ticket_settled'] = bool(ticket['settled'])
            files[f'scorecards/{day}.json'] = json.dumps(payload, indent=1).encode()
        sink = Sink()
        sink.commit(files, message=f'Monty scorecard {day} [skip ci]')
        if ticket and args.results_issue:
            deliver_results_ticket(str(day), sink, issue=args.results_issue, settled=ticket['settled'], extras=extras)
            args.results_issue = None
        elif ticket and ticket['settled']:
            deliver_results_ticket(str(day), sink, extras=extras)
        done.append(str(day))
        print(json.dumps(dict(date=str(day), picks=len(rows), races=len(results))))
        if not args.cached_results:
            break  # At most one provider results date per invocation; cached snapshots cost nothing.
    if args.results_issue:
        # RS asked for a day with no published Sweet Spot & Roughies (or nothing new to settle).
        try:
            from operations import issue_delivery
            if issue_delivery.enabled():
                issue_delivery.report(args.results_issue, f'results-{args.rescore[0] if args.rescore else today}',
                                      '**Monty results ticket** · no published Sweet Spot & Roughies to settle for that day.')
        except Exception as exc:
            print(json.dumps(dict(stage='results_ticket_delivery', error=type(exc).__name__)), file=sys.stderr)
    print(json.dumps(dict(scored=done)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
