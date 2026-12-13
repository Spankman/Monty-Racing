"""Presentation-only daily best bets from existing frozen model outputs."""
import math

from monty_single_race_ladder import price_ladder
from operations.market_integrity import refresh


def race_key(race):
    return race['country'], race['meeting'].casefold(), str(race['race'])


def select(forecast, version, now, *, intelligence=True):
    return {race_key(row): row for row in pick_best_bets(candidate_pool(forecast, version, now, intelligence=intelligence).values())}


def best_bet_rank(row):
    score = row.get('provisional_intelligence', {}).get('pi_probability', row['probability'])
    return (-score, row['country'], row['meeting'].casefold(), int(row['race']))


TIE_DECIMALS = 4      # documented rating precision: probability / Ruffy Score equal to 4 decimal places is a tie
MINIMUM = 3


def tie_score(score):
    """Ratings equal to TIE_DECIMALS decimal places are equal (no other rounding is applied to scores)."""
    return round(score, TIE_DECIMALS)


def tied_groups(ranked, score, *, minimum=MINIMUM):
    """Owner 12 Dec national selection rule: take whole equal-rating groups from the top, in order, and stop as soon
    as at least MINIMUM are selected. `ranked` is already ordered best first; `score(row)` gives the rating."""
    chosen, i = [], 0
    while i < len(ranked) and len(chosen) < minimum:
        level = tie_score(score(ranked[i]))
        while i < len(ranked) and tie_score(score(ranked[i])) == level:
            chosen.append(ranked[i])
            i += 1
    return chosen


SWEET_SPOT = (4.0, 10.0)    # owner 12 Dec: Sweet Spot ticket, best bets whose top-rated runner pays $4 to $10 inclusive


def pick_sweet_spot(rows):
    """Owner 12 Dec Sweet Spot ticket: best-bet candidates (each race's top-rated runner) priced $4-$10 inclusive,
    ranked nationally by estimated winning probability; whole tied groups until at least three, then stop.
    A standalone WIN assessment; independent of the main best bets and roughies."""
    low, high = SWEET_SPOT
    eligible = [row for row in rows if isinstance(row.get('odds'), (int, float)) and low <= row['odds'] <= high]
    ranked = sorted(eligible, key=best_bet_rank)
    return [dict(row, daily_rank=i, sweet_spot=True) for i, row in
            enumerate(tied_groups(ranked, lambda row: -best_bet_rank(row)[0]), 1)]


SWEET_SPOT_MINIMUM_THREE_DATE = '2026-12-14'


def pick_sweet_spot_minimum_three(rows):
    """Owner #748. Admit whole price levels until the pool can fill three."""
    low, high = SWEET_SPOT
    eligible = [row for row in rows if type(row.get('odds')) in (int, float)
                and math.isfinite(row['odds']) and 1 < row['odds'] <= high]
    standard = [r for r in eligible if r['odds'] >= low]
    lower = [r for r in eligible if r['odds'] < low]
    missing = max(0, MINIMUM - len(standard))
    threshold = low
    relaxed = []
    if missing and lower:
        prices = sorted((r['odds'] for r in lower), reverse=True)
        threshold = prices[min(missing, len(prices)) - 1]
        admitted = sorted((r for r in lower if r['odds'] >= threshold), key=_frozen_sweet_rank)
        relaxed = tied_groups(admitted, lambda r: r['probability'], minimum=missing)
    marked = [dict(r, sweet_spot_tier=tier, sweet_spot_minimum_odds=threshold)
              for tier, group in (('STANDARD', standard), ('RELAXED', relaxed)) for r in group]
    return [dict(r, daily_rank=i, sweet_spot=True) for i, r in
            enumerate(sorted(marked, key=_frozen_sweet_rank), 1)]


def _frozen_sweet_rank(row):
    return (-row['probability'], row['country'], row['meeting'].casefold(), int(row['race']))


def pick_best_bets(rows):
    """Owner 12 Dec: rank nationally by estimated winning probability; whole tied groups until at least three.
    Standard/relaxed classification is kept as a label only (it no longer decides inclusion)."""
    ranked = sorted(rows, key=best_bet_rank)
    selected = tied_groups(ranked, lambda row: -best_bet_rank(row)[0])
    return [dict(row, daily_rank=i) for i, row in enumerate(selected, 1)]


