"""Render the private Smart Tipping Slip from already-selected Monty rows."""
from datetime import date
from hashlib import sha256
from html import escape
from io import BytesIO
from itertools import groupby
from pathlib import Path

from operations.black_book_slip import key as black_book_key, match_label, notification_note

from operations.win_strategy import CONFIDENCE_LEGEND, confidence_arrow

MASTER_SHA256 = '869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125'
TITLE = 'MONTY RACING'
SUBTITLE = 'SMART TIPPING SLIP'
HEADLINE = 'BEST BETS & ROUGHIES'   # owner heading, 7 Dec 2026
FOOTER = 'IN MONTY WE TRUST'
# Owner-approved wording, 7 Dec 2026 08:47 (strategic reset): no implied edge.
TAGLINE = 'Market-led selections · edge not yet proven'
BET_TYPES = {'WIN': 'BEST BET · MARKET-LED', 'BB': 'BEST BET · MARKET-LED', 'QUINELLA BOXED': 'Q', 'TRIFECTA BOXED': 'T', 'FIRST FOUR BOXED': 'FF'}



def slip_note(view, note):
    """Owner 16 Dec 10:26: on the Sweet Spot & Roughies slip, drop the per-pick price time ("(9:44 price)") and the
    run label ("1R") under each selection; the header keeps the price time and latest run. Other tags stay."""
    import re
    if not view.get('win_strategy') or not note:
        return note or ''
    keep = [p for p in note.split('  ') if p.strip() and not re.fullmatch(r'\(\d{1,2}:\d{2} price\)', p.strip())
            and not re.fullmatch(r'\d+R', p.strip())]
    return ''.join('  ' + p for p in keep)

def book_tag(view, row, runner):
    match = next((item for item in view.get('black_book', [])
                  if black_book_key(item) == black_book_key(row, runner)), None)
    return f' · {match_label(match)} · Monty rates' if match else ''


def book_section(view, shown):
    return [row for row in meeting_order(view.get('black_book', [])) if black_book_key(row) not in shown]


def agree_tag(runner):
    """Owner 23 Dec: ' · N tipsters agree' when 2+ expert tips back the horse (tracked, not a rule)."""
    n = runner.get('tips') if isinstance(runner.get('tips'), int) else 0
    wet = f" · {runner['wet']}" if runner.get('wet') else ''           # owner 27 Dec: wet-form flag
    return (f' · {n} tipsters agree' if n >= 2 else '') + wet


