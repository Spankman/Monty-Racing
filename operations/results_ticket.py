"""Results ticket (owner 13 Dec 2026 11:37): the day's published Sweet Spot & Roughies, settled.
Full race-day selections only (owner 11:38); single-race requests are not included.

Same look as the Smart Tipping Slip (logo beside the heading, Meeting · Selection · Result · Paid table, confidence
arrows). Built from the scorecard's settled rows for the first published Sweet Spot and daily roughie ledgers, plus
the official results already fetched for the scorecard: no extra provider calls, nothing invented.

  NO RESULT YET  not run yet, or neither PuntersEdge nor Krok has the result
  WON     paid = the TAB fixed win price on the published slip (owner 11:39: one bookmaker, TAB preferred),
          falling back to the official fixed win price only if the slip price is missing
  2nd/3rd paid = place dividend when the provider supplies one, otherwise '—' (no TAB place price is captured)
  LOST    finishing position when known
  SCR     scratched (void)
The summary line is a hypothetical $1-per-pick WIN return at those TAB slip prices: amount bet, amount back, profit.
"""
from datetime import date
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from operations.scorecard import exotic_hit, index_results, placings, race_key, settle_bet, win_price
from operations.ticket_png import MASTER_SHA256, SUBTITLE, TITLE, FOOTER, wrap
from operations.win_strategy import CONFIDENCE_LEGEND

HEADLINE = 'RESULTS · SWEET SPOT & ROUGHIES'
SOURCES = (('sweet_spot', 'SWEET SPOT · $4–$10'), ('daily_roughie_win', 'BEST ROUGHIES · $10+'))
AT = 'owner_system'      # owner 16 Dec: the private system's main-slip pick, settled under BEST ROUGHIES with its tag


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def place_price(race, number):
    for d in (race.get('dividends') or {}).get('straight') or []:
        if str(d.get('market', '')).upper() in ('PLACE', 'PLC') and int(d.get('number', 0)) == number:
            return float(d['amount'])
    return None


def places_paid(race):
    """Three places unless the race is known to have had seven or fewer starters. Providers often list only the
    first few placings, so a short placings list is NOT evidence of a small field (13 Dec: 3rds showed as LOST)."""
    field = race.get('starters') or race.get('field_size')
    if not field and len(placings(race)) >= 5:
        field = len(placings(race)) + len(race.get('non_finishers') or [])
    return 2 if field and int(field) <= 7 else 3


def tote_win(race, number):
    """Owner 18 Dec 09:47 (option 3): the tote win dividend to SHOW for a winner. The feed has no TAB-only tote
    figure, so this is the mid-dividend (average of the three totes, product MIDDIV); None if not given."""
    for d in (race.get('dividends') or {}).get('straight') or []:
        if d.get('market') == 'WIN' and d.get('product') == 'MIDDIV' and int(d.get('number', 0)) == int(number):
            return float(d['amount'])
    return None


def settle(row, race):
    number = row['numbers'][0]
    if row['outcome'] == 'VOID':
        # Owner 14 Dec: Armidale was abandoned, not scratched. Say which.
        return ('ABANDONED' if race is not None and race.get('status') == 'abandoned' else 'SCR'), '—'
    if race is None or row['outcome'] == 'UNSETTLED':
        return 'NO RESULT YET', '—'     # owner 13 Dec: not run yet, or no provider has the result
    position = placings(race).get(number)
    if position == 1:
        price = row.get('odds') if isinstance(row.get('odds'), (int, float)) else win_price(race, number)
        heat = sum(1 for p in placings(race).values() if p == 1)
        if price and heat > 1:          # Astra #11: dead heat for first pays the dividend divided, as the scorecard
            return 'WON', f'${price / heat:.2f}'
        return 'WON', f'${price:.2f}' if price else '—'
    if position and position <= places_paid(race):
        price = place_price(race, number)
        return ('2nd' if position == 2 else '3rd'), (f'${price:.2f}' if price else '—')
    if number in {int(n) for n in race.get('non_finishers') or []}:
        return 'LOST (DNF)', '—'
    return (f'LOST ({ordinal(position)})' if position else 'LOST (unplaced)'), '—'


