"""A Sweet Spot, roughie and exotic for every race Monty rates (owner 2 Jan 2027: always fill the one-race screen).

For the one-race screen only. Saved in the private race index as `picks`, beside each engine's own rating of the race.
Every one carries the low confidence arrow (owner: "if we've had to go that far back to find one").
They never reach the RMA slip, its ledgers or the scorecard, and change no rating.

* sweet: the engine's highest-rated runner at $4 to $10.
* roughie: its highest-rated runner at $10 or more. A roughie the engine itself named is used before this one.
* exotic: the box the existing $4 progression gives for the race. Where that says WIN only, the top three as a trifecta.
"""
from itertools import permutations

from operations.best_exotics import TAKEOUT, market_probs, order_chance, value_box

KINDS = {'QUINELLA BOXED': ('QUINELLA', 2), 'TRIFECTA BOXED': ('TRIFECTA', 3), 'FIRST FOUR BOXED': ('FIRST FOUR', 4)}
LOW, HIGH = 4.0, 10.0
ARROW = '↓'


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _runner(row):
    return {k: row[k] for k in ('number', 'horse', 'odds', 'probability', 'market_probability') if row.get(k) is not None}


def race_picks(result):
    """{'sweet', 'roughie', 'exotic'} from one engine's scored race, before WIN-only trimming. Missing ones are left out."""
    if not isinstance(result, dict) or result.get('status') != 'SCORED':
        return {}
    field = [r for r in result.get('ranked_runners') or [] if isinstance(r, dict) and _number(r.get('odds')) and r['odds'] > 1
             and _number(r.get('probability')) and 0 < r['probability'] < 1]
    field.sort(key=lambda r: -r['probability'])
    out = {}
    sweet = next((r for r in field if LOW <= r['odds'] <= HIGH), None)
    roughie = next((r for r in field if r['odds'] >= HIGH and r is not sweet), None)
    if sweet:
        out['sweet'] = _runner(sweet)
    if roughie:
        out['roughie'] = _runner(roughie)
    exotic = _exotic(result, field)
    if exotic:
        out['exotic'] = exotic
    return {kind: dict(pick, arrow=ARROW) for kind, pick in out.items()}


def best_arrows(models):
    """{engine: arrow} for each engine's top pick, from whether V6 and V7 rate it above the market (owner 2 Jan 2027).

    ↑ both engines pick it and both rate it above the market. ↓ neither rates it above the market. → anything else.
    Before this every V6 best bet showed →, and V7's showed nothing. The rule is a judgement, not fitted to results.
    """
    scored = {name: [r for r in result.get('ranked_runners') or [] if isinstance(r, dict)] for name, result in (models or {}).items()
              if name in ('V6', 'V7') and isinstance(result, dict) and result.get('status') == 'SCORED'}
    tops = {name: str((models[name].get('ordered_selections') or [{}])[0].get('number')) for name in scored}
    out = {}
    for name, number in tops.items():
        rated = [r for field in scored.values() for r in field if str(r.get('number')) == number
                 and _number(r.get('probability')) and _number(r.get('market_probability'))]
        if not rated:
            continue
        above = sum(r['probability'] > r['market_probability'] for r in rated)
        both = len(rated) == 2 and len(tops) == 2 and set(tops.values()) == {number}
        out[name] = '↑' if both and above == 2 else '↓' if above == 0 else '→'
    return out


def _exotic(result, field):
    kind, size = KINDS.get(str(result.get('progression_bet_type') or '').upper(), ('TRIFECTA', 3))
    by = {str(r['number']): r for r in field}
    legs = [by.get(str(s.get('number'))) for s in result.get('ordered_selections') or []]
    if len(legs) != size or None in legs:
        kind, size, legs = 'TRIFECTA', 3, field[:3]
    if len(field) <= size or len(legs) != size:
        return None                                   # no exotic when the box would be the whole field
    total = sum(r['probability'] for r in field)
    legs = [dict(r, p=r['probability'] / total) for r in legs]
    out = dict(kind=kind, legs=[{k: r[k] for k in ('number', 'horse', 'odds')} for r in legs],
               chance=round(sum(order_chance([r['p'] for r in order]) for order in permutations(legs)), 4))
    market = market_probs(field)
    if market and kind in TAKEOUT:
        out['value'] = round(value_box(kind, legs, market)[1] - 1, 3)
    return out
