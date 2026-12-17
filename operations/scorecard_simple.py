"""The owner's simple running scorecard: how many picked, how many right, money won or lost.

Two separate scorecards built from the daily cards:
  daily       selections published through the daily bundled best bets and roughies
  individual  every race the owner requested on its own (see race_publications)
Only published selections count. Baseline research rows and market benchmarks stay in the
detailed rollup. Each engine is reported on its own; V6 is official, V7 research only.

Counting: a boxed exotic is one selection for strike rate; its stake is every combination.
Strike rate = winners / settled. Refunds (scratchings, abandonments) and pending results
are reported separately and never enter a denominator. A collected exotic whose official
dividend is not yet held is a known winner for strike rate but stays out of P/L until the
dividend arrives (dividend_pending), so net is never padded or guessed.
"""
from collections import defaultdict
from datetime import date

from operations.win_strategy import CONFIDENCE_LEVELS, active, confidence_arrow

SETTLED = ('WIN', 'LOSE', 'HIT', 'MISS')
PENDING = ('UNSETTLED', 'UNSUPPORTED')
NO_DIVIDEND = 'HIT_NO_DIVIDEND'
FINANCIAL_SOURCES = {'overlay', 'individual', 'sweet_spot', 'daily_roughie_win',
                     'individual_win', 'explicit_exotic'}
CHANNELS = (('daily', 'overlay', 'Daily best bets & roughies'), ('individual', 'individual', 'Individual races'),
            ('sweet_spot', 'sweet_spot', 'Sweet Spot ($4–$10 win)'),
            ('sweet_spot_standard_rules', 'sweet_spot_standard_rules', 'Sweet Spot standard'),
            ('sweet_spot_relaxed_rules', 'sweet_spot_relaxed_rules', 'Sweet Spot lower expectations'),
            ('daily_roughie_win', 'daily_roughie_win', 'Daily roughie wins'),
            ('individual_win', 'individual_win', 'Individual race wins'),
            ('explicit_exotic', 'explicit_exotic', 'Requested exotics')) + tuple(
                (f'{source}_{level}', f'{source}_{level}', f'{label} · {arrow} {level}')
                for source, label in (('sweet_spot', 'Sweet Spot'), ('daily_roughie_win', 'Daily roughies'))
                for arrow, level in CONFIDENCE_LEVELS)
ROWS = (('best_bets', 'Best bets', lambda r: r['kind'] == 'best'),
        ('roughies', 'Roughies', lambda r: r['kind'] == 'roughie'),
        ('quinellas', 'Quinellas', lambda r: r['kind'] == 'best' and r['bet'].startswith('QUINELLA')),
        ('trifectas', 'Trifectas', lambda r: r['kind'] == 'best' and r['bet'].startswith('TRIFECTA')),
        ('first_fours', 'First fours', lambda r: r['kind'] == 'best' and r['bet'].startswith('FIRST')))


def _identity(row):
    return (row.get('_card_day'), row['model'], str(row.get('meeting', '')).upper().replace('-', ' '),
            str(row.get('race', '')), row['bet'], tuple(sorted(row.get('numbers') or ())))


def _count(rows):
    settled = [r for r in rows if r['outcome'] in SETTLED + (NO_DIVIDEND,)]
    winners = sum(r['outcome'] in ('WIN', 'HIT', NO_DIVIDEND) for r in settled)
    return dict(winners=winners, settled=len(settled), selections=len(rows),
                strike_rate=round(winners / len(settled), 4) if settled else None,
                pending=sum(r['outcome'] in PENDING for r in rows),
                dividend_pending=sum(r['outcome'] == NO_DIVIDEND for r in rows),
                refunds=sum(r['outcome'] == 'VOID' for r in rows))


def _money(rows):
    settled = [r for r in rows if r['outcome'] in SETTLED]
    staked = round(sum(r['stake'] for r in settled), 2)
    returned = round(sum(r['hypothetical_return'] for r in settled), 2)
    return dict(staked=staked, returned=returned, net=round(returned - staked, 2),
                roi=round((returned - staked) / staked, 4) if staked else None)


def _card(rows):
    return dict(rows={key: _count([r for r in rows if test(r)]) for key, _, test in ROWS},
                win=_money([r for r in rows if r['bet'] == 'WIN']),
                exotic=_money([r for r in rows if r['bet'] != 'WIN']),
                total=_money(rows), **{k: v for k, v in _count(rows).items() if k in ('pending', 'dividend_pending', 'refunds')})


def summarise(rows):
    """Both scorecards for every engine, plus a consolidated total without double counting."""
    out = {name: {} for name, _, _ in CHANNELS}
    out['consolidated'] = {}
    for model in sorted({r['model'] for r in rows if r.get('model') in ('V6', 'V7')}):
        mine = [r for r in rows if r.get('model') == model]
        daily = [r for r in mine if r['source'] == 'overlay']
        individual = [r for r in mine if r['source'] == 'individual']
        out['daily'][model] = _card(daily)
        out['individual'][model] = _card(individual)
        for channel, source, _ in CHANNELS[2:]:
            picks = [r for r in mine if r['source'] == source]
            if picks:
                out[channel][model] = _card(picks)
        # Tier rows are presentation aliases. Count each published bet once across channels.
        published = [row for row in mine if row.get('_financial_source', row['source']) in FINANCIAL_SOURCES]
        combined = list({_identity(row): row for row in reversed(published)}.values())
        counts = _count(combined)
        out['consolidated'][model] = dict(total=_money(combined),
                                          win=_money([r for r in combined if r['bet'] == 'WIN']),
                                          exotic=_money([r for r in combined if r['bet'] != 'WIN']),
                                          pending=counts['pending'], dividend_pending=counts['dividend_pending'],
                                          shared_selections=len(published) - len(combined))
    return out