def slip_extras(slip_ledger):
    """Owner 16 Dec 20:48: BEST EXOTICS and BLACK BOOK from every run of the day's published slip (slips/<day>.json),
    one line per race/bet (later runs repeat earlier ones)."""
    from operations.best_exotics import first_of_day
    runs = (slip_ledger or {}).get('runs') or []
    book = {}
    for run in runs:
        for b in run.get('black_book') or []:
            if b.get('number') is not None:
                book.setdefault((race_key(b['meeting'], b['race']), int(b['number'])), b)
    return first_of_day(runs), list(book.values())


def settle_exotic(e, race):
    """(result, paid per $1, stake, return): boxed, $1 a combination, as published on the slip."""
    numbers = [int(leg['number']) for leg in e.get('legs') or []]
    outcome, stake, back = settle_bet(race, f"{e['kind']} BOXED", numbers)
    if outcome == 'VOID':
        return ('ABANDONED' if race is not None and race.get('status') == 'abandoned' else 'SCR'), '—', 0.0, 0.0
    if outcome == 'UNSETTLED' and race is not None and race.get('status') == 'final':
        # Owner 17 Dec 18:48: a leg that ran outside the listed placings left the box "NO RESULT YET". Once the
        # race is final and the paying positions are known, a box missing any of them has lost (as #743 for singles).
        k = 2 if e['kind'] == 'QUINELLA' else 3
        if exotic_hit(race, numbers, k) is False:        # Astra #11: dead heats at a paying place handled
            return 'LOST', '—', float(int(e.get('combinations') or 1)), 0.0
    if outcome in ('UNSETTLED', 'UNSUPPORTED') or race is None:
        return 'NO RESULT YET', '—', 0.0, 0.0
    if outcome == 'HIT_NO_DIVIDEND':
        return 'WON', 'div due', 0.0, 0.0
    if outcome == 'HIT':
        return 'WON', f'${back:.2f}' if back else '—', stake, back
    return 'LOST', '—', stake, 0.0


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def finish(race, number):
    """Owner 17 Dec 21:05: where a horse finished (1st, 2nd, 3rd, 4th, ...), 'unplaced' when the race is final but its
    position isn't listed, '' while there's no final result."""
    if race is None:
        return ''
    for p in race.get('placings') or []:
        if str(p.get('number')) == str(number) and isinstance(p.get('position'), int):
            return ordinal(p['position'])
    return 'unplaced' if race.get('status') == 'final' else ''


def pairs(slip_ledger):
    """{(race key, roughie number): paired_with} from every run of the day's published slip."""
    out = {}
    for run in (slip_ledger or {}).get('runs') or []:
        for r in run.get('roughies') or []:
            if r.get('paired_with') and r.get('number') is not None:
                out.setdefault((race_key(r['meeting'], r['race']), int(r['number'])), r['paired_with'])
    return out