def slip(view, now, *, historical=False):
    """Return display sections, preserving saved selections and exotic legs."""
    if not historical:
        from monty_operations import freshness, selectable, timestamp
        from zoneinfo import ZoneInfo
        BRISBANE = ZoneInfo('Australia/Brisbane')

    def current(race):
        # Owner 11 Dec: daily selections use any price age (time shown); a single-race slip keeps the 5-minute rule.
        if historical:
            return True
        return selectable(race, now)    # single races prefer fresh prices; an older one is shown with its time

    races = []
    roughies = []
    expired = False
    seen = set()
    for race in sorted(view['races'], key=lambda r: (r['meeting'].casefold(), int(r['race']))):
        key = race['meeting'].casefold(), str(race['race'])
        if key in seen:
            continue
        seen.add(key)
        if not current(race):
            expired = True
            continue
        result = race['result']
        assessment = result.get('diagnostic_assessment') or result
        runners = assessment.get('ordered_selections', [])
        bet_type = BET_TYPES.get(assessment.get('progression_bet_type'))
        if assessment.get('progression_bet_type') == 'WIN' and (view.get('win_strategy') or race.get('single_race_assessment')):
            bet_type = 'WIN'
        note = race.get('note') or ''
        if not historical and race.get('single_race_assessment') and freshness(race, now) != 'FRESH AT CHECK TIME':
            seen_at = race.get('price_observed_at') or race.get('captured_at')
            try:
                note += f"  (older price {timestamp(seen_at).astimezone(BRISBANE):%-I:%M} — latest unavailable)"
            except (TypeError, ValueError):
                note += '  (older price — latest unavailable)'
        if runners and bet_type:
            races.append((race['meeting'], (f"R{race['race']}  {bet_type}{note}", runners)))
        if 'daily_ruffies' not in view:
            roughie = next((row for row in assessment.get('roughies', []) if (row.get('odds') or 0) >= 10), None)
            if roughie:
                roughies.append((f"R{race['race']}  R  {race['meeting']}", [roughie]))

    ranked_races = set()
    selected = set()
    for row in (meeting_order(view.get('daily_ruffies', [])) if view.get('win_strategy') else view.get('daily_ruffies', [])):
        key = row['meeting'].casefold(), str(row['race'])
        if row.get('owner_system'):       # owner 16 Dec: tagged rows are per runner, alongside any race roughie
            key += (str(row.get('number')),)
        if key in ranked_races or (row.get('odds') or 0) < 10:
            continue
        if not historical and not current(row):
            expired = True
            continue
        ranked_races.add(key)
        kind = 'WIN' if view.get('win_strategy') else 'R'
        arrow = confidence_arrow('roughie', row) if view.get('win_strategy') else ''
        qualification = f' {arrow}' if arrow else ''
        if 'black_book' in view:
            selected.add(black_book_key(row))
        mate = row.get('paired_with')
        pair = ' · Pair with + (Q / A2 / SRM)' if mate else ''
        roughies.append((f"R{row['race']}  {kind}  {row['meeting']}{qualification}"
                         f"{book_tag(view, row, row)}{slip_note(view, row.get('note'))}{agree_tag(row)}{pair}",
                         [row] + ([dict(mate, pair=True)] if mate else [])))

    sections = [(meeting, [row for _, row in group]) for meeting, group in groupby(races, key=lambda x: x[0])]
    if roughies and not view.get('win_strategy'):
        sections.append(('RUFFIES · LONGSHOTS · NO PROVEN EDGE', roughies))
    sweet = [(f"R{row['race']}  WIN  {row['meeting']}"
              + (f' {confidence_arrow("sweet_spot", row)}'.rstrip() if view.get('win_strategy') else '')
              + (' · Lower expectations' if row.get('sweet_spot_tier') == 'RELAXED' else '')
              + book_tag(view, row, row['selections'][0]) + slip_note(view, row.get('note'))
              + agree_tag(row['selections'][0]), row['selections'][:1])
             for row in meeting_order(view.get('sweet_spot', [])) if row.get('selections')]
    if sweet:
        sections.append(('SWEET SPOT · $4–$10 · WIN', sweet))
    if roughies and view.get('win_strategy'):
        sections.append(('ROUGHIES · $10+ · WIN', roughies))
    if 'best_exotics' in view:
        from operations.best_exotics import exotic_arrow, label
        sections.append(('BEST EXOTICS', [(f"R{row['race']}  {row['meeting']}{(' ' + exotic_arrow(row)).rstrip()} · {label(row)}", row['legs'])
                                          for row in meeting_order(view['best_exotics'])
                                          if historical or current(row)]))
    if 'black_book' in view:
        selected.update(black_book_key(row, row['selections'][0])
                        for row in view.get('sweet_spot', []) if row.get('selections'))
        sections.append(('BLACK BOOK', [(f"R{row['race']}  {row['meeting']} · {notification_note(row)}", [row])
                                        for row in book_section(view, selected)]))
    if historical:
        status = 'Historical provisional selections — expired prices'
    elif sections:
        status = ('Research selections — no approved wagers' if view.get('version') == 'V7'
                  else 'Provisional selections — no approved wagers')
        if expired:
            status += ' · Expired prices omitted'
    elif expired:
        status = 'Prices expired — no current selections'
    else:
        status = 'No current selections'
    if view.get('status_text') and (sections or view.get('win_strategy')):
        status = view['status_text']
    if view.get('win_strategy'):
        # Owner 13 Dec 09:13: no preamble on the Sweet Spot & Roughies slip; only the arrow legend and the
        # capture time remain (the full status stays in the issue reply and private receipt).
        import re
        capture = re.search(r'latest capture (\d\d:\d\d)', view.get('status_text') or '')
        status = CONFIDENCE_LEGEND + (f' · prices {capture.group(1)}' if capture else '')
        # Owner 16 Dec 10:28: the rating-factor label (V6/V7 + tips 10% + $6–7.99 5%) is no longer shown on the slip;
        # it stays in the issue reply and private receipts.
        if not sections:
            status += ' · No eligible selections'
    elif sections:
        status = f'{TAGLINE} · {status}'
    racing_date = date.fromisoformat(view['date'])
    return f"{racing_date.day} {racing_date:%B %Y}", status, sections


def runner_text(runner):
    odds = runner.get('odds')
    return f"{'+ ' if runner.get('pair') else ''}#{runner['number']} {runner['horse']}", f'${odds:.2f}' if odds is not None else '—'


