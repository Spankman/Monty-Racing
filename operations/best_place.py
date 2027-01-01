"""BEST PLACE slip (owner 23 Dec 2026): place-only bets, blue highlights.

Rules (owner):
* Place only. The place price must be $4 or better. Owner chose option 1: the place price is estimated from the
  win market (no place odds are captured); results settle on the real place dividends.
* Only races with 8+ runners after scratchings (3 places pay). If a late scratching changes that, so be it.
* Genuine place value across every runner: model chance of a top 3 x estimated place price, best first.
  A roughie only appears if it earns its spot on that measure.
* At least 3 a day, more when there is value (value > 1). If fewer than 3 reach $4, top up with the best just under
  $4 (TOP_UP_FLOOR), marked "top-up".
"""
from datetime import datetime

PRICE_FLOOR = 4.0
TOP_UP_FLOOR = 3.5
MIN_FIELD = 8
MIN_PICKS = 3
TIE_DECIMALS = 4               # owner 27 Dec: equal ratings at 4 decimals, as the other slips
PLACE_TAKEOUT = 0.145          # (no longer used for the estimate; kept for reference)
PLACE_FRACTION = 0.25          # est. place price = 1 + (win - 1) / 4, owner 26 Dec
MODEL = 'V6'
PLACE_MARKETS = ('PLC', 'PLACE')   # the results feed labels place dividends "PLC" (26 Dec: tickets showed div due)
MIN_TOP3 = 0.20                # owner 23 Dec 12:15 (was 0.15 at 12:08): genuine place bets, not long shots drifting in on value
MAX_WIN = 31.0                 # ... and a win price cap
BLUE, BLUE_DARK = '#1F5FBF', '#173F7A'


def place_chances(probs):
    """P(top 3) for each runner (Harville): first, second or third."""
    n = len(probs)
    res = []
    for i in range(n):
        pi = probs[i]
        p = pi
        for j in range(n):
            if j == i:
                continue
            pj = probs[j]
            if pj >= 1:
                continue
            p += pj * pi / (1 - pj)
            for k in range(n):
                if k in (i, j):
                    continue
                pk = probs[k]
                rest = 1 - pj - pk
                if rest <= 0:
                    continue
                p += pj * (pk / (1 - pj)) * (pi / rest)
        res.append(min(1.0, p))
    return res


def _local(now):
    from zoneinfo import ZoneInfo
    return f"{now.astimezone(ZoneInfo('Australia/Brisbane')):%H:%M} AEST"