def build(day, rows, results, *, horses=None, slip_ledger=None):
    """rows: scorecard rows for the day; horses: {(meeting key, race, number): name} from the published ledgers."""
    races = index_results(results)
    horses = horses or {}
    # One line per pick: the scorecard keeps rows from earlier publications of the same pick (13 Dec: every pick
    # showed twice). Prefer the settled row.
    rank = {'WIN': 0, 'LOSE': 0, 'VOID': 1, 'UNSETTLED': 2}
    unique = {}
    for row in sorted(rows, key=lambda r: rank.get(r['outcome'], 3)):
        unique.setdefault((row['source'], race_key(row['meeting'], row['race']), tuple(row['numbers'])), row)
    rows = list(unique.values())
    sections, stake, returned, settled = [], 0.0, 0.0, True
    paired = pairs(slip_ledger)
    quinellas = 0
    q_bet, q_back, q_pending = 0, 0.0, 0     # owner 22 Dec: $1 pair-with quinella tracked as its own bet
    from operations.ticket_png import meeting_order
    for source, title in SOURCES:
        picks = []
        for row in meeting_order(rows):          # owner 15 Dec: meetings grouped, races in order
            wanted = (source, AT) if source == 'daily_roughie_win' else (source,)
            if row['source'] not in wanted or row['bet'] != 'WIN':
                continue
            key = race_key(row['meeting'], row['race'])
            result, paid = settle(row, races.get(key))
            settled = settled and result != 'NO RESULT YET'
            if result not in ('SCR', 'ABANDONED', 'NO RESULT YET'):
                stake += 1.0
                if result == 'WON' and paid != '—':
                    returned += float(paid.lstrip('$'))
            number = row['numbers'][0]
            name = horses.get((key, number))
            selection = f"{number}. {name}" if name else f'#{number}'
            if row['source'] == AT:
                selection += ' (AT)'
            extra, quinella = [], None
            pair = paired.get((key, int(number))) if row['source'] != 'sweet_spot' else None
            if pair:                 # owner 17 Dec 21:05: how the "pair with" horse finished
                where = finish(races.get(key), pair['number'])
                extra.append(f"+ {pair['number']}. {pair['horse']}" + (f" · {where}" if where else ''))
                # Owner 20 Dec: roughie and its pair ran 1st-2nd -> mark the quinella (win bet unchanged).
                if (result, where) in (('WON', '2nd'), ('2nd', '1st')):
                    quinella = 'QUINELLA!'
                    try:
                        outcome, _, back = settle_bet(races.get(key), 'QUINELLA BOXED', [int(number), int(pair['number'])])
                    except Exception:
                        outcome, back = None, 0.0
                    if outcome == 'HIT' and back:
                        quinella += f' ${back:.2f}'
                    quinellas += 1
                race = races.get(key)
                if race and result not in ('SCR', 'ABANDONED', 'NO RESULT YET'):
                    numbers = [int(number), int(pair['number'])]
                    try:
                        q_out, _, q_div = settle_bet(race, 'QUINELLA BOXED', numbers)
                    except Exception:
                        q_out, q_div = None, 0.0
                    if q_out == 'HIT':
                        q_bet, q_back = q_bet + 1, q_back + (q_div or 0.0)
                        q_pending += not q_div
                    elif q_out == 'HIT_NO_DIVIDEND':
                        q_bet, q_pending = q_bet + 1, q_pending + 1
                    elif race.get('status') == 'final' and exotic_hit(race, numbers, 2) is False:
                        q_bet += 1
            tote = tote_win(races.get(key), number) if result == 'WON' and races.get(key) else None
            picks.append(dict(meeting=f"{row['meeting']} R{row['race']}", selection=selection, extra=extra,
                              odds=row.get('odds'), result=result, paid=paid, tote=tote, quinella=quinella,
                              arrow=row.get('confidence_arrow') or ''))
        if picks:
            sections.append((title, picks))
    exotics, book = slip_extras(slip_ledger)
    hits = tried = 0
    if exotics:          # owner 16 Dec 20:48: settle the slip's BEST EXOTICS, at $1 a combination
        picks = []
        for e in sorted(exotics, key=lambda e: (e.get('scheduled_start') or '', e['meeting'])):
            result, paid, s, back = settle_exotic(e, races.get(race_key(e['meeting'], e['race'])))
            settled = settled and result != 'NO RESULT YET' and paid != 'div due'
            stake, returned = stake + s, returned + back
            if result in ('WON', 'LOST'):
                tried += 1
                hits += result == 'WON'
            race = races.get(race_key(e['meeting'], e['race']))
            legs = []
            for leg in e.get('legs') or []:          # owner 17 Dec 21:05: every leg's finishing position
                where = finish(race, leg['number'])
                legs.append(f"{leg['number']}. {leg['horse']}" + (f" · {where}" if where else ''))
            combos = int(e.get('combinations') or 1)
            picks.append(dict(meeting=f"{e['meeting']} R{e['race']}", selection=e['kind'].title(), extra=legs,
                              odds=None, result=result, paid=paid, arrow='',
                              note=f'{combos} × $1' if combos > 1 else '$1'))
        sections.append(('BEST EXOTICS', picks))
    if book:             # owner 28 Dec: Black Book horses ARE bets — $1 win each, settled like the main picks
        picks = []
        for b in book:
            key = race_key(b['meeting'], b['race'])
            number = int(b['number'])
            race = races.get(key)
            outcome = settle_bet(race, 'WIN', [number])[0] if race is not None else 'UNSETTLED'
            if outcome == 'UNSETTLED' and race is not None and placings(race).get(number) is not None:
                outcome = 'LOSE'         # finished (any position): settle from placings, like the AT sheet
            odds = b.get('odds') if isinstance(b.get('odds'), (int, float)) else None
            result, paid = settle(dict(numbers=[number], outcome=outcome, odds=odds), race)
            settled = settled and result != 'NO RESULT YET'
            if result not in ('SCR', 'ABANDONED', 'NO RESULT YET'):
                stake += 1.0
                if result == 'WON' and paid != '—':
                    returned += float(paid.lstrip('$'))
            tote = tote_win(race, number) if result == 'WON' and race else None
            picks.append(dict(meeting=f"{b['meeting']} R{b['race']}", selection=f"{b['number']}. {b['horse']}",
                              odds=odds, result=result, paid=paid, tote=tote, arrow=''))
        sections.append(('BLACK BOOK', picks))
    singles = [p for title, picks in sections if title not in ('BEST EXOTICS', 'BEST PLACE') for p in picks]
    winners = sum(p['result'] == 'WON' for p in singles)
    placed = sum(p['result'] in ('2nd', '3rd') for p in singles)
    total = sum(p['result'] not in ('SCR', 'ABANDONED') for p in singles)
    profit = returned - stake
    # Owner 13 Dec 11:46: $1 on each settled pick -> amount bet, amount back, profit (e.g. $6 bet · $15.00 back · +$9.00).
    exotic_part = f' · exotics {hits}/{tried} hit' if tried else ''
    if quinellas:            # owner 20 Dec: count only; $ figures stay win-only
        exotic_part += f" · {quinellas} quinella{'s' if quinellas > 1 else ''}"
    summary = (f'{winners} won · {placed} placed · from {total}{exotic_part} · ${stake:.0f} bet · ${returned:.2f} back · '
               f"{'+' if profit >= 0 else '−'}${abs(profit):.2f}")
    if q_bet:                # owner 22 Dec: pair-with quinellas, tracked separately from the win figures
        q_profit = q_back - q_bet
        summary += (f" · pair quinellas ${q_bet} bet · ${q_back:.2f} back · {'+' if q_profit >= 0 else '−'}${abs(q_profit):.2f}"
                    + (' (div due)' if q_pending else ''))
    return dict(date=str(day), sections=sections, summary=summary, settled=settled,
                pair_quinellas=dict(bet=q_bet, back=round(q_back, 2), pending=q_pending))