def render_text(view, now, *, historical=False, headline=HEADLINE):
    racing_date, status, sections = slip(view, now, historical=historical)
    lines = [TITLE, SUBTITLE, headline, racing_date + (f" · {view['run_label']}" if view.get('run_label') else ''), status]
    for meeting, races in sections:
        lines.extend(('', meeting.upper()))
        if meeting == 'BLACK BOOK' and not races:
            lines.append(view.get('black_book_status') or 'No additional verified Black Book matches.')
        if meeting == 'BEST EXOTICS' and not races:
            lines.append('No qualifying race.')
        for label, runners in races:
            lines.append(label)
            lines.extend('  ' + '  '.join(runner_text(row)) for row in runners)
    return '\n'.join([*lines, '', FOOTER, ''])


def render_html(view, now, *, headline=HEADLINE):
    text = escape(render_text(view, now, headline=headline))
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Monty Racing Smart Tipping Slip</title><pre>' + text + '</pre></html>'


def wrap(text, font, bound):
    lines, line = [], ''
    for word in str(text).split(' '):
        trial = (line + ' ' + word).strip()
        if line and font.getlength(trial) > bound:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else []) or ['']



def meeting_order(rows):
    """Owner 15 Dec 08:52: group each section's rows by meeting, races in number order, meetings in order of their
    first race (earliest start), name as the tie-break."""
    def start(row):
        return str(row.get('scheduled_start') or '9999')
    first = {}
    for row in rows:
        key = str(row['meeting']).casefold()
        first[key] = min(first.get(key, '9999'), start(row))
    def race_no(row):
        try:
            return int(str(row['race']).lstrip('R'))
        except ValueError:
            return 99
    return sorted(rows, key=lambda r: (first[str(r['meeting']).casefold()], str(r['meeting']).casefold(), race_no(r)))

def win_rows(view, now, *, historical=False):
    """Structured Sweet Spot and roughie rows for the table slip (same selection and expiry rules as slip())."""
    current = (lambda row: True)
    if not historical:
        from monty_operations import selectable
        current = (lambda row: selectable(row, now))

    selected = set()

    def entry(row, runner, kind):
        note = ' · '.join(part.strip(' ()·') for part in slip_note(view, row.get('note')).split('  ') if part.strip(' ()·'))
        if kind == 'sweet_spot' and row.get('sweet_spot_tier') == 'RELAXED':
            note = ' · '.join(part for part in ('Lower expectations', note) if part)
        if 'black_book' in view and kind in ('sweet_spot', 'roughie'):
            selected.add(black_book_key(row, runner))
            note = ' · '.join(part for part in (note, book_tag(view, row, runner).removeprefix(' · ')) if part)
        agree = runner.get('tips') if isinstance(runner.get('tips'), int) else 0
        if agree >= 2:      # owner 23 Dec: 2+ tipsters on the horse (tracked; review end of January)
            note = ' · '.join(part for part in (note, f'{agree} tipsters agree') if part)
        if runner.get('wet'):   # owner 27 Dec: wet-form flag on Soft 6+ days
            note = ' · '.join(part for part in (note, runner['wet']) if part)
        selection = f"{runner['number']}. {runner['horse']}"
        odds = f"${runner['odds']:.2f}" if runner.get('odds') is not None else '—'
        mate = row.get('paired_with') if kind == 'roughie' else None
        if mate:
            # Owner 15 Dec 19:09: the pairing sits under the roughie as its own selection line.
            note = ' · '.join(part for part in (note, 'Pair with (Q / A2 / SRM)') if part)
            selection += f"\n+ {mate['number']}. {mate['horse']}"
            odds += '\n' + (f"${mate['odds']:.2f}" if isinstance(mate.get('odds'), (int, float)) else '—')
        return dict(meeting=f"{row['meeting']} R{row['race']}", note=note, selection=selection, odds=odds,
                    arrow=confidence_arrow(kind, row))

    sweet = [entry(row, row['selections'][0], 'sweet_spot') for row in meeting_order(view.get('sweet_spot', []))
             if row.get('selections')]
    roughies, seen = [], set()
    for row in meeting_order(view.get('daily_ruffies', [])):
        key = row['meeting'].casefold(), str(row['race'])
        if row.get('owner_system'):
            key += (str(row.get('number')),)
        if key in seen or (row.get('odds') or 0) < 10 or not current(row):
            continue
        seen.add(key)
        roughies.append(entry(row, row, 'roughie'))
    sections = [(title, rows) for title, rows in (('SWEET SPOT · $4–$10', sweet), ('BEST ROUGHIES · $10+', roughies)) if rows]
    if 'best_exotics' in view:
        from operations.best_exotics import exotic_arrow, label
        exotics = [dict(meeting=f"{row['meeting']} R{row['race']}", note=label(row), arrow=exotic_arrow(row),
                        selection='\n'.join(f"{x['number']}. {x['horse']}" for x in row['legs']),
                        odds='\n'.join(f"${x['odds']:.2f}" if x.get('odds') else '—' for x in row['legs']))
                   for row in meeting_order(view['best_exotics']) if historical or current(row)]
        sections.append(('BEST EXOTICS', exotics))
    if 'black_book' in view:
        notices = [entry(dict(row, note=notification_note(row)), row, 'black_book')
                   for row in book_section(view, selected)]
        sections.append(('BLACK BOOK', notices))
    return sections


