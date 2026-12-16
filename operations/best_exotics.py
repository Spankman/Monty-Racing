"""BEST EXOTICS and roughie pairings on the Smart Tipping Slip (owner 15 Dec 2026 19:03–19:04).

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


def race_key(row):
    return str(row.get('country') or 'AU'), str(row['meeting']).casefold(), str(row['race'])


def latest_fields(runs, now):
    """Each race's field from the newest capture at or before `now`, for races not yet started."""
    fields = {}
    for run in sorted(runs, key=lambda r: r.get('captured_at') or ''):
        capture = clock(run.get('captured_at'))
        if capture is None or capture > now:
            continue
        for field in (run.get('pool') or {}).get('black_book_fields', []):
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


def pick(fields, used, day=None):
    quinellas, trifectas = [], []
    sized = day is None or day >= MIN_FIELD_FROM
    for k, f in fields.items():
        if k in used:
            continue
        starters = len(f['runners'])
        top = f['runners']
        if not all(priced(r) for r in top[:2]):
            continue
        base = {x: f[x] for x in ('country', 'meeting', 'race', 'scheduled_start')}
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
    for rows in (merged.get('roughies', []), view.get('daily_ruffies', [])):
        for row in rows:
            field = fields.get(race_key(row))
            mate = partner(field, row['number']) if field else None
            if mate:
                row['paired_with'] = mate


def first_of_day(runs):
    """Owner's slip is cumulative: the first published quinella and trifecta of the day stay; never swapped."""
    out = {}
    for run in runs:
        for row in run.get('best_exotics') or []:
            out.setdefault(row['kind'], row)
    return [out[k] for k in ('QUINELLA', 'TRIFECTA') if k in out]


def label(row):
    stake = '$1' if row['combinations'] == 1 else f"${row['combinations']} ({row['combinations']} × $1)"
    return f"BEST {row['kind']} · {'2' if row['kind'] == 'QUINELLA' else '3'}-horse box · {stake}"


def pair_note(row):
    mate = row.get('paired_with')
    if not mate:
        return ''
    odds = f" ${mate['odds']:.2f}" if isinstance(mate.get('odds'), (int, float)) else ''
    return f"Pair with {mate['number']}. {mate['horse']}{odds} (Q / A2 / SRM)"