def _totals(results, bet, back, word, hits=('WON', '1st', '2nd', '3rd', 'PLACED')):
    profit = back - bet
    won = sum(r in hits for r in results)
    return (f"{won} {word} · from {sum(r not in ('SCR', 'ABANDONED', 'NO RESULT YET') for r in results)} · "
            f"${bet:.0f} bet · ${back:.2f} back · {'+' if profit >= 0 else '−'}${abs(profit):.2f}")


def build_place(day, results, slip_ledger):
    """Owner 23 Dec: separate BEST PLACE results sheet (blue), $1 place each on the real place dividends."""
    from operations import best_place
    races = index_results(results)
    picks_in = best_place.first_of_day((slip_ledger or {}).get('runs'))
    if not picks_in:
        return None
    picks, bet, back, settled = [], 0.0, 0.0, True
    for p in sorted(picks_in, key=lambda p: (p.get('scheduled_start') or '', p['meeting'])):
        race = races.get(race_key(p['meeting'], p['race']))
        result, paid, stake, ret = best_place.settle(p, race)
        settled = settled and result != 'NO RESULT YET' and paid != 'div due'
        bet, back = bet + stake, back + ret
        # Owner 28 Dec: a BEST PLACE horse that won shows its win dividend too (money stays $1 place).
        win_div = (tote_win(race, p['number']) or win_price(race, int(p['number']))) if result == '1st' and race else None
        picks.append(dict(meeting=f"{p['meeting']} R{p['race']}", selection=f"{p['number']}. {p['horse']}",
                          odds=p.get('place_price'), result=result, paid=paid, arrow=best_place.arrow(p),
                          note='top-up' if p.get('top_up') else '', win_div=win_div))
    summary = _totals([p['result'] for p in picks], bet, back, 'placed')
    return dict(date=str(day), sections=[('BEST PLACE', picks)], summary=summary, settled=settled,
                heading='BEST PLACE · PLACE ONLY', best_place=dict(bet=bet, back=round(back, 2)))   # owner 23 Dec: all results sheets maroon