def render_table_png(view, now, *, historical=False, headline=HEADLINE):
    """Owner 13 Dec 09:40: the clean table layout (Meeting · Selection · Odds) with the logo and confidence arrows."""
    from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

    racing_date, status, _ = slip(view, now, historical=historical)
    sections = win_rows(view, now, historical=historical)
    source = Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg'
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != MASTER_SHA256:
        raise ValueError('Approved master artwork hash mismatch')
    with Image.open(BytesIO(raw)) as original:
        logo = original.convert('RGB')
        logo.thumbnail((150, 150), Image.Resampling.LANCZOS)

    width, margin = 960, 48
    ink, grey, rule, gold = '#101010', '#6B6B6B', '#D9D9D9', '#A8862C'
    font = lambda name, size: ImageFont.truetype(name, size)
    regular, bold = 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'
    f_title, f_sub, f_head = font(bold, 46), font(bold, 34), font(bold, 40)
    f_date, f_col, f_cell, f_cell_b, f_note = font(regular, 26), font(bold, 28), font(regular, 30), font(bold, 30), font(regular, 22)
    f_arrow, f_small, f_foot = font(bold, 34), font(regular, 23), font(bold, 30)
    col_meeting, col_select, col_odds, col_arrow = margin, 370, width - margin - 58, width - margin - 18
    w_meeting, w_select = col_select - col_meeting - 20, col_odds - col_select - 150

    canvas = Image.new('RGB', (width, 4000), 'white')
    draw = ImageDraw.Draw(canvas)
    centre = width // 2
    # Owner 13 Dec 09:42: logo beside the heading, not above it.
    canvas.paste(logo, (margin, 40))
    x, y = margin + logo.width + 34, 38
    for text, f, fill, gap in ((TITLE, f_title, ink, 56), (SUBTITLE, f_sub, ink, 44), (headline, f_sub, gold, 46)):
        draw.text((x, y), text, font=f, fill=fill)
        y += gap
    weekday = date.fromisoformat(view['date']).strftime('%A')
    run = f" · {view['run_label']}" if view.get('run_label') else ''       # owner 13 Dec 11:50: 1R, 2R, ...
    draw.text((x, y), f"{weekday} {racing_date} · {view.get('version', 'V6')} Official{run}", font=f_date, fill=grey)
    y = max(y + 46, 40 + logo.height + 24)
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    y += 34
    for title, rows in sections:
        draw.text((margin, y), title, font=f_head, fill=gold)
        y += 66
        if title in ('BLACK BOOK', 'BEST EXOTICS') and not rows:
            draw.text((col_meeting, y), 'No qualifying race.' if title == 'BEST EXOTICS' else
                      view.get('black_book_status') or 'No additional verified Black Book matches.',
                      font=f_note, fill=grey)
            y += 48
            continue
        draw.text((col_meeting, y), 'Meeting', font=f_col, fill=ink)
        draw.text((col_select, y), 'Selection', font=f_col, fill=ink)
        draw.text((col_odds, y), 'Odds', font=f_col, fill=ink, anchor='ra')
        y += 46
        draw.line((margin, y, width - margin, y), fill=rule, width=2)
        for i, row in enumerate(rows):
            y += 18
            top = y
            meeting = wrap(row['meeting'], f_cell, w_meeting)
            for j, line in enumerate(meeting):
                draw.text((col_meeting, top + 38 * j), line, font=f_cell, fill=ink)
            left = top + 38 * len(meeting)
            if row['note']:
                for line in wrap(row['note'], f_note, w_meeting):
                    draw.text((col_meeting, left + 2), line, font=f_note, fill=grey)
                    left += 30
            # Astra audit #9: each runner and its price are one unit; a wrapped long name pushes the next
            # runner (and its price) down instead of letting the prices drift beside the wrong horse.
            selection, starts = [], []
            for line in row['selection'].split('\n'):
                starts.append(len(selection))
                selection += wrap(line, f_cell_b, w_select)
            for j, line in enumerate(selection):
                draw.text((col_select, top + 38 * j), line, font=f_cell_b, fill=ink)
            for j, line in enumerate(row['odds'].split('\n')):
                at = starts[j] if j < len(starts) else len(selection) + j - len(starts)
                draw.text((col_odds, top + 38 * at), line, font=f_cell, fill=ink, anchor='ra')
            if row['arrow']:
                draw.text((col_arrow, top - 2), row['arrow'], font=f_arrow, fill=gold, anchor='ma')
            y = max(left, top + 38 * len(selection)) + 16
            if i < len(rows) - 1:
                draw.line((margin, y, width - margin, y), fill=rule, width=1)
        y += 40
    if not sections:
        draw.text((centre, y), 'No eligible selections', font=f_cell, fill=grey, anchor='ma')
        y += 70
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    y += 24
    for line in wrap(status, f_small, width - 2 * margin):   # owner 13 Dec 09:45: no WIN-only footer line
        draw.text((margin, y), line, font=f_small, fill=grey)
        y += 34
    y += 24
    draw.text((centre, y), FOOTER, font=f_foot, fill=ink, anchor='ma')
    canvas = canvas.crop((0, 0, width, y + 70))
    info = PngImagePlugin.PngInfo()
    info.add_text('Monty-master-sha256', MASTER_SHA256)
    output = BytesIO()
    canvas.save(output, format='PNG', pnginfo=info)
    return output.getvalue()