def _when(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def picks(forecast, now, keep=None, *, v7_blended=None):
    """Ranked BEST PLACE picks from one forecast (dicts ready for the slip and the ledger)."""
    from operations.v7_form_ledger import assessment_model
    from operations.meeting_names import normal
    found = []
    key = lambda r: (r.get('country'), normal(r.get('meeting')), str(r.get('race')))
    blended = {key(r): r for r in (v7_blended or {}).get('races', ())}
    for race in (forecast or {}).get('races') or []:
        try:
            if race.get('scheduled_start') and _when(race['scheduled_start']) <= now:
                continue
        except ValueError:
            pass
        engine = assessment_model(race)
        source = blended.get(key(race), race) if engine == 'V7' else race
        runners = [r for r in ((source.get('models') or {}).get(engine) or {}).get('ranked_runners') or []
                   if isinstance(r.get('probability'), (int, float)) and isinstance(r.get('odds'), (int, float))
                   and r['odds'] > 1]
        if len(runners) < MIN_FIELD:
            continue
        total_model = sum(r['probability'] for r in runners)
        total_market = sum(1 / r['odds'] for r in runners)
        if total_model <= 0 or total_market <= 0:
            continue
        model = place_chances([r['probability'] / total_model for r in runners])
        market = place_chances([(1 / r['odds']) / total_market for r in runners])
        for r, p_model, q_market in zip(runners, model, market):
            if q_market <= 0 or p_model < MIN_TOP3 or r['odds'] > MAX_WIN:
                continue
            # Owner 26 Dec: calibrated to what actually pays. The old pool formula ((1 - takeout) / top-3 chance)
            # ran high (Jenni Divine est. $4.65, paid $2.60 tote / $3.00 fixed). Bookmaker place terms
            # (~1/4 of the win odds) matched the real dividends far better.
            price = round(max(1.04, 1 + (r['odds'] - 1) * PLACE_FRACTION), 2)
            found.append(dict(meeting=race['meeting'], race=str(race['race']), number=int(r['number']), horse=r['horse'],
                              win_odds=r['odds'], place_price=price, place_chance=round(p_model, 4),
                              value=round(p_model * price, 4), field=len(runners),
                              scheduled_start=race.get('scheduled_start'), country=race.get('country', 'AU'),
                              **({'model_version': engine} if engine != MODEL else {})))
    if keep is not None:         # owner 26 Dec: recent-form filter (see form_filter)
        found = [f for f in found if keep(f)]
    best_per_race = {}
    for f in sorted(found, key=lambda f: -f['value']):
        best_per_race.setdefault((f['meeting'].casefold(), f['race']), []).append(f)
    # Owner 27 Dec: the tied-group rule, like Sweet Spot and roughies. Best per race first, ranked by value
    # (equal at TIE_DECIMALS); take whole equal groups from the top until at least MIN_PICKS, then stop.
    def best_per(rows):
        out = {}
        for f in sorted(rows, key=lambda f: -f['value']):
            out.setdefault((f['meeting'].casefold(), f['race']), f)
        return sorted(out.values(), key=lambda f: -f['value'])

    def groups(rows, have, top_up=False):
        picked = []
        while rows and have + len(picked) < MIN_PICKS:
            level = round(rows[0]['value'], TIE_DECIMALS)
            picked += [dict(f, top_up=top_up) for f in rows if round(f['value'], TIE_DECIMALS) == level]
            rows = [f for f in rows if round(f['value'], TIE_DECIMALS) != level]
        return picked

    chosen = groups(best_per([f for f in found if f['place_price'] >= PRICE_FLOOR]), 0)
    if len(chosen) < MIN_PICKS:        # top up just under $4, marked, in races not already used
        used = {(c['meeting'].casefold(), c['race']) for c in chosen}
        spare = [f for f in found if TOP_UP_FLOOR <= f['place_price'] < PRICE_FLOOR
                 and (f['meeting'].casefold(), f['race']) not in used]
        chosen += groups(best_per(spare), len(chosen), top_up=True)
    # Owner 26 Dec: show them bundled by meeting, in race order (picked by value above, displayed in card order).
    from operations.ticket_png import meeting_order     # same order as the main slip: meetings by first race
    return meeting_order(chosen)


def first_of_day(runs):
    """Every distinct BEST PLACE pick across the day's runs, earliest first (one per race)."""
    out, seen = [], set()
    for run in runs or []:
        for p in run.get('best_place') or []:
            key = (str(p['meeting']).casefold(), str(p['race']))
            if key not in seen:
                seen.add(key)
                out.append(dict(p, run_no=run.get('run_no')))
    return out


def arrow(p):
    """Same arrows as the other slips: up = value 1.2+, down = top-up or value under 1."""
    if p.get('top_up') or p['value'] < 1:
        return '↓'
    return '↑' if p['value'] >= 1.2 else '→'


def note(p):
    parts = [f"{p['place_chance'] * 100:.0f}% top-3 · value {(p['value'] - 1) * 100:+.0f}%"]
    if p.get('top_up'):
        parts.append('top-up (under $4)')
    return ' · '.join(parts)


def render_text(day, rows, now, run_no):
    from operations.ticket_png import FOOTER, TITLE
    lines = [TITLE, 'BEST PLACE · PLACE ONLY', f'{day} · {run_no}R · est. place prices {_local(now)}', '']
    if not rows:
        lines.append('No qualifying race (8+ runners, place $4+).')
    for p in rows:
        lines += [f"R{p['race']}  PLACE  {p['meeting']} {arrow(p)} · {note(p)}",
                  f"    {p['number']}. {p['horse']}  ${p['place_price']:.2f} place (win ${p['win_odds']:.2f})"]
    lines += ['', 'Confidence level: ↑ stronger · → standard · ↓ weaker',
              'Place prices are estimates from the win market; results settle on the real place dividends.',
              '8+ runners at selection. $1 place each.', '', FOOTER, '']
    return '\n'.join(lines)


def render_png(day, rows, now, run_no):
    """Same table layout as the main slip, with blue highlights so it is easy to tell apart."""
    from hashlib import sha256
    from io import BytesIO
    from pathlib import Path
    from datetime import date
    from PIL import Image, ImageDraw, ImageFont
    from operations.ticket_png import FOOTER, MASTER_SHA256, SUBTITLE, TITLE, wrap
    raw = (Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg').read_bytes()
    if sha256(raw).hexdigest() != MASTER_SHA256:
        raise ValueError('Approved master artwork hash mismatch')
    with Image.open(BytesIO(raw)) as original:
        logo = original.convert('RGB')
        logo.thumbnail((150, 150), Image.Resampling.LANCZOS)
    width, margin = 960, 48
    ink, grey, rule = '#101010', '#6B6B6B', '#D9D9D9'
    font = lambda name, size: ImageFont.truetype(name, size)
    regular, bold = 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'
    f_title, f_sub, f_head = font(bold, 46), font(bold, 34), font(bold, 40)
    f_date, f_col, f_cell, f_cell_b, f_note = font(regular, 26), font(bold, 28), font(regular, 30), font(bold, 30), font(regular, 22)
    f_arrow, f_small, f_foot = font(bold, 34), font(regular, 23), font(bold, 30)
    col_meeting, col_select, col_odds, col_arrow = margin, 370, width - margin - 58, width - margin - 18
    w_meeting, w_select = col_select - col_meeting - 20, col_odds - col_select - 150
    from operations import silks
    if silks.CARD:
        w_meeting -= 36
    canvas = Image.new('RGB', (width, 3000), 'white')
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, width, 12), fill=BLUE)
    canvas.paste(logo, (margin, 40))
    x, y = margin + logo.width + 34, 38
    for text, f, fill, gap in ((TITLE, f_title, ink, 56), (SUBTITLE, f_sub, ink, 44), ('BEST PLACE · PLACE ONLY', f_sub, BLUE, 46)):
        draw.text((x, y), text, font=f, fill=fill)
        y += gap
    weekday = date.fromisoformat(day).strftime('%A')
    draw.text((x, y), f"{weekday} {date.fromisoformat(day):%d %b %Y} · {run_no}R · prices {_local(now)}", font=f_date, fill=grey)
    y = max(y + 46, 40 + logo.height + 24)
    draw.line((margin, y, width - margin, y), fill=BLUE, width=3)
    y += 34
    draw.text((margin, y), 'BEST PLACE', font=f_head, fill=BLUE)
    y += 66
    if not rows:
        draw.text((col_meeting, y), 'No qualifying race (8+ runners, place $4+).', font=f_note, fill=grey)
        y += 48
    else:
        draw.text((col_meeting, y), 'Meeting', font=f_col, fill=ink)
        draw.text((col_select, y), 'Selection', font=f_col, fill=ink)
        draw.text((col_odds, y), 'Place', font=f_col, fill=ink, anchor='ra')
        y += 46
        draw.line((margin, y, width - margin, y), fill=rule, width=1)
        y += 18
        for p in rows:
            top = y
            meeting = wrap(f"{p['meeting']} R{p['race']}", f_cell, w_meeting)
            selection = wrap(f"{p['number']}. {p['horse']}", f_cell_b, w_select)
            silks.draw(canvas, col_select - 42, top - 1, 37, f"{p['meeting']} R{p['race']}", f"{p['number']}. {p['horse']}")
            for j, line in enumerate(meeting):
                draw.text((col_meeting, top + 38 * j), line, font=f_cell, fill=ink)
            for j, line in enumerate(selection):
                draw.text((col_select, top + 38 * j), line, font=f_cell_b, fill=ink)
            draw.text((col_odds, top), f"${p['place_price']:.2f}", font=f_cell_b, fill=BLUE_DARK, anchor='ra')
            draw.text((col_arrow, top - 2), arrow(p), font=f_arrow, fill=BLUE, anchor='ma')
            y = top + 38 * max(len(meeting), len(selection))
            for line in wrap(note(p), f_note, w_select + 150):
                draw.text((col_select, y), line, font=f_note, fill=grey)
                y += 30
            y += 18
            draw.line((margin, y, width - margin, y), fill=rule, width=1)
            y += 18
    y += 10
    for line in ('Confidence level: ↑ stronger · → standard · ↓ weaker',
                 'Est. place prices from the win market · settled on real dividends.',
                 '8+ runners at selection · $1 place each.'):
        draw.text((margin, y), line, font=f_small, fill=grey)
        y += 32
    y += 20
    draw.text((width // 2, y), FOOTER, font=f_foot, fill=BLUE, anchor='ma')
    y += 60
    draw.rectangle((0, y, width, y + 12), fill=BLUE)
    out = BytesIO()
    canvas.crop((0, 0, width, y + 12)).save(out, 'PNG')
    return out.getvalue()


def merge_forecasts(docs):
    """One forecast covering every race captured today, each race from its newest capture. A single-race run
    (RM6, or one named race) that lands last must not hide the rest of the card (1 Jan 2027: blank slip)."""
    from operations.meeting_names import normal
    docs = sorted((d for d in docs if d and d.get('races')), key=lambda d: str(d.get('captured_at') or ''))
    if not docs:
        return None
    races = {}
    for doc in docs:
        for race in doc['races']:
            races[(race.get('country', 'AU'), normal(race.get('meeting')), str(race.get('race')))] = race
    return dict(docs[-1], races=list(races.values()))


def forecast_for(sink, day, board_path):
    """The board's own forecast, else every race captured today (rebuild boards carry none)."""
    import json
    raw = sink.read(board_path.rstrip('/') + '/forecast.json')
    if raw:
        doc = json.loads(raw)
        if doc.get('races'):
            return doc
    docs = []
    for item in sink.api(f'contents/runs/{day}?ref={sink.branch}', optional=True) or []:
        if item.get('type') == 'dir':
            raw = sink.read(f"runs/{day}/{item['name']}/forecast.json")
            if raw:
                docs.append(json.loads(raw))
    if docs:
        return merge_forecasts(docs)
    path = json.loads(sink.read(f'daily/{day}/latest.json') or b'{}').get('forecast_path')
    raw = sink.read(path) if path else None
    doc = json.loads(raw) if raw else {}
    return doc if doc.get('races') else None


def place_dividend(race, number):
    """Real place dividend per $1 (tote mid-dividend first, then fixed), or None."""
    straight = (race.get('dividends') or {}).get('straight') or []
    for product in ('MIDDIV', 'FIXED'):
        for d in straight:
            if d.get('market') in PLACE_MARKETS and d.get('product') == product and int(d.get('number', 0)) == number:
                return float(d['amount'])
    return None


def settle(p, race):
    """(result, paid, staked, back) for one $1 place bet."""
    from operations.scorecard import placings
    if race is None:
        return 'NO RESULT YET', '—', 0.0, 0.0
    number = int(p['number'])
    if race.get('status') == 'abandoned' or number in {int(x) for x in race.get('scratched') or []}:
        return 'SCR', '—', 0.0, 0.0
    div = place_dividend(race, number)
    position = placings(race).get(number)
    if div:
        return {1: '1st', 2: '2nd', 3: '3rd'}.get(position, 'PLACED'), f'${div:.2f}', 1.0, div
    if race.get('status') != 'final':
        return 'NO RESULT YET', '—', 0.0, 0.0
    if position in (1, 2, 3) and not any(d.get('market') in PLACE_MARKETS for d in (race.get('dividends') or {}).get('straight') or []):
        return {1: '1st', 2: '2nd', 3: '3rd'}[position], 'div due', 1.0, 0.0
    return ('unplaced' if position is None else f'{position}th'), '—', 1.0, 0.0
