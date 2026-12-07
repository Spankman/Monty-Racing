"""Provisional Intelligence — reversible selection-layer overlay (owner approval
#260 comments 7337768451 / 7337783540 / 7337795036, 2 December 2026).

Never modifies frozen engine output. For each race it derives a separately
identified `pi_probability` per runner:

    pi_i  ∝  p_i · exp(strength · Σ_s enabled_s · weight_s · x_{s,i})

renormalised within the race, where p_i is the unchanged frozen probability and
x_{s,i} ∈ {0, 1}. Unavailable or unverified inputs give x = 0 (neutral). Only
fields recorded in the forecast at capture (before T−1) are read; no
scheduled-off, settlement or post-capture data is consulted.

Rollback: set "enabled": false in operations/provisional_intelligence.json, or
MONTY_PROVISIONAL_INTELLIGENCE=off in the environment. Either restores the
baseline selection path exactly.
"""
from operations.kash_overlay import contributions

import json
import math
import os
import re
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name('provisional_intelligence.json')
SCHEMA = 'monty.provisional_intelligence.v1'
_CLASS_1_2 = re.compile(r'\b(?:CL|C|CLASS\s*)([12])\b', re.IGNORECASE)


def load_config(path=CONFIG_PATH):
    config = json.loads(Path(path).read_text())
    if config.get('schema') != SCHEMA:
        raise ValueError('Unexpected Provisional Intelligence config schema')
    return config


def active_config(config=None):
    """Return the config if the overlay is on, else None (baseline path)."""
    if os.environ.get('MONTY_PROVISIONAL_INTELLIGENCE', '').strip().lower() in ('off', '0', 'false', 'disabled'):
        return None
    config = load_config() if config is None else config
    return config if config.get('enabled') is True else None


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


# Each signal returns (x, evidence_text) or (0, reason) when unavailable.
def _class_1_2_roughie(race, row, spec):
    text = race.get('provider_race_class')
    if not isinstance(text, str) or not text.strip():
        return 0, 'race class unavailable — neutral'
    if not _finite(row.get('odds')) or row['odds'] < spec.get('min_odds', 10.0):
        return 0, 'below roughie odds scope'
    match = _CLASS_1_2.search(text)
    return (1, f'race class {text!r}') if match else (0, f'race class {text!r} not Class 1/2')


def _distance_roughie(race, row, spec):
    distance = race.get('provider_distance_m')
    if not _finite(distance):
        return 0, 'distance unavailable — neutral'
    if not _finite(row.get('odds')) or row['odds'] < spec.get('min_odds', 10.0):
        return 0, 'below roughie odds scope'
    low, high = spec['range_m']
    return (1, f'{distance:g}m in {low}-{high}m') if low <= distance <= high else (0, f'{distance:g}m outside band')


def _moderate_favourite(race, row, spec, *, favourite_odds):
    if not _finite(favourite_odds):
        return 0, 'favourite price unavailable — neutral'
    low, high = spec['favourite_odds_range']
    if not low <= favourite_odds <= high:
        return 0, f'favourite ${favourite_odds:.2f} outside range'
    return (1, f'non-favourite in race with moderate favourite ${favourite_odds:.2f}') if row['odds'] > favourite_odds else (0, 'is favourite')


def _small_field(race, row, spec):
    count = race.get('data_completeness', {}).get('active_runners')
    if type(count) is not int:
        return 0, 'field size unavailable — neutral'
    return (1, f'{count}-runner field') if count <= spec['max_runners'] else (0, f'{count}-runner field')


def _beaten_fav_step_up(race, row, spec):
    value = ((race.get('pi_runner_inputs') or {}).get(str(row['number'])) or {}).get('beaten_fav_step_up')
    if value is None:
        return 0, 'last-start favourite status unavailable — neutral'
    return (1, 'beaten last-start favourite stepping up >=200m') if value else (0, 'pattern absent')