def candidate_pool(forecast, version, now, *, intelligence=True, top_rated=False):
    """Every eligible daily best-bet candidate (one per race, before selection), keyed by race."""
    from monty_operations import selectable
    from operations.provisional_intelligence import active_config, adjust, stamp

    config = active_config() if intelligence else None

    candidates = {}
    for race in forecast.get('races', []):
        if race.get('single_race_assessment') or not selectable(race, now):
            continue
        model = race['models'].get(version, {})
        market = model.get('market_integrity') or race.get('market_integrity') or {}
        if (model.get('status') != 'SCORED' or not market.get('complete_price_vector')
                or not market.get('oldest_quote_at') or not isinstance(market.get('warnings'), list)
                or set(refresh(market, now)['warnings']) - {'independent_field_unverified', 'stale_price', 'capture_stale_or_future'}):
            continue
        ranked = model.get('ranked_runners', [])
        if (len(ranked) < 2 or len(ranked) != race.get('data_completeness', {}).get('active_runners')
                or len({str(row['number']) for row in ranked}) != len(ranked)
                or len({row.get('bookmaker') for row in ranked}) != 1
                or not all(row.get('bookmaker') and type(row.get('odds')) in (int, float)
                           and type(row.get('probability')) in (int, float) and math.isfinite(row['odds']) and row['odds'] > 1
                           and math.isfinite(row['probability']) and 0 < row['probability'] <= 1
                           for row in ranked)
                or not math.isclose(sum(row['probability'] for row in ranked), 1, abs_tol=1e-6)):
            continue
        standard = {str(row['number']) for row in model.get('best_bets', [])}
        ranked = sorted(ranked, key=lambda row: -row['probability'])
        primary = ranked[0] if top_rated else next((row for row in ranked if str(row['number']) in standard), ranked[0])
        overlay = adjust(race, ranked, config) if config else None
        baseline_primary = str(primary['number'])
        if overlay and str(primary['number']) not in standard:
            # Standard qualifiers are never displaced; relaxed leaders may be.
            primary = max(ranked, key=lambda row: (overlay[str(row['number'])]['pi_probability'], row['probability']))
        ladder = (dict(bet_type='WIN', selections=[primary]) if top_rated else
                  price_ladder([primary] + [row for row in ranked if row is not primary], short_price=4.0))
        kind = 'WIN' if ladder['bet_type'] == 'BB' else ladder['bet_type']
        favourite = min(ranked, key=lambda row: row['odds'])
        candidate = dict(country=race['country'], meeting=race['meeting'], race=str(race['race']),
                         model_version=version, primary_number=str(primary['number']),
                         probability=primary['probability'], odds=primary['odds'],
                         qualification='STANDARD' if str(primary['number']) in standard else 'RELAXED',
                         assessment_type=kind, selections=ladder['selections'],
                         market_favourite_number=str(favourite['number']),
                         market_favourite_odds=favourite['odds'],
                         market_favourite_probability=favourite.get('market_probability'),
                         scheduled_start=race.get('scheduled_start'),
                         price_observed_at=race.get('price_observed_at') or race.get('captured_at'),
                         actual_wager=False)
        if overlay:
            candidate['provisional_intelligence'] = dict(
                stamp(config), baseline_primary_number=baseline_primary,
                primary_changed=baseline_primary != str(primary['number']),
                pi_probability=overlay[str(primary['number'])]['pi_probability'],
                signals=overlay[str(primary['number'])]['signals'])
        key = race_key(race)
        if key in candidates and candidates[key] != candidate:
            raise ValueError('Conflicting daily best-bet race')
        candidates[key] = candidate
    return candidates


def annotate(result, candidate):
    result = dict(result, daily_best_bet=candidate,
                  progression_bet_type=candidate['assessment_type'],
                  ordered_selections=candidate['selections'])
    if result.get('diagnostic_assessment'):
        result['diagnostic_assessment'] = dict(result['diagnostic_assessment'],
            ordered_selections=candidate['selections'],
            progression_bet_type=candidate['assessment_type'])
    return result


def label(candidate):
    tier = 'STANDARD QUALIFIER' if candidate['qualification'] == 'STANDARD' else 'RELAXED PROVISIONAL'
    engine = 'V7 RESEARCH ONLY' if candidate['model_version'] == 'V7' else 'V6'
    text = f"Daily best-bet rank {candidate['daily_rank']} · {tier} · {engine} · assessment"
    overlay = candidate.get('provisional_intelligence')
    if overlay:
        used = ', '.join(s['signal'] for s in overlay['signals'] if s['enabled']) or 'no signal applied'
        text += f" · {overlay['version']} ({used})"
    return text