def build_at(day, results, at_ledger):
    """Owner 23 Dec: separate AT results sheet, every AT pick as a $1 win at the tipped price."""
    races = index_results(results)
    picks_in = (at_ledger or {}).get('picks') or []
    if not picks_in:
        return None
    picks, bet, back, settled = [], 0.0, 0.0, True
    for p in sorted(picks_in, key=lambda p: (p.get('scheduled_start') or '', p['meeting'])):
        race = races.get(race_key(p['meeting'], p['race']))
        number = int(p['number'])
        outcome = settle_bet(race, 'WIN', [number])[0] if race is not None else 'UNSETTLED'
        if outcome == 'UNSETTLED' and race is not None and placings(race).get(number) == 1:
            outcome = 'WIN'          # settled at the tipped price, like the main sheet; no dividend needed
        result, paid = settle(dict(numbers=[number], outcome=outcome, odds=p.get('odds')), race)
        settled = settled and result != 'NO RESULT YET'
        if result not in ('SCR', 'ABANDONED', 'NO RESULT YET'):
            bet += 1
            if result == 'WON':
                back += float(paid.lstrip('$')) if paid.startswith('$') else 0.0
        tote = tote_win(race, number) if result == 'WON' and race else None
        picks.append(dict(meeting=f"{p['meeting']} R{p['race']}", selection=f"{number}. {p['horse']}",
                          odds=p.get('odds'), result=result, paid=paid, tote=tote, arrow=p.get('tag') or '', note=''))
    summary = _totals([p['result'] for p in picks], bet, back, 'won', hits=('WON',))
    return dict(date=str(day), sections=[('AT', picks)], summary=summary, settled=settled, heading='AT')


def text(doc):
    d = date.fromisoformat(doc['date'])
    lines = [TITLE, 'RESULTS TICKET', doc.get('heading') or 'SWEET SPOT & ROUGHIES', f"{d:%A} {d.day} {d:%B %Y}", '']
    for title, picks in doc['sections']:
        lines.append(title)
        for p in picks:
            odds = f" ${p['odds']:.2f}" if isinstance(p['odds'], (int, float)) else ''
            paid = f" · paid {p['paid']}" if p['paid'] != '—' else ''
            if p.get('tote'):          # owner 18 Dec: tote dividend shown; money stays on the tipped price
                paid = f" · paid ${p['tote']:.2f} tote (tipped {p['paid']})"
            if p.get('win_div'):       # owner 28 Dec: place-only winner shows place and win
                paid = f" · paid {p['paid']} place · ${p['win_div']:.2f} win"
            note = f" ({p['note']})" if p.get('note') else ''
            lines.append(f"{p['meeting']} {p['arrow']}".rstrip() + f" — {p['selection']}{odds}{note} · {p['result']}{paid}")
            lines += [f'    {x}' for x in p.get('extra') or []]
            if p.get('quinella'):
                lines.append(f"    {p['quinella']}")
        lines.append('')
    lines += [doc['summary'] + ('' if doc['settled'] else ' · some results pending'), '', FOOTER, '']
    return '\n'.join(lines)