def _drifter(race, row, spec):
    value = ((race.get('pi_runner_inputs') or {}).get(str(row['number'])) or {}).get('drifter')
    if value is None:
        return 0, 'no earlier Monty price today (or under 30 min ago) — neutral'
    return (1, 'price drifted 20%+ since Monty first saw it today') if value else (0, 'not drifting')


def _favourite_longshot(race, row, spec, *, book):
    """Bookmaker prices understate short-priced runners and overstate longshots (#454).

    x = log of the runner's normalised market probability; a positive weight
    tilts probability towards shorter-priced runners. Constant shifts cancel
    within the race, so only the price gaps between runners matter.
    """
    if not (_finite(book) and book > 0):
        return 0, 'market book unavailable — neutral'
    share = (1 / row['odds']) / book
    return math.log(share), f'market share {share:.1%}'


def _exchange_discount(race, row, spec):
    value = ((race.get('pi_runner_inputs') or {}).get(str(row['number'])) or {}).get('exchange_discount')
    if value is None:
        return 0, 'no matched Betfair exchange price — neutral'
    return (1, 'Betfair exchange rates it 25%+ below the bookmakers') if value else (0, 'exchange agrees')


def _unavailable(race, row, spec):
    return 0, spec.get('neutral_reason', 'input not verified before cutoff — neutral')


SIGNALS = {
    'class_1_2_roughie': _class_1_2_roughie,
    'distance_1200_1599_roughie': _distance_roughie,
    'moderate_favourite': _moderate_favourite,
    'small_field': _small_field,
    'beaten_fav_step_up': _beaten_fav_step_up,
    'drifter': _drifter,
    'exchange_discount': _exchange_discount,
    'favourite_longshot': _favourite_longshot,
    'market_discrepancy': _unavailable,
    'verified_prior_start': _unavailable,
}


def adjust(race, rows, config):
    """Return {number: dict(pi_probability, signals)} for a complete ranked field.

    `rows` are the frozen ranked runners (probability, odds). Raises nothing for
    missing optional inputs; returns None if the field itself is unusable.
    """
    if not rows or not all(_finite(r.get('probability')) and r['probability'] > 0 and _finite(r.get('odds')) for r in rows):
        return None
    strength = config.get('strength', 1.0)
    favourite_odds = min(r['odds'] for r in rows)
    book = sum(1 / r['odds'] for r in rows if r['odds'] > 1)
    scores, evidence = {}, {}
    for row in rows:
        total, applied = 0.0, []
        for name, spec in config['signals'].items():
            function = SIGNALS.get(name)
            if function is None:
                raise ValueError(f'Unknown Provisional Intelligence signal {name}')
            kwargs = (dict(favourite_odds=favourite_odds) if name == 'moderate_favourite'
                      else dict(book=book) if name == 'favourite_longshot' else {})
            x, why = function(race, row, spec, **kwargs)
            on = spec.get('enabled') is True
            contribution = strength * spec['weight'] * x if on else 0.0
            total += contribution
            if x:
                applied.append(dict(signal=name, enabled=on, weight=spec['weight'], contribution=contribution, evidence=why))
        number = str(row['number'])
        scores[number] = math.log(row['probability']) + total
        evidence[number] = applied
    kash = config.get('kash', {})
    if kash.get('enabled') is True:
        for number, adjustment in contributions(race, rows, scores, kash).items():
            scores[number] += adjustment
            evidence[number].append(dict(signal='kash_residual', enabled=True, weight=kash['weight'],
                                         contribution=adjustment, evidence='verified pre-race Kash residual'))
    peak = max(scores.values())
    norm = sum(math.exp(s - peak) for s in scores.values())
    return {n: dict(pi_probability=math.exp(s - peak) / norm, signals=evidence[n]) for n, s in scores.items()}


def stamp(config):
    return dict(schema=SCHEMA, version=config['version'], strength=config.get('strength', 1.0),
                enabled_signals={k: v['weight'] for k, v in config['signals'].items() if v.get('enabled') is True},
                **({'kash': dict(config['kash'])} if config.get('kash', {}).get('enabled') is True else {}),
                label='PROVISIONAL INTELLIGENCE — NOT AN APPROVED WAGER')
