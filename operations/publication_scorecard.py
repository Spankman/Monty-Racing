"""Offline first-publication scorecard using externally trusted event anchors."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
import re
from collections import defaultdict

from operations.scorecard import EXOTIC, race_key, score, selections


def clock(value):
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.utcoffset() is None:
        raise ValueError('Timezone required')
    return stamp


def digest(raw):
    return sha256(raw).hexdigest()


def github_publication_anchor(comment, request, day, read_public):
    """Bind a fresh GitHub API terminal comment to an immutable archive locator.

    read_public(run, day) returns bytes from the configured results repository.
    Callers obtain comments directly through authenticated GitHub API reads.
    """
    author = comment.get('user') or {}
    if (author.get('login'), author.get('id'), author.get('type')) != (
            'github-actions[bot]', 41898282, 'Bot'):
        raise ValueError('Unexpected publication author')
    created = clock(comment['created_at'])
    if clock(comment['updated_at']) != created:
        raise ValueError('Edited publication comment')
    body = comment['body']
    if not body.startswith(f'<!-- monty-request:{int(request)}:terminal -->\n'):
        raise ValueError('Wrong terminal request marker')
    patterns = (
        r'^Run: `([A-Za-z0-9_-]{1,100})`',
        r'^Forecast SHA-256: `([a-f0-9]{64})`$',
        r'^Private receipt SHA-256: `([a-f0-9]{64})`$',
    )
    matches = [re.findall(pattern, body, re.M) for pattern in patterns]
    if not all(len(match) == 1 for match in matches):
        raise ValueError('Incomplete or ambiguous publication hashes')
    (run,), (forecast_hash,), (receipt_hash,) = matches
    raw = read_public(run, day)
    if digest(raw) != forecast_hash:
        raise ValueError('Terminal forecast hash mismatch')
    forecast = json.loads(raw)
    private = forecast['private_delivery']
    if ((forecast['run_id'], forecast['date']) != (run, day)
            or private['repository'] != 'Spankman/Monty-Private-Archive'
            or private['receipt_sha256'] != receipt_hash
            or private['receipt_path'] != f'runs/{day}/{run}/receipt.json'):
        raise ValueError('Unexpected private publication identity')
    if 'PRIVATE RESULTS AVAILABLE' not in body:
        raise ValueError('Terminal comment did not announce current private results')
    return dict(run=run, date=day, commit=private['commit'], receipt_sha256=receipt_hash,
                published_at=created.isoformat(), github_comment_id=comment['id'])


def publication_scorecard(anchors, read, results, closing_quotes=(), quote_summaries=()):
    """Read immutable bytes by pinned archive commit and path.

    Anchors are supplied by a trusted event collector, outside the archive being
    evaluated. Its event time must be the first owner-visible publication, not
    capture time, a mutable ref, a Git author date, or a later observation.
    """
    anchors = list(anchors)
    days = {anchor['date'] for anchor in anchors}
    if len(days) > 1:
        raise ValueError('Score one racing date at a time')
    times = [clock(a['published_at']) for a in anchors]
    if len(set(times)) != len(times):
        raise ValueError('Ambiguous publication order')
    reports, seen, vintages, publication_times = [], set(), set(), {}
    closing_quotes = tuple(closing_quotes)
    summaries_by_run = {}
    for summary in quote_summaries:
        run = summary['run_id']
        if run in summaries_by_run:
            raise ValueError('Ambiguous decision quote summary')
        summaries_by_run[run] = summary
    for anchor in sorted(anchors, key=lambda a: (clock(a['published_at']), a['run'])):
        run, day, commit = (anchor[key] for key in ('run', 'date', 'commit'))
        if (not re.fullmatch(r'[a-f0-9]{40}', commit)
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', run)
                or datetime.fromisoformat(day).date().isoformat() != day):
            raise ValueError('Invalid archive locator')
        if run in vintages:
            raise ValueError('Duplicate publication anchor')
        vintages.add(run)
        base = f'runs/{day}/{run}/'
        receipt_raw = read(commit, base + 'receipt.json')
        forecast_raw = read(commit, base + 'forecast.json')
        if digest(receipt_raw) != anchor['receipt_sha256']:
            raise ValueError('Publication receipt hash mismatch')
        receipt, forecast = json.loads(receipt_raw), json.loads(forecast_raw)
        if (digest(forecast_raw) != receipt['forecast_sha256']
                or any((record['date'], record['run_id']) != (day, run) for record in (receipt, forecast))):
            raise ValueError('Publication forecast identity or hash mismatch')
        published = publication_times[run] = clock(anchor['published_at'])
        races = {race_key(r['meeting'], r['race']): r for r in forecast['races'] if r['country'] == 'AU'}
        accepted = dict(daily_best_bet_tracking={}, daily_roughie_tracking={}, baseline_selection_tracking={})
        for model, source, kind, pick in selections(receipt):
            key = race_key(pick['meeting'], pick['race'])
            race = races.get(key)
            if race is None or pick.get('country') != 'AU':
                continue
            try:
                captured, observed, freeze = (clock(race[k]) for k in (
                    'captured_at', 'price_observed_at', 'scheduled_start'))
            except (KeyError, ValueError, AttributeError):
                continue
            if not (observed <= captured <= published < freeze - timedelta(minutes=1)
                    and (published - observed).total_seconds() < 300
                    and published < clock(forecast['valid_until'])):
                continue
            identity = (day, model, source, kind, key)
            if identity in seen:
                continue
            seen.add(identity)
            if source == 'baseline':
                bucket = accepted['baseline_selection_tracking'].setdefault(model, {})
                bucket.setdefault('daily_best_bets' if kind == 'best' else 'daily_ruffies', []).append(pick)
            else:
                field = 'daily_best_bet_tracking' if kind == 'best' else 'daily_roughie_tracking'
                accepted[field].setdefault(model, []).append(pick)
        reports.append((run, accepted))

    # Settlement records must be constructed from matched official results.
    # Unattested rows stay unsettled in this evidence replay.
    identities = defaultdict(set)
    for _, receipt in reports:
        for _, _, kind, pick in selections(receipt):
            legs = pick.get('selections') if kind == 'best' else [pick]
            for leg in legs or []:
                identities[race_key(pick['meeting'], pick['race'])].add(
                    (str(leg['number']), str(leg.get('horse', '')).strip().casefold()))
    candidates = defaultdict(list)
    for race in results:
        if (race.get('date') not in days or race.get('country') != 'AU'
                or race.get('status') != 'final'
                or race.get('settlement_verification') != 'OFFICIAL_MATCHED'
                or race.get('scratchings_verified') is not True):
            continue
        key = race_key(race.get('venue_canonical') or race['venue'], race['race_number'])
        candidates[key].append(race)
    trusted = []
    for key, matches in candidates.items():
        if len(matches) != 1 or not identities[key]:
            continue
        race = matches[0]
        field = {(str(p['number']), str(p.get('horse') or p.get('name') or '').strip().casefold())
                 for p in race.get('placings', []) if p.get('position') and p.get('scratched') is not True}
        if all(name and (number, name) in field for number, name in identities[key]):
            trusted.append(race)
    rows, groups = score(reports, trusted)
    # Explicit same-book, decision-to-close comparison. Settlement SP or
    # exchange BSP never stands in for a named bookmaker's closing quote.
    picks = {(run, model, source, kind, race_key(p['meeting'], p['race'])): p
             for run, receipt in reports for model, source, kind, p in selections(receipt)}
    summaries = defaultdict(lambda: {'eligible': 0, 'matched': 0, 'beat_close': 0, 'sum_clv': 0.0})
    for row in rows:
        pick = picks[(row['run'], row['model'], row['source'], row['kind'], race_key(row['meeting'], row['race']))]
        published = publication_times[row['run']]
        row['published_at'] = published.isoformat()
        decision = decision_quote(row, pick, summaries_by_run.get(row['run']), published)
        row['decision_market'] = decision
        row['closing_line'] = closing_line(row, pick, closing_quotes, published, decision)
        if row['bet'] == 'WIN':
            tag = 'RELAXED' if 'RELAX' in str(row['qualification']).upper() else 'STANDARD'
            name = ' | '.join((row['model'], row['source'], row['kind'], 'WIN', tag))
            summary = summaries[name]
            summary['eligible'] += 1
            if 'clv' in row['closing_line']:
                clv = row['closing_line']['clv']
                summary['matched'] += 1
                summary['beat_close'] += clv > 0
                summary['sum_clv'] += clv
    for name, summary in summaries.items():
        total = summary.pop('sum_clv')
        summary['mean_clv'] = total / summary['matched'] if summary['matched'] else None
        groups[name]['closing_line'] = summary
    official = {race_key(r.get('venue_canonical') or r['venue'], r['race_number']): r for r in trusted}
    for row in rows:
        key = race_key(row['meeting'], row['race'])
        row['favourite_baseline'] = favourite_baseline(row['decision_market'], official.get(key))
    add_missing_evidence_sensitivity(rows, groups)
    return rows, groups


def add_missing_evidence_sensitivity(rows, groups):
    """Report explicit loss scenarios for the published stake denominator."""
    buckets = defaultdict(list)
    for row in rows:
        prefix = row['model'], row['source'], row['kind']
        tag = 'RELAXED' if 'RELAX' in str(row['qualification']).upper() else 'STANDARD'
        buckets[' | '.join((*prefix, row['bet'], tag))].append(row)
        buckets[' | '.join((*prefix, 'ALL', 'ALL'))].append(row)
    for name, picks in buckets.items():
        published_stake = settled_stake = returned = 0.0
        for pick in picks:
            if pick['bet'] == 'WIN':
                stake = 1
            else:
                exotic = next((v for key, v in EXOTIC.items() if key in pick['bet']), None)
                if exotic is None:
                    continue
                _, legs, ordered = exotic
                stake = (math.perm if ordered else math.comb)(len(pick['numbers']), legs)
            published_stake += stake
            if pick['outcome'] in ('WIN', 'LOSE', 'HIT', 'MISS'):
                settled_stake += stake
                returned += pick['hypothetical_return']
        unresolved = published_stake - settled_stake
        report = dict(published_stake=published_stake, settled_stake=settled_stake,
                      unresolved_stake=unresolved, verified_return=returned,
                      settled_only_roi=(returned / settled_stake - 1) if settled_stake else None,
                      loss_scenario_roi=(returned / published_stake - 1) if published_stake else None,
                      unresolved_return_to_break_even=max(0.0, published_stake - returned)
                      if unresolved else None)
        wins = [pick['closing_line'] for pick in picks if pick['bet'] == 'WIN']
        if wins:
            known = [line['clv'] for line in wins if 'clv' in line]
            beats = sum(value > 0 for value in known)
            report['beat_close_share_bounds'] = [beats / len(wins),
                                               (beats + len(wins) - len(known)) / len(wins)]
        groups[name]['missing_evidence_sensitivity'] = report


def decision_quote(row, pick, summary, published):
    """Corroborate a win price in the same operational capture's private tape."""
    missing = {'status': 'MISSING_MATCHED_DECISION_QUOTE'}
    if row['bet'] != 'WIN' or summary is None:
        return missing
    if summary.get('schema') != 'monty.quote-summary.v2' or summary.get('run_id') != row['run']:
        return missing
    expected = digest(json.dumps(summary['races'], sort_keys=True, separators=(',', ':')).encode())
    if expected != summary.get('content_sha256'):
        raise ValueError('Decision quote summary digest mismatch')
    try:
        read_at = clock(summary['read_at'])
        if read_at > published:
            return missing
        key = race_key(row['meeting'], row['race'])
        races = [r for r in summary['races'] if race_key(r['meeting'], r['race']) == key]
        if len(races) != 1 or not races[0].get('race_id'):
            return missing
        leg = next((s for s in pick.get('selections', []) if str(s['number']) == str(row['numbers'][0])), pick)
        book = leg['bookmaker'].casefold()
        active = [r for r in races[0]['runners'] if r['scratched'] is False]
        if len({str(r['number']) for r in active}) != len(active):
            return missing
        matched = [r for r in active if str(r['number']) == str(leg['number'])
                   and r['name'].strip().casefold() == leg['horse'].strip().casefold()]
        if len(matched) != 1:
            return missing

        def fresh_price(runner):
            quote = runner['books'][book]
            observed = clock(quote['last_update'])
            odds = float(quote['win_price'])
            if (quote.get('stale') is not False or not observed <= read_at
                    or not (published - observed).total_seconds() < 300
                    or not math.isfinite(odds) or odds <= 1):
                raise ValueError('Ineligible decision quote')
            return odds

        odds = fresh_price(matched[0])
        if odds != float(leg['odds']):
            return missing
        decision = {'status': 'MATCHED_CAPTURE_QUOTE', 'bookmaker': book, 'odds': odds}
        try:
            prices = [(fresh_price(r), int(r['number'])) for r in active]
        except (KeyError, ValueError, TypeError, AttributeError):
            return decision
        if len(prices) > 1:
            overround = sum(1 / price for price, _ in prices)
            shortest = min(price for price, _ in prices)
            favourites = sorted(n for price, n in prices if price == shortest)
            decision['same_book_favourites'] = favourites
            decision['favourite_probability'] = 1 / shortest / overround
            decision['roughie_market_field'] = [
                {'number': number, 'odds': price, 'expected_win': 1 / price / overround}
                for price, number in sorted(prices, key=lambda entry: entry[1])
                if price >= 10 and number not in favourites
            ]
            decision['active_field'] = sorted((int(r['number']), r['name'].strip().casefold()) for r in active)
        return decision
    except (KeyError, ValueError, TypeError, AttributeError):
        return missing


