"""Cumulative private rollups from existing daily cards; no network access."""
from collections import defaultdict
from datetime import date
import math


def rollup(cards):
    totals = defaultdict(lambda: dict(selections=0, settled=0, unresolved=0, hits=0,
                                       stake=0.0, returned=0.0, prices=0, odds_sum=0.0))
    daily_counts = {}
    for day, card in sorted(cards.items()):
        if card['date'] != day:
            raise ValueError('Scorecard date mismatch')
        racing_day = date.fromisoformat(day)
        iso = racing_day.isocalendar()
        periods = ('daily/' + day, f'weekly/{iso.year}-W{iso.week:02}',
                   'monthly/' + day[:7], 'yearly/' + day[:4], 'lifetime')
        daily_counts[day] = len(card['rows'])
        for row in card['rows']:
            qualification = row.get('qualification') or 'UNCLASSIFIED'
            outcome = row['outcome']
            settled = outcome in ('WIN', 'LOSE', 'HIT', 'MISS', 'PLACE', 'UNPLACED')
            for period in periods:
                key = ' | '.join((period, row.get('model') or 'ENGINE_UNVERIFIED', row['source'], row['kind'],
                                  row['bet'], str(qualification)))
                group = totals[key]
                group['selections'] += 1
                if settled:
                    group['settled'] += 1
                    group['hits'] += outcome in ('WIN', 'HIT', 'PLACE')
                    group['stake'] += row['stake']
                    group['returned'] += row['hypothetical_return']
                else:
                    group['unresolved'] += 1
                odds = row.get('odds')
                if (row['bet'] in ('WIN', 'PLACE') and type(odds) in (float, int)
                        and math.isfinite(odds) and odds > 1):
                    group['prices'] += 1
                    group['odds_sum'] += odds
    for group in totals.values():
        group['net'] = round(group['returned'] - group['stake'], 2)
        group['roi'] = group['net'] / group['stake'] if group['stake'] else None
        group['strike_rate'] = group['hits'] / group['settled'] if group['settled'] else None
        odds_sum = group.pop('odds_sum')
        group['average_odds'] = odds_sum / group['prices'] if group['prices'] else None
    return dict(schema='monty.scorecard-rollup.v1', hypothetical=True,
                source_basis='archived daily cards; original publication and settlement coverage varies',
                dates=daily_counts, groups=dict(totals))


def mobile(report, day):
    lines = ['# Monty performance', '', 'Hypothetical archived returns. Coverage varies by date.', '']
    for period, title in [('daily/' + day, f'{day} · Brisbane'), ('lifetime', 'Lifetime · archived dates')]:
        lines.extend([f'## {title}', ''])
        for key, group in report['groups'].items():
            prefix, model, source, kind, bet, qualification = key.split(' | ', 5)
            if prefix == period:
                roi = f"{group['roi']:.1%}" if group['roi'] is not None else 'pending'
                lines.append(f"- {model} · {source} · {kind} · {bet} · {qualification}: "
                             f"{group['settled']}/{group['selections']} settled, {group['net']:+.2f}u, ROI {roi}")
        lines.append('')
    return '\n'.join(lines)