def render_png(view, now, *, historical=False, headline=HEADLINE):
    if view.get('win_strategy'):
        return render_table_png(view, now, historical=historical, headline=headline)
    from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

    racing_date, status, sections = slip(view, now, historical=historical)
    source = Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg'
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != MASTER_SHA256:
        raise ValueError('Approved master artwork hash mismatch')
    with Image.open(BytesIO(raw)) as original:
        logo = original.convert('RGB')
        logo.thumbnail((194, 148), Image.Resampling.LANCZOS)

    width, margin = 960, 42
    gold, ink, gold_ink = '#D4AF37', '#101010', '#735716'
    small = ImageFont.truetype('DejaVuSans.ttf', 25)
    status_lines = wrap(status, small, width - 2 * margin)
    extra = 30 * (len(status_lines) - 1) + 34
    canvas = Image.new('RGB', (width, extra + 266 + sum(
        66 + sum(48 + 42 * len(runners) for _, runners in races) for _, races in sections)), 'white')
    draw = ImageDraw.Draw(canvas)
    normal = ImageFont.truetype('DejaVuSans.ttf', 30)
    bold = ImageFont.truetype('DejaVuSans-Bold.ttf', 30)
    title = ImageFont.truetype('DejaVuSans-Bold.ttf', 50)

    def fitted(text, font, bound):
        while font.getlength(text) > bound:
            font = font.font_variant(size=font.size - 1)
        return font

    canvas.paste(logo, (margin, 36))
    heading_x = margin + 220
    draw.text((heading_x, 38), TITLE, font=title, fill=ink)
    draw.text((heading_x, 101), SUBTITLE, font=bold, fill=ink)
    draw.text((heading_x, 141), headline, font=bold, fill=gold_ink)
    draw.text((heading_x, 182), racing_date, font=small, fill=ink)
    for i, line in enumerate(status_lines):          # long day-board status lines wrap instead of running off the page
        draw.text((margin, 229 + 30 * i), line, font=small, fill=ink)
    y = 240 + extra
    for meeting, races in sections:
        draw.rectangle((margin, y, width - margin, y + 48), fill=gold)
        heading = meeting.upper()
        draw.text((margin + 16, y + 6), heading, font=fitted(heading, bold, 840), fill=ink)
        y += 57
        for label, runners in races:
            draw.text((margin + 16, y), label, font=fitted(label, bold, 840), fill=gold_ink)
            y += 41
            for i, runner in enumerate(runners):
                name, odds = runner_text(runner)
                font = normal if i else bold
                draw.text((margin + 52, y), name, font=fitted(name, font, 655), fill=ink)
                draw.text((width - margin - 16, y), odds, font=font, fill=ink, anchor='ra')
                y += 42
            y += 7
        y += 9
    # Leave room for the footer independently of the number of selections.
    padded = Image.new('RGB', (width, canvas.height + 54), 'white')
    padded.paste(canvas, (0, 0))
    draw = ImageDraw.Draw(padded)
    draw.text((width // 2, y + 17), FOOTER, font=bold, fill=ink, anchor='ma')
    info = PngImagePlugin.PngInfo()
    info.add_text('Monty-master-sha256', MASTER_SHA256)
    output = BytesIO()
    padded.save(output, format='PNG', pnginfo=info)
    return output.getvalue()
