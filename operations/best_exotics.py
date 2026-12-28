"""BEST EXOTICS and roughie pairings on the Smart Tipping Slip (owner 15 Dec 2026 19:03–19:04).

FROM 17 DEC 2026 (owner 09:15–09:16): best PROJECTED VALUE exotics in fields of 8+ (quinella) / 10+ (trifecta);
see VALUE_FROM below. The rules described next applied up to 16 Dec.

* BEST QUINELLA (one a day): a race whose top-rated runner is under $4 (the $4 progression says quinella), boxed
  with Monty's highest-rated runner priced $4–$10 in that race (value second leg). Among qualifying races, the
  highest chance of that pair filling first and second.
* BEST TRIFECTA (one a day, owner 19:20): a race whose top-rated runner is under $4; a 3-horse box of Monty's top
  two (any price) plus Monty's highest-rated other runner at $4 or more (Sweet Spot horse, or a roughie). Among qualifying races, the highest chance of those three filling the
  placings. Not the quinella race.
* Never in a Sweet Spot or roughie race. Ratings are the official blended V6 (V6 + tips + band).
* Roughie "paired with": the runner in the roughie's race with the best chance of finishing in the first two
  together with it (quinella / any two / same-race multi option). Shown under the roughie.

Chances use Harville from the official ratings: an assessment, not a dividend or a proven edge.
"""
from itertools import permutations

from operations.black_book_slip import clock

START = '2026-12-16'
SHORT = 4.0
SECOND_LEG = (4.0, 10.0)
# Owner 17 Dec 2026 09:15: no BEST EXOTICS in small fields ("too easy": they pay next to nothing, e.g. $2.50 quinella).
# Starters with a rating; from 17 Dec.
MIN_FIELD = dict(QUINELLA=8, TRIFECTA=10)
MIN_FIELD_FROM = '2026-12-17'
# Owner 17 Dec 2026 09:16: pick the best PROJECTED VALUE exotic, not just the likeliest. No TAB exotic prices are
# captured, so the dividend is projected from the market: Harville on the normalised TAB win prices gives the
# market's chance of each combination, and the projected tote dividend is (1 - takeout) / that chance. Monty's own
# Harville chance (official blended V6 ratings) x projected dividend = projected return per $1. A projection only:
# real pools differ (small pools, late money, rounding).
VALUE_FROM = '2026-12-17'
TAKEOUT = dict(QUINELLA=0.175, TRIFECTA=0.20)     # approximate TAB tote deductions
MIN_CHANCE = dict(QUINELLA=0.18, TRIFECTA=0.15)   # owner 09:16 "higher level of confidence"; quinella 18% because a
# <$4 + $4-$10 pair (owner's value-leg rule) rarely tops ~22% (17 Dec fields: best 20%)
# Owner 09:16: "a combination, best value and best chance of winning". Ranked by chance x projected return, i.e.
# Monty's chance it lands times the projected $ back per $1, so a likely box with fair value beats a long shot with
# big value, and of two equally likely boxes the better-value one wins.
CANDIDATES = 6                                     # legs chosen from Monty's top six rated, priced runners


def race_key(row):
    return str(row.get('country') or 'AU'), str(row['meeting']).casefold(), str(row['race'])


def latest_fields(runs, now, *, with_v7=True):
    """Each race's field from the newest capture at or before `now`, for races not yet started."""
    from operations.v7_form_ledger import enabled
    fields = {}
    for run in sorted(runs, key=lambda r: r.get('captured_at') or ''):
        capture = clock(run.get('captured_at'))
        if capture is None or capture > now:
            continue
        pool = run.get('pool') or {}
        for field in pool.get('black_book_fields', []):
            fields[race_key(field)] = field
        if with_v7 and enabled():
            for field in pool.get('v7_form_exotic_fields', []):
                if len(field['runners']) >= 4 and all(priced(row) for row in field['runners']):
                    fields[race_key(field)] = field
    out = {}
    for k, field in fields.items():
        start = clock(field.get('scheduled_start'))
        if start and start > now:
            runners = [r for r in field['runners'] if isinstance(r.get('probability'), (int, float))
                       and r['probability'] > 0]
            total = sum(r['probability'] for r in runners)
            if len(runners) >= 4 and total > 0:
                runners = [dict(r, p=r['probability'] / total) for r in runners]
                out[k] = dict(field, runners=sorted(runners, key=lambda r: (-r['p'], str(r['number']))))
    return out


def pair_chance(a, b):
    """Harville chance that a and b fill the first two places (either order)."""
    return a * b / (1 - a) + b * a / (1 - b) if a < 1 and b < 1 else 0.0


