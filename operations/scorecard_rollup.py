"""Cumulative private rollups from existing daily cards; no network access."""
from collections import defaultdict
from datetime import date
import math


def rollup(cards):
    totals = defaultdict(lambda: dict(selections=0, settled=0, unresolved=0, void=0, hits=0,
                                       stake=0.0, returned=0.0, prices=0, odds_sum=0.0,
                                       hit_return_sum=0.0, streak=0, longest_losing_streak=0,
                                       peak=0.0, max_drawdown=0.0))
    daily_counts = {}
    for day, card in sorted(cards.items()):
        if card['date'] != day:
            raise ValueError('Scorecard date mismatch')
        racing_day = date.fromisoformat(day)
        iso = racing_day.isocalendar()
        periods = ('daily/' + day, f'weekly/{iso.year}-W{iso.week:02}',
                   'monthly/' + day[:7], 'yearly/' + day[:4], 'lifetime')
        daily_counts[day] = len(card['rows'])
        # Publication-independent chronological order: scheduled jump, then race identity.
        ordered = sorted(card['rows'], key=lambda r: (r.get('scheduled_start') or day + 'T99',
                                                       str(r.get('meeting')), str(r.get('race'))))
        for row in ordered:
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
                    hit = outcome in ('WIN', 'HIT', 'PLACE')
                    group['hit_return_sum'] += row['hypothetical_return'] if hit else 0.0
                    group['streak'] = 0 if hit else group['streak'] + 1
                    group['longest_losing_streak'] = max(group['longest_losing_streak'], group['streak'])
                    running = group['returned'] - group['stake']
                    group['peak'] = max(group['peak'], running)
                    group['max_drawdown'] = max(group['max_drawdown'], group['peak'] - running)
                elif outcome == 'VOID':
                    group['void'] += 1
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
        hit_returns = group.pop('hit_return_sum')
        # Average return per winning $1 unit: the WIN price or exotic dividend actually earned.
        group['average_winning_return'] = round(hit_returns / group['hits'], 2) if group['hits'] else None
        group['max_drawdown'] = round(group['max_drawdown'], 2)
        del group['streak'], group['peak']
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
