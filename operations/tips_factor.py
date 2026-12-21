"""Expert tips as a simple form factor in V7 research (owner 14 Dec 2026: count the tips, a little weight, no
tipster ranking). Shadow only: V6 stays frozen and official; nothing here changes a slip.

For each race: V7 runner probabilities from the latest assessment made before the jump, tip share = tips on
the horse / tips in the race (only tips published before the jump), blended = (1 - W) * V7 + W * tip share.
The top pick of V6, V7 and V7+tips is recorded and settled with the scorecard's own results (no extra calls).
"""
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

WEIGHT = 0.10


def when(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def load_tips(root, day):
    """Every tip row captured for `day` (any capture folder), from a checkout of the expert-research branch."""
    rows = []
    for path in sorted(Path(root).glob('feeds/*/*/tips.json')):
        try:
            rows += [r for r in json.loads(path.read_text()).get('rows', []) if r.get('date') == str(day)]
        except (ValueError, OSError):
            continue
    return rows


def runners(engine):
    out = {}
    for r in (engine or {}).get('ranked_runners') or []:
        try:
            out[int(r['number'])] = dict(p=float(r['probability']), odds=r.get('odds'), horse=r.get('horse'),
                                         p_pure=float(r.get('probability_v6_pure', r['probability'])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def latest_before_start(forecasts):
    """{(meeting.lower(), race): race record}: the newest assessment captured before its scheduled start."""
    best = {}
    for forecast in forecasts:
        for race in forecast.get('races') or []:
            try:
                start, seen = when(race['scheduled_start']), when(race['captured_at'])
            except (KeyError, ValueError):
                continue
            if seen >= start:
                continue
            key = (str(race['meeting']).lower(), int(race['race']))
            if key not in best or seen > when(best[key]['captured_at']):
                best[key] = race
    return best


def top(probabilities):
    return max(probabilities, key=lambda n: (probabilities[n], -n)) if probabilities else None


def price(r):
    return r['odds'] if isinstance(r.get('odds'), (int, float)) and r['odds'] > 1 else 999.0


def top3(race, pure, counted, total, v6, day):
    """Owner 15 Dec 14:36: first, second and third of the tip consensus, of Monty's live rating
    (V6 + tips + $6–$7.99 band) and of the market (shortest prices). Ties: shorter price, then lower number."""
    from operations import sweet_band, tips_blend
    w_tip = tips_blend.policy().get('v6_weight', 0.0) if total else 0.0
    band = sweet_band.shares([dict(number=n, odds=r.get('odds')) for n, r in v6.items()])
    w_band = sweet_band.weight_for(day) if band else 0.0
    monty = {n: (1 - w_tip - w_band) * p + (w_tip * counted.get(n, 0) / total if total else 0.0)
             + w_band * band.get(n, 0.0) for n, p in pure.items()}
    order = lambda score: [n for n in sorted(score, key=lambda n: (-score[n], price(v6[n]), n))][:3]
    return dict(consensus_top3=order({n: c for n, c in counted.items() if c > 0}),
                monty_top3=order(monty), market_top3=order({n: -price(r) for n, r in v6.items()}))


def build(day, forecasts, tip_rows, weight=WEIGHT):
    from operations.tip_feeds_parse import dedupe
    tips = defaultdict(lambda: defaultdict(int))
    races = latest_before_start(forecasts)
    for row in dedupe(tip_rows):
        key = (row['meeting'].lower(), int(row['race']))
        race = races.get(key)
        if race is None:
            continue
        # Astra audit #13: only tips published AND captured before the assessment's prices count (not up to the jump).
        cutoff = when(race.get('captured_at') or race['scheduled_start'])
        acquired = row.get('captured_at')
        if (when(row['published_at']) < cutoff and when(row['published_at']) < when(race['scheduled_start'])
                and (not acquired or when(acquired) <= cutoff)):
            tips[key][int(row['number'])] += 1
    out = []
    for key, race in sorted(races.items()):
        v7, v6 = runners(race['models'].get('V7')), runners(race['models'].get('V6'))
        if not v7:
            continue
        counted = {n: c for n, c in tips.get(key, {}).items() if n in v7}
        total = sum(counted.values())
        mixed = {n: (1 - weight) * r['p'] + (weight * counted.get(n, 0) / total if total else 0.0)
                 for n, r in v7.items()} if total else {n: r['p'] for n, r in v7.items()}
        pure = {n: float(r.get('p_pure', r['p'])) for n, r in v6.items()}
        out.append(dict(top3(race, pure, counted, total, v6, day),
                        meeting=race['meeting'], race=int(race['race']), start=race['scheduled_start'],
                        assessed_at=race['captured_at'], tips=counted, tip_total=total,
                        v6_top=top({n: r['p'] for n, r in v6.items()}), v7_top=top({n: r['p'] for n, r in v7.items()}),
                        v7_tips_top=top(mixed),
                        odds={str(n): r['odds'] for n, r in v7.items() if isinstance(r['odds'], (int, float))}))
    return dict(schema='monty.tips-factor.v1', date=str(day), weight=weight, status='RESEARCH ONLY · V6 unchanged',
                races=out, races_with_tips=sum(r['tip_total'] > 0 for r in out))


def settle(doc, results):
    """Win strike and $1-a-pick profit at the assessed fixed price, per line, over races with tips and a result."""
    from operations.scorecard import index_results, placings, race_key
    finals = index_results(results)
    lines = {name: dict(picks=0, wins=0, staked=0.0, returned=0.0) for name in ('v6_top', 'v7_top', 'v7_tips_top')}
    changed = 0
    for race in doc['races']:
        result = finals.get(race_key(race['meeting'], race['race']))
        if not race['tip_total'] or result is None or result.get('status') != 'final':
            continue
        changed += race['v7_tips_top'] != race['v7_top']
        first = {n for n, pos in placings(result).items() if pos == 1}
        for name, line in lines.items():
            pick = race[name]
            if pick is None:
                continue
            line['picks'] += 1
            line['staked'] += 1.0
            if pick in first:
                line['wins'] += 1
                line['returned'] += float(race['odds'].get(str(pick)) or 0.0)
    card = empty_card()
    for race in doc['races']:
        result = finals.get(race_key(race['meeting'], race['race']))
        if race['tip_total'] and result is not None and result.get('status') == 'final':
            add_card(card, race, placings(result))
    for line in lines.values():
        line['profit'] = round(line['returned'] - line['staked'], 2)
        line['strike'] = round(line['wins'] / line['picks'], 3) if line['picks'] else None
    return dict(doc, settled=lines, picks_changed_by_tips=changed, finish_card=card)


SOURCES = (('consensus_top3', 'Experts'), ('monty_top3', 'Monty'), ('market_top3', 'Market'))
FINISH = ('won', 'second', 'third', 'unplaced')


def empty_card():
    return {src: {str(k): dict.fromkeys(FINISH, 0) for k in (1, 2, 3)} for src, _ in SOURCES}


def add_card(card, race, places):
    for src, _ in SOURCES:
        for rank, number in enumerate(race.get(src) or [], 1):
            pos = places.get(number)
            card[src][str(rank)][FINISH[pos - 1] if pos in (1, 2, 3) else 'unplaced'] += 1


def cumulative(docs):
    total, races = empty_card(), 0
    for doc in docs:
        card = doc.get('finish_card')
        if not card:
            continue
        races += 1
        for src, _ in SOURCES:
            for rank in ('1', '2', '3'):
                for f in FINISH:
                    total[src][rank][f] += card.get(src, {}).get(rank, {}).get(f, 0)
    return total, races


def card_markdown(card, title):
    lines = [f'## {title}', '', '| Pick | Won | 2nd | 3rd | Unplaced |', '|---|---:|---:|---:|---:|']
    for rank in ('1', '2', '3'):
        for src, label in SOURCES:
            c = card[src][rank]
            if sum(c.values()):
                lines.append(f"| {label} {['1st', '2nd', '3rd'][int(rank) - 1]} | {c['won']} | {c['second']} | "
                             f"{c['third']} | {c['unplaced']} |")
    return '\n'.join(lines) + '\n'


def markdown(doc):
    s = doc.get('settled') or {}
    name = dict(v6_top='V6 (official)', v7_top='V7 (research)', v7_tips_top='V7 + tips 10% (research)')
    lines = [f"## Expert tips factor · {doc['races_with_tips']} races with tips · "
             f"tips changed V7's pick in {doc.get('picks_changed_by_tips', 0)}"]
    for key, label in name.items():
        line = s.get(key) or {}
        if line.get('picks'):
            lines.append(f"- {label}: {line['wins']}/{line['picks']} won · ${line['staked']:.0f} bet · "
                         f"{'+' if line['profit'] >= 0 else '−'}${abs(line['profit']):.2f}")
    return '\n'.join(lines) + '\n'