def trifecta_chance(ps):
    total = 0.0
    for x, y, z in permutations(ps, 3):
        if x < 1 and x + y < 1:
            total += x * (y / (1 - x)) * (z / (1 - x - y))
    return total


def priced(r):
    return isinstance(r.get('odds'), (int, float)) and r['odds'] > 1


def leg(r):
    return dict(number=r['number'], horse=r['horse'], odds=r.get('odds'), price_observed_at=r.get('price_observed_at'))


def market_probs(runners):
    """Normalised market win chance from the TAB fixed prices, or None if fewer than 80% of runners are priced."""
    prices = [r for r in runners if priced(r)]
    if len(prices) < 0.8 * len(runners):
        return None
    total = sum(1 / r['odds'] for r in prices)
    return {str(r['number']): (1 / r['odds']) / total for r in prices}


def order_chance(ps):
    """Harville chance of an exact finishing order for these win chances."""
    out, left = 1.0, 1.0
    for p in ps:
        if left <= p:
            return 0.0
        out *= p / left
        left -= p
    return out


def value_box(kind, legs, market):
    """(Monty chance, projected return per $1 staked) for a boxed quinella (2 legs) or trifecta (3 legs)."""
    take = TAKEOUT[kind]
    chance = back = 0.0
    orders = list(permutations(legs, len(legs)))
    for order in orders:
        mine = order_chance([r['p'] for r in order])
        theirs = order_chance([market[str(r['number'])] for r in order])
        chance += mine
        if theirs > 0:
            back += mine * (1 - take) / theirs
    if kind == 'QUINELLA':       # one $1 quinella covers both orders: dividend uses the pair chance
        theirs = sum(order_chance([market[str(r['number'])] for r in o]) for o in orders)
        back = chance * (1 - take) / theirs if theirs > 0 else 0.0
        stake = 1
    else:
        stake = len(orders)
    return chance, back / stake


def pick_value(fields, used, day):
    """Owner 17 Dec 09:16: the highest projected value quinella and trifecta (one each, different races)."""
    from itertools import combinations
    rows = dict(QUINELLA=[], TRIFECTA=[])
    # Owner 17 Dec 09:17: exotics may now share a race with a Sweet Spot or roughie pick (`used` is ignored).
    for k, f in fields.items():
        market = market_probs(f['runners'])
        if not market:
            continue
        top = [r for r in f['runners'] if priced(r) and str(r['number']) in market][:CANDIDATES]
        base = {x: f[x] for x in ('country', 'meeting', 'race', 'scheduled_start', 'model_version') if x in f}
        for kind, n in (('QUINELLA', 2), ('TRIFECTA', 3)):
            if len(f['runners']) < MIN_FIELD[kind]:
                continue
            for legs in combinations(top, n):
                odds = sorted(r['odds'] for r in legs)
                # Owner 15 Dec rule kept (re-stated 17 Dec 09:53): quinella = one runner under $4 boxed with a value
                # runner at $4-$10; trifecta = at least one leg at $4 or more.
                if kind == 'QUINELLA' and not (odds[0] < SHORT and SECOND_LEG[0] <= odds[1] <= SECOND_LEG[1]):
                    continue
                if kind == 'TRIFECTA' and odds[-1] < SECOND_LEG[0]:
                    continue
                chance, ret = value_box(kind, legs, market)
                if chance < MIN_CHANCE[kind]:
                    continue
                rows[kind].append(dict(base, kind=kind, combinations=1 if n == 2 else 6, legs=[leg(r) for r in legs],
                                       chance=round(chance, 4), projected_return=round(ret, 3),
                                       value=round(ret - 1, 3), score=round(chance * ret, 4)))
    best = lambda rs: max(rs, key=lambda r: (r['score'], r['chance']), default=None)
    q = best(rows['QUINELLA'])
    t = best([r for r in rows['TRIFECTA'] if not q or race_key(r) != race_key(q)])
    return [r for r in (q, t) if r]


