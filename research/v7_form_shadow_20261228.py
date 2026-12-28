"""V7 admission research: compare frozen market-form challengers with untouched engines."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import csv
import gzip
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from zoneinfo import ZoneInfo

REVISION = 'V7-FORM-SHADOW-20261228.1'
PIN = '0f1b27ddfd5e97579f5b316c12bfaf65e48c54a0'
ROOT = 'ledger/research/v7-form-shadow'
MAX_AGE = timedelta(seconds=300)
WRITE_MARGIN = timedelta(seconds=120)
MARKET_POWER = 1.0186172820354258
# Frozen pass-2 development fits. No band-specific fit and no V7 coefficient.
FACTORS = {
    'prep': (1.0186309645223357, {'first': -0.0016495525557205409,
                                  'second': 0.006427070243438149, 'third': -0.005538784864321269}),
    'distance': (1.0189881428399643, {'down': 0.01628958337350289, 'up': -0.0040761314065451085}),
    'class': (1.018746727134549, {'drop': 0.02373773892801315, 'rise': 0.033751747507801105}),
}
BANDS = ('short', 'sweet_proxy', 'longshot_proxy')
FIRST = date(2026, 12, 1)


def number(raw):
    try:
        x = float(raw)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def stamp(raw):
    try:
        value = datetime.fromisoformat(raw)
        return value if value.tzinfo else None
    except (TypeError, ValueError):
        return None


def band(price):
    return BANDS[0 if price < 4 else 1 if price < 10 else 2]


def field(rows):
    if len(rows) < 3 or any(number(row.get('field_size')) != len(rows) for row in rows):
        return None, 'incomplete_field'
    numbers = [number(row.get('number')) for row in rows]
    if (any(n is None or n <= 0 or not n.is_integer() for n in numbers)
            or len(set(numbers)) != len(rows) or any(not row.get('horse') for row in rows)):
        return None, 'runner_identity'
    sources = {row.get(col) for row in rows for col in ('market_source', 'v6_source', 'v7_source')}
    if len(sources) != 1 or not next(iter(sources)):
        return None, 'unmatched_forecasts'
    clocks = {name: {stamp(row.get(name)) for row in rows}
              for name in ('start_time', 'price_time', 'identity_time', 'v6_time', 'v7_time')}
    if any(len(values) != 1 or None in values for values in clocks.values()):
        return None, 'missing_or_mixed_clocks'
    start, quote, captured, v6_at, scored = (next(iter(values)) for values in clocks.values())
    if not quote <= captured <= scored < start or v6_at != scored or scored - quote > MAX_AGE:
        return None, 'incompatible_price_clock'
    odds = [number(row.get('odds')) for row in rows]
    engines = {version: [number(row.get(f'{version}_probability')) for row in rows]
               for version in ('v6', 'v7')}
    if any(value is None or value <= 1 for value in odds):
        return None, 'invalid_price'
    if any(any(value is None or not 0 < value <= 1 for value in p)
           or not math.isclose(sum(p), 1, abs_tol=0.005) for p in engines.values()):
        return None, 'invalid_model_vectors'
    return (numbers, odds, engines, start, quote, scored, next(iter(sources))), None


def tags(row, scored):
    as_of = stamp(row.get('form_time'))
    if not row.get('form_source') or not as_of or as_of > scored:
        return {}, False
    gap = number(row.get('days_since_last'))
    stage_raw = number(row.get('prep_stage'))
    prior = row.get('last5_positions') or []
    if isinstance(prior, str):
        prior = json.loads(prior)
    prep = None
    if gap is not None and gap > 0:
        if stage_raw in (1, 2, 3) and (stage_raw == 1) == (gap >= 60):
            prep = ('first', 'second', 'third')[int(stage_raw) - 1]
        elif stage_raw is None and len(prior) >= 3 and gap < 60:
            prep = 'fit'
    distance = number(row.get('distance_change_m'))
    distance_tag = None if distance is None else 'down' if distance <= -200 else 'up' if distance >= 200 else 'small'
    benchmark = number(row.get('class_change'))
    class_tag = None if benchmark is None else 'drop' if benchmark < 0 else 'rise' if benchmark > 0 else 'same'
    return {'prep': prep, 'distance': distance_tag, 'class': class_tag}, True


def normalised(scores):
    offset = max(scores)
    terms = [math.exp(x - offset) for x in scores]
    total = sum(terms)
    return [x / total for x in terms]


def evaluate(rows, factors):
    metadata, reason = field(rows)
    if reason:
        return None, reason
    numbers, odds, engines, start, quote, scored, source = metadata
    assessed = [tags(row, scored) for row in rows]
    probabilities = dict(engines)
    log_prices = [-math.log(price) for price in odds]
    probabilities['price'] = normalised([MARKET_POWER * x for x in log_prices])
    coverage = {name: sum(v.get(name) is not None for v, _ in assessed) for name in factors}
    for name in factors:
        if not coverage[name]:
            continue
        power, coefficients = FACTORS[name]
        probabilities[name] = normalised([power * x + coefficients.get(v.get(name), 0)
                                          for x, (v, _) in zip(log_prices, assessed)])
    picks = {}
    for category in BANDS:
        indices = [i for i, price in enumerate(odds) if band(price) == category]
        if indices:
            picks[category] = {name: int(numbers[max(indices, key=lambda i: (p[i], -numbers[i]))])
                               for name, p in probabilities.items()}
    return dict(start_time=start.isoformat(), price_time=quote.isoformat(), generated_at=scored.isoformat(),
                forecast_source=source, runners=[dict(number=int(n), horse=r['horse'], odds=o,
                    form_source=r.get('form_source') if known else None,
                    form_time=r.get('form_time') if known else None)
                    for n, o, r, (_, known) in zip(numbers, odds, rows, assessed)],
                factors_known=coverage, probabilities=probabilities, picks_by_band=picks), None


def read_day(path, day):
    if day < FIRST or path.name != f'{day:%Y-%m}.csv.gz' or path.is_symlink():
        raise ValueError('inadmissible_live_partition')
    grouped = defaultdict(list)
    with gzip.open(path, 'rt', encoding='utf-8', newline='') as fh:
        for row in csv.DictReader(fh):
            if row.get('date') == day.isoformat() and row.get('period') in ('', 'live', None) and row.get('country') == 'AU':
                grouped[(row['meeting'], row['race'])].append(row)
    return dict(grouped)


def audit(grouped):
    counts = Counter()
    coverage = {name: Counter() for name in FACTORS}
    for rows in grouped.values():
        counts['races'] += 1
        counts['runners'] += len(rows)
        for row in rows:
            at = stamp(row.get('v7_time'))
            values, _ = tags(row, at) if at else ({}, False)
            for name, value in values.items():
                if value is not None:
                    coverage[name]['as_of_runner_rows'] += 1
        result, reason = evaluate(rows, FACTORS)
        if reason:
            counts[reason] += 1
            continue
        counts['matched_eligible_races'] += 1
        for name, n in result['factors_known'].items():
            coverage[name]['matched_runners'] += n
            if n:
                coverage[name]['matched_races'] += 1
                for category, picks in result['picks_by_band'].items():
                    coverage[name][f'{category}_compared_races'] += 1
                    coverage[name][f'{category}_changed_vs_price'] += picks[name] != picks['price']
    return dict(counts=dict(counts), factors={name: dict(c) for name, c in coverage.items()})


def prospective_packet(rows, now, factors, bookmaker_quotes):
    """Build a sidecar only for paired, fresh, original named-bookmaker fields.

    The caller supplies original quote evidence keyed by saddlecloth. This
    never edits the forecast and never adds a market-fit slope to native V7.
    """
    if not factors or set(factors) - FACTORS.keys() or now.tzinfo is None:
        return None
    result, _ = evaluate(rows, factors)
    if result is None:
        return None
    start, quote, scored = (stamp(result[k]) for k in ('start_time', 'price_time', 'generated_at'))
    if not scored <= now < start - WRITE_MARGIN or now - quote > MAX_AGE:
        return None
    books = set()
    for row in result['runners']:
        evidence = bookmaker_quotes.get(row['number']) or {}
        book = evidence.get('bookmaker')
        if (not isinstance(book, str) or not book.strip()
                or number(evidence.get('odds')) != row['odds'] or stamp(evidence.get('observed_at')) != quote
                or evidence.get('forecast_source') != result['forecast_source']):
            return None
        books.add(book.casefold())
    if len(books) != 1 or not any(result['factors_known'].values()):
        return None
    identities = {tuple(row.get(k) for k in ('date', 'country', 'meeting', 'race')) for row in rows}
    if len(identities) != 1:
        return None
    race = next(iter(identities))
    if not all(race) or race[1] != 'AU' or not FIRST.isoformat() <= race[0] <= now.astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat():
        return None
    return dict(result, revision=REVISION, generated_shadow_at=now.isoformat(), bookmaker=next(iter(books)),
                race_identity=race, publication_check='verify private Git commit timestamp before scheduled start')


def archive_packet(packet, sink):
    """Store immutable research only. Receipt and git clock must agree for settlement."""
    now = datetime.now(timezone.utc)
    if (packet.get('revision') != REVISION or now >= stamp(packet['start_time']) - WRITE_MARGIN
            or now - stamp(packet['price_time']) > MAX_AGE):
        return None
    forecast_key = json.dumps([packet['forecast_source'], packet['start_time'],
                               packet.get('race_identity'), [r['number'] for r in packet['runners']]])
    if not packet.get('race_identity'):
        return None
    key = sha256(forecast_key.encode()).hexdigest()
    path = f'{ROOT}/{REVISION}/{key}.json'
    return sink.commit({path: json.dumps(packet, sort_keys=True, allow_nan=False).encode()},
                       create_only=(path,), retries=0, message='Private V7 form shadow prediction [skip ci]')


def settle_packet(packet, result, committed_at):
    """Paired research settlement from a verified final roster and Git publication clock."""
    start = stamp(packet.get('start_time'))
    seen = stamp(packet.get('generated_shadow_at'))
    observed = stamp(packet.get('price_time'))
    if (packet.get('revision') != REVISION or not all((start, seen, observed, committed_at))
            or not observed <= seen <= committed_at < start or committed_at - observed > MAX_AGE
            or list(result.get('race_identity') or ()) != list(packet.get('race_identity') or ())
            or result.get('status') != 'final'):
        return None
    runners = packet['runners']
    actual = result.get('runners') or []
    declared = {(r['number'], r['horse']) for r in runners}
    roster = {(r['number'], r['horse']) for r in actual}
    if (declared != roster or len(actual) != len(roster)
            or any(r.get('scratched') is not False or (number(r.get('position')) or 0) <= 0 for r in actual)):
        return None
    winners = [r['number'] for r in actual if number(r['position']) == 1]
    if len(winners) != 1:
        return None
    winner = winners[0]
    prices = {r['number']: r['odds'] for r in runners}
    index = next(i for i, row in enumerate(runners) if row['number'] == winner)
    logloss = {name: -math.log(probabilities[index]) for name, probabilities in packet['probabilities'].items()}
    # Hypothetical returns at the identical witnessed live quote, level stakes.
    returns = {band: {name: prices[pick] - 1 if pick == winner else -1
                      for name, pick in picks.items()} for band, picks in packet['picks_by_band'].items()}
    return dict(revision=REVISION, published_at=committed_at.isoformat(), logloss=logloss,
                gross_quote_returns=returns, quote_basis='captured_named_bookmaker', hypothetical=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ledger', type=Path)
    parser.add_argument('day', type=date.fromisoformat)
    parser.add_argument('summary', type=Path)
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Private archive audit requires GitHub Actions')
    report = audit(read_day(args.ledger, args.day))
    from operations.private_delivery import Sink
    output = f'{ROOT}/{REVISION}/availability-{args.day}.json'
    report.update(date=args.day.isoformat(), archive_pin=PIN, revision=REVISION)
    Sink().commit({output: json.dumps(report, sort_keys=True, indent=2).encode()},
                  create_only=(output,), message='Private V7 form shadow availability [skip ci]')
    summary = ('Cody — V7 form shadow retained-input audit (no activation).\n\n```json\n'
               + json.dumps(report, sort_keys=True, indent=2) + '\n```\n')
    args.summary.write_text(summary)
    print(summary)


if __name__ == '__main__':
    main()
