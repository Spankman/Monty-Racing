"""Closing-line value (owner 15 Dec 2026 15:39): did our price beat the starting price?

CLV = price we had / starting price − 1. Positive means the market moved toward the pick after we took it: the
best early sign of a real edge, long before profit and loss settle down. Research only; no extra calls: the
starting price comes from the same nightly results the scorecard already pulls (every runner that ran has `sp`).

Groups:
* slip picks: Sweet Spot and roughies, per engine, at the slip price;
* research: experts' consensus top pick, Monty's top pick and the market favourite, at the assessed price, in races
  with tips (from operations/tips_factor).
"""
import json
from pathlib import Path

from operations.scorecard import index_results, race_key


def sp_of(race, number):
    for r in (race or {}).get('runners') or []:
        try:
            if int(r.get('number')) == int(number) and r.get('status') == 'ran':
                sp = r.get('sp')
                return float(sp) if isinstance(sp, (int, float)) and sp > 1 else None
        except (TypeError, ValueError):
            continue
    return None


def add(groups, name, odds, sp):
    if not isinstance(odds, (int, float)) or odds <= 1 or not sp:
        return
    g = groups.setdefault(name, dict(picks=0, beat=0, clv_sum=0.0))
    g['picks'] += 1
    g['beat'] += odds > sp
    g['clv_sum'] += odds / sp - 1


def build(day, rows, results, tips_doc=None):
    races = index_results(results)
    groups = {}
    label = {'sweet_spot': 'Sweet Spot', 'daily_roughie_win': 'Roughies'}
    for row in rows:
        if row.get('source') in label and row.get('bet') == 'WIN' and row.get('numbers'):
            race = races.get(race_key(row['meeting'], row['race']))
            add(groups, f"{label[row['source']]} {row.get('model', 'V6')}", row.get('odds'),
                sp_of(race, row['numbers'][0]))
    for race in (tips_doc or {}).get('races') or []:
        if not race.get('tip_total'):
            continue
        result = races.get(race_key(race['meeting'], race['race']))
        for src, name in (('consensus_top3', 'Experts top pick'), ('monty_top3', 'Monty top pick'),
                          ('market_top3', 'Market favourite')):
            picks = race.get(src) or []
            if picks:
                add(groups, name, (race.get('odds') or {}).get(str(picks[0])), sp_of(result, picks[0]))
    return dict(schema='monty.clv.v1', date=str(day), status='RESEARCH ONLY', groups=groups)


def merge(docs):
    total = {}
    for doc in docs:
        for name, g in (doc.get('groups') or {}).items():
            t = total.setdefault(name, dict(picks=0, beat=0, clv_sum=0.0))
            for k in t:
                t[k] += g.get(k, 0)
    return total


def cumulative(root, doc):
    folder = Path(root) / 'clv'
    previous = [json.loads(p.read_text()) for p in sorted(folder.glob('*.json'))
                if p.stem != doc['date']] if folder.is_dir() else []
    return merge(previous + [doc]), len(previous) + 1


def markdown(groups, title):
    lines = [f'## {title}', '', '| Picks | n | Beat SP | Avg CLV |', '|---|---:|---:|---:|']
    for name in sorted(groups):
        g = groups[name]
        if g['picks']:
            lines.append(f"| {name} | {g['picks']} | {100 * g['beat'] / g['picks']:.0f}% | "
                         f"{100 * g['clv_sum'] / g['picks']:+.1f}% |")
    lines.append('')
    lines.append('CLV = our price ÷ starting price − 1. Consistently positive = beating the market; '
                 'needs a few hundred picks before it means much.')
    return '\n'.join(lines) + '\n'