def png(doc):
    from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

    source = Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg'
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != MASTER_SHA256:
        raise ValueError('Approved master artwork hash mismatch')
    with Image.open(BytesIO(raw)) as original:
        logo = original.convert('RGB')
        logo.thumbnail((150, 150), Image.Resampling.LANCZOS)
    width, margin = 960, 48
    # Owner 13 Dec 11:41: maroon highlights so the results ticket can't be mistaken for the gold tipping slip.
    ink, grey, rule, gold, green, red = '#101010', '#6B6B6B', '#D9D9D9', doc.get('accent') or '#7B1E2B', '#2E7D32', '#4A4A4A'
    font = ImageFont.truetype
    regular, bold = 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'
    f_title, f_sub, f_head = font(bold, 46), font(bold, 34), font(bold, 38)
    f_date, f_col, f_cell, f_cell_b = font(regular, 26), font(bold, 26), font(regular, 28), font(bold, 28)
    f_note, f_arrow, f_small, f_foot = font(regular, 22), font(bold, 30), font(regular, 23), font(bold, 30)
    c_meet, c_sel, c_res, c_paid = margin, 320, 590, width - margin - 44
    from operations import silks                  # owner 1 Jan 2027: a small jacket beside each pick
    gap_silk = 0
    if silks.CARD:
        c_sel, c_res, gap_silk = 346, 606, 40
    canvas = Image.new('RGB', (width, 4000), 'white')
    draw = ImageDraw.Draw(canvas)
    canvas.paste(logo, (margin, 40))
    x, y = margin + logo.width + 34, 38
    d = date.fromisoformat(doc['date'])
    for line, f, fill, gap in ((TITLE, f_title, ink, 56), ('RESULTS TICKET', f_sub, ink, 44),
                               (doc.get('heading') or 'SWEET SPOT & ROUGHIES', f_sub, gold, 46)):
        draw.text((x, y), line, font=f, fill=fill)
        y += gap
    draw.text((x, y), f"{d:%A} {d.day} {d:%B %Y} · V6 Official", font=f_date, fill=grey)
    y = max(y + 46, 40 + logo.height + 24)
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    y += 34
    for title, picks in doc['sections']:
        draw.text((margin, y), title, font=f_head, fill=gold)
        y += 62
        for label, col, anchor in (('Meeting', c_meet, 'la'), ('Selection', c_sel, 'la'),
                                   ('Result', c_res, 'la'), ('Paid', c_paid, 'ra')):
            draw.text((col, y), label, font=f_col, fill=ink, anchor=anchor)
        y += 44
        draw.line((margin, y, width - margin, y), fill=rule, width=2)
        for i, p in enumerate(picks):
            y += 18
            top = y
            meet = wrap(p['meeting'], f_cell, c_sel - c_meet - 16 - gap_silk)
            silks.draw(canvas, c_sel - 40, top - 1, 36, p['meeting'], p['selection'])
            for j, line in enumerate(meet):
                draw.text((c_meet, top + 36 * j), line, font=f_cell, fill=ink)
            left = top + 36 * len(meet)
            if isinstance(p['odds'], (int, float)):
                draw.text((c_meet, left + 2), f"tipped ${p['odds']:.2f}", font=f_note, fill=grey)
                left += 30
            elif p.get('note'):
                draw.text((c_meet, left + 2), p['note'], font=f_note, fill=grey)
                left += 30
            sel = wrap(p['selection'], f_cell_b, c_res - c_sel - 16)
            for j, line in enumerate(sel):
                draw.text((c_sel, top + 36 * j), line, font=f_cell_b, fill=ink)
            below = top + 36 * len(sel)
            for extra in p.get('extra') or []:       # legs / pair-with, each with its finishing position
                for line in wrap(extra, f_small, c_res - c_sel - 16 + (c_paid - c_res) - 60):
                    draw.text((c_sel, below), line, font=f_small, fill=grey)
                    below += 30
            if p.get('quinella'):                    # owner 20 Dec: green bold under the pair line
                draw.text((c_sel, below), p['quinella'], font=font(bold, 23), fill=green)
                below += 30
            sel = sel + [''] * ((below - top - 36 * len(sel) + 35) // 36)
            colour = green if p['result'] in ('WON', '1st') else gold if p['result'] in ('2nd', '3rd') else \
                red if p['result'].startswith('LOST') else grey
            draw.text((c_res, top), p['result'], font=f_cell_b, fill=colour)
            if p.get('tote'):          # owner 18 Dec: show the tote dividend; the tipped price is under the meeting
                draw.text((c_paid, top), f"${p['tote']:.2f}", font=f_cell, fill=ink, anchor='ra')
                draw.text((c_paid, top + 36), 'tote', font=f_note, fill=grey, anchor='ra')
            elif p.get('win_div') and p['paid'] != '—':     # owner 28 Dec: place and win for a place-only winner
                draw.text((c_paid, top), f"{p['paid']} plc", font=f_cell, fill=ink, anchor='ra')
                draw.text((c_paid, top + 36), f"${p['win_div']:.2f} win", font=f_cell, fill=ink, anchor='ra')
            elif p['paid'] != '—':     # 18 Dec: no dash under TAB for losers (it ran into 'LOST (unplaced)')
                draw.text((c_paid, top), p['paid'], font=f_cell, fill=ink, anchor='ra')
            if p['arrow']:
                draw.text((width - margin - 16, top - 2), p['arrow'], font=f_arrow, fill=gold, anchor='ma')
            y = max(left, top + 36 * len(sel)) + 16
            if i < len(picks) - 1:
                draw.line((margin, y, width - margin, y), fill=rule, width=1)
        y += 40
    if not doc['sections']:
        draw.text((width // 2, y), 'No published selections to settle', font=f_cell, fill=grey, anchor='ma')
        y += 70
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    y += 22
    summary = doc['summary'] + ('' if doc['settled'] else ' · some results pending')
    for line in wrap(summary, f_cell_b, width - 2 * margin):
        draw.text((margin, y), line, font=f_cell_b, fill=ink)
        y += 38
    draw.text((margin, y + 4), CONFIDENCE_LEGEND, font=f_small, fill=grey)
    y += 64
    draw.text((width // 2, y), FOOTER, font=f_foot, fill=ink, anchor='ma')
    canvas = canvas.crop((0, 0, width, y + 70))
    info = PngImagePlugin.PngInfo()
    info.add_text('Monty-master-sha256', MASTER_SHA256)
    out = BytesIO()
    canvas.save(out, format='PNG', pnginfo=info)
    return out.getvalue()


def horse_names(ledgers):
    """{(race key, number): horse} from the day's published Sweet Spot and roughie ledgers."""
    names = {}
    for ledger in ledgers:
        for pick in (ledger or {}).get('picks', []):
            key = race_key(pick['meeting'], pick['race'])
            sel = (pick.get('selections') or [{}])[0]
            number = pick.get('primary_number') or pick.get('number') or sel.get('number')
            horse = pick.get('horse') or sel.get('horse')
            if number is not None and horse:
                names[(key, int(number))] = horse
    return names