def pick(fields, used, day=None):
    if day is not None and day >= VALUE_FROM:
        return pick_value(fields, used, day)
    quinellas, trifectas = [], []
    sized = day is None or day >= MIN_FIELD_FROM
    for k, f in fields.items():
        if k in used:
            continue
        starters = len(f['runners'])
        top = f['runners']
        if not all(priced(r) for r in top[:2]):
            continue
        base = {x: f[x] for x in ('country', 'meeting', 'race', 'scheduled_start', 'model_version') if x in f}
        if top[0]['odds'] < SHORT:
            second = next((r for r in top[1:] if priced(r) and SECOND_LEG[0] <= r['odds'] <= SECOND_LEG[1]), None)
            if second and (not sized or starters >= MIN_FIELD['QUINELLA']):
                quinellas.append(dict(base, kind='QUINELLA', combinations=1, legs=[leg(top[0]), leg(second)],
                                      chance=round(pair_chance(top[0]['p'], second['p']), 4)))
            # Owner 15 Dec 19:20: Monty's top two (any price) + Monty's best-rated other runner at $4 or more
            # (a Sweet Spot horse, or a roughie if Monty rates it higher). Race chosen by #1 under $4.
            third = next((r for r in top[2:] if priced(r) and r['odds'] >= SECOND_LEG[0]), None)
            if third and (not sized or starters >= MIN_FIELD['TRIFECTA']):
                legs = [top[0], top[1], third]
                trifectas.append(dict(base, kind='TRIFECTA', combinations=6, legs=[leg(r) for r in legs],
                                      chance=round(trifecta_chance([r['p'] for r in legs]), 4)))
    best = lambda rows: max(rows, key=lambda r: (r['chance'], -float(r['legs'][0]['odds'])), default=None)
    q = best(quinellas)
    t = best([r for r in trifectas if not q or race_key(r) != race_key(q)])
    return [r for r in (q, t) if r]


def partner(field, number):
    runners = field['runners']
    me = next((r for r in runners if str(r['number']) == str(number)), None)
    if not me:
        return None
    others = [r for r in runners if r is not me and priced(r)]
    best = max(others, key=lambda r: (pair_chance(me['p'], r['p']), -r['odds']), default=None)
    return dict(leg(best), chance=round(pair_chance(me['p'], best['p']), 4)) if best else None


def attach(day, runs, now, merged, view):
    if day < START:
        return
    fields = latest_fields(runs, now)
    used = set()
    for row in merged.get('sweet_spot', []) + merged.get('roughies', []):
        used.add(race_key(row))
    merged['best_exotics'] = view['best_exotics'] = pick(fields, used, day)
    v6_fields = latest_fields(runs, now, with_v7=False) if any(
        field.get('model_version') == 'V7' for field in fields.values()) else fields
    for rows in (merged.get('roughies', []), view.get('daily_ruffies', [])):
        for row in rows:
            field = (fields if row.get('model_version') == 'V7' else v6_fields).get(race_key(row))
            mate = partner(field, row['number']) if field else None
            if mate:
                row['paired_with'] = mate


def first_of_day(runs):
    """Owner's slip is cumulative: published exotics stay; never swapped.

    Up to 16 Dec: the first quinella and trifecta of the day only. From 17 Dec (owner 09:39, after the value rule
    went live mid-morning): every distinct exotic published by a run stays, and a later run ADDS its pick when it
    is a different race (as roughies do), so a new value pick is never hidden behind an earlier one."""
    out = {}
    for run in runs:
        for row in run.get('best_exotics') or []:
            key = row['kind'] if not isinstance(row.get('value'), (int, float)) else (row['kind'], race_key(row))
            out.setdefault(key, row)
    order = {'QUINELLA': 0, 'TRIFECTA': 1}
    return sorted(out.values(), key=lambda r: order.get(r['kind'], 2))


def exotic_arrow(row):
    """Owner 22 Dec: confidence arrow for a value exotic. ↑ value +20% or better with chance above the floor;
    ↓ value below 0% (still published: a thin day's best beats nothing); → otherwise. Blank for older rows."""
    value, chance = row.get('value'), row.get('chance')
    if not isinstance(value, (int, float)) or not isinstance(chance, (int, float)):
        return ''
    if value < 0:
        return '↓'
    if value >= 0.20 and chance > MIN_CHANCE.get(row['kind'], 1.0):
        return '↑'
    return '→'


def label(row):
    stake = '$1' if row['combinations'] == 1 else f"${row['combinations']} ({row['combinations']} × $1)"
    value = (f" · {row['chance'] * 100:.0f}% chance · value {row['value'] * 100:+.0f}%"
             if isinstance(row.get('value'), (int, float)) else '')
    research = ' · V7 research' if row.get('model_version') == 'V7' else ''
    return f"BEST {row['kind']} · {'2' if row['kind'] == 'QUINELLA' else '3'}-horse box · {stake}{value}{research}"


def pair_note(row):
    mate = row.get('paired_with')
    if not mate:
        return ''
    odds = f" ${mate['odds']:.2f}" if isinstance(mate.get('odds'), (int, float)) else ''
    return f"Pair with {mate['number']}. {mate['horse']}{odds} (Q / A2 / SRM)"