def build(cards):
    """cards: {day: card}. Lifetime plus daily, weekly, monthly and yearly breakdowns."""
    rows_by_period = defaultdict(list)
    for day, card in sorted(cards.items()):
        iso = date.fromisoformat(day).isocalendar()
        for row in card['rows']:
            row = dict(row, _card_day=day)
            original = row
            # Roll up first-publication qualification without changing settled daily records.
            if active(day) and row['source'] in ('sweet_spot', 'daily_roughie_win'):
                kind = 'sweet_spot' if row['source'] == 'sweet_spot' else 'roughie'
                arrow = row.get('confidence_arrow') or confidence_arrow(kind, row)
                level = dict(CONFIDENCE_LEVELS).get(arrow)
                if level:
                    row = dict(row, source=f"{row['source']}_{level}", _financial_source=row['source'])
            for period in ('lifetime', 'yearly/' + day[:4], 'monthly/' + day[:7],
                           f'weekly/{iso.year}-W{iso.week:02}', 'daily/' + day):
                rows_by_period[period].append(row)
                if original['source'] == 'sweet_spot' and original.get('sweet_spot_tier') in ('STANDARD', 'RELAXED'):
                    tier = original['sweet_spot_tier'].lower()
                    rows_by_period[period].append(dict(original, source=f'sweet_spot_{tier}_rules'))
    with_rows = sorted(day for day, card in cards.items() if card['rows'])
    updated = max((card.get('created_at') or '' for card in cards.values()), default='') or None
    notes = ['Records start 27 Nov 2026; earlier selections were never archived and are not counted as zero.']
    if with_rows:
        missing = [d for d in _days(with_rows[0], with_rows[-1]) if d not in cards]
        if missing:
            notes.append('No scorecard yet for ' + ', '.join(missing) + '.')
    lifetime = summarise(rows_by_period['lifetime'])['consolidated'].values()
    pending = sum(card['pending'] for card in lifetime)
    unpaid = sum(card['dividend_pending'] for card in lifetime)
    if pending:
        notes.append(f'{pending} result(s) pending.')
    if unpaid:
        notes.append(f'{unpaid} exotic winner(s) awaiting official dividends; their returns are not in net yet.')
    return dict(schema='monty.simple-scorecard.v1', hypothetical_level_stakes=True, notes=notes,
                first_date=with_rows[0] if with_rows else None, last_date=with_rows[-1] if with_rows else None,
                last_update=updated, card_dates=sorted(cards),
                periods={period: summarise(rows) for period, rows in sorted(rows_by_period.items())})


def _days(first, last):
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    return [date.fromordinal(n).isoformat() for n in range(start.toordinal(), end.toordinal() + 1)]


def _pct(value):
    return '—' if value is None else f'{value:.0%}'


def _units(money):
    roi = '' if money['roi'] is None else f" ({money['roi']:+.0%})"
    return f"{money['net']:+.2f}u{roi}"


def render(simple, period='lifetime', notes=()):
    """Compact, phone-friendly text. V6 official first; V7 research shown separately."""
    data = simple['periods'].get(period)
    first, last = simple.get('first_date'), simple.get('last_date')
    title = 'Lifetime' if period == 'lifetime' else period.split('/', 1)[1]
    lines = ['MONTY SCORECARD', f'{title} · {first} → {last}' if period == 'lifetime' else title,
             f"Updated {(simple.get('last_update') or 'unknown')[:16].replace('T', ' ')} UTC", '']
    if not data:
        return '\n'.join(lines + ['No published selections in this period.'])
    for model, label in (('V6', 'V6 OFFICIAL'), ('V7', 'V7 RESEARCH')):
        for channel, _, heading in CHANNELS:
            card = (data.get(channel) or {}).get(model)
            if not card or not any(card['rows'][k]['selections'] for k in ('best_bets', 'roughies')):
                continue
            lines += [f'{label} · {heading}', '```']
            for key, name, _ in ROWS:
                c = card['rows'][key]
                if c['selections']:
                    lines.append(f"{name:<12}{c['winners']:>3}/{c['settled']:<4}{_pct(c['strike_rate']):>5}")
            lines += ['```', f"Win {_units(card['win'])} · Exotic {_units(card['exotic'])}",
                      f"Net {_units(card['total'])}"]
            extra = [f"{label} {card[key]}" for key, label in (('pending', 'Pending'), (
                'dividend_pending', 'Dividend due'), ('refunds', 'Refunds')) if card.get(key)]
            if extra:
                lines.append(' · '.join(extra))
            lines.append('')
        both = data['consolidated'].get(model)
        if both and both['shared_selections']:
            lines += [f"{label} all selections: {_units(both['total'])}"
                      + (f" ({both['shared_selections']} shared counted once)" if both['shared_selections'] else ''),
                      '']
    lines += ['Winners/settled · hypothetical $1 level stakes.',
              'Strategy change · 13 December 2026 · records retain their publication policy.',
              'Same Race Multi strike rates are tracked separately as research.'] + [f'⚠ {note}' for note in notes]
    return '\n'.join(lines).rstrip() + '\n'