def favourite_baseline(decision, result):
    """One observed favourite outcome with a normalized same-book expectation."""
    favourites = decision.get('same_book_favourites', [])
    if len(favourites) != 1 or result is None:
        return {'status': 'MISSING_UNIQUE_FAVOURITE_OR_RESULT'}
    field = [(int(p['number']), str(p.get('horse') or p.get('name') or '').strip().casefold())
             for p in result.get('placings', []) if p.get('position') and p.get('scratched') is not True]
    if sorted(field) != decision.get('active_field') or any(not name for _, name in field):
        return {'status': 'FIELD_IDENTITY_MISMATCH'}
    winners = [int(p['number']) for p in result['placings'] if str(p.get('position')) == '1']
    if len(winners) != 1:
        return {'status': 'AMBIGUOUS_WINNER'}
    probability = decision['favourite_probability']
    won = int(favourites[0] == winners[0])
    return dict(status='MATCHED_DESCRIPTIVE', favourite=favourites[0], expected_win=probability,
                observed_win=won, residual=won - probability, brier=(won - probability) ** 2,
                roughie_cohort=[
                    dict(runner, observed_win=int(runner['number'] == winners[0]))
                    for runner in decision.get('roughie_market_field', [])
                ])


def closing_line(row, pick, quotes, published, decision):
    if row['bet'] != 'WIN':
        return {'status': 'EXOTIC_NOT_COMPARABLE'}
    if decision['status'] != 'MATCHED_CAPTURE_QUOTE':
        return {'status': 'MISSING_MATCHED_DECISION_QUOTE'}
    leg = next((s for s in pick.get('selections', []) if str(s['number']) == str(row['numbers'][0])), pick)
    book = leg.get('bookmaker')
    odds = leg.get('odds')
    eligible = [q for q in quotes
                if (q['run'], race_key(q['meeting'], q['race']), str(q['number']), q['bookmaker'])
                == (row['run'], race_key(row['meeting'], row['race']), str(row['numbers'][0]), book)
                and q['horse'].casefold() == str(leg.get('horse', '')).casefold()
                and q.get('basis') == 'FINAL_PRE_JUMP_FIXED_WIN'
                and q.get('status') == 'VERIFIED_DEDUCTION_ADJUSTED']
    if not book or not odds or len(eligible) != 1:
        return {'status': 'MISSING_COMPATIBLE_CLOSE'}
    quote = eligible[0]
    try:
        observed, jumped = clock(quote['observed_at']), clock(quote['actual_jump'])
        taken, close = float(quote['adjusted_taken']), float(quote['odds'])
        valid = (published < observed < jumped <= observed + timedelta(seconds=60)
                 and math.isfinite(taken) and math.isfinite(close)
                 and 1 < taken <= float(odds) and close > 1)
    except (KeyError, ValueError, TypeError, AttributeError):
        valid = False
    if not valid:
        return {'status': 'INVALID_COMPARISON'}
    return {'status': 'MATCHED_FIXED_WIN', 'bookmaker': book, 'adjusted_taken': taken,
            'closing_odds': close, 'clv': taken / close - 1}


def main():
    import argparse
    from pathlib import Path
    import subprocess

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', help='Local private archive Git checkout containing the pinned commits')
    parser.add_argument('anchors', type=Path, help='Trusted first-publication anchors for one racing day')
    parser.add_argument('results', type=Path, help='Existing same-day settlement records')
    parser.add_argument('--closing-quotes', type=Path, help='Existing independently verified same-book closing quotes')
    parser.add_argument('--quote-summaries', type=Path, help='JSON array of allowed private v2 quote summaries')
    args = parser.parse_args()

    def read(commit, path):
        return subprocess.check_output(['git', '-C', args.archive, 'show', f'{commit}:{path}'])

    quotes = json.loads(args.closing_quotes.read_text()) if args.closing_quotes else []
    rows, groups = publication_scorecard(json.loads(args.anchors.read_text()), read,
                                         json.loads(args.results.read_text()), quotes,
                                         json.loads(args.quote_summaries.read_text()) if args.quote_summaries else [])
    print(json.dumps(dict(hypothetical=True, policy='first_verified_publication',
                          groups=groups, rows=rows), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
