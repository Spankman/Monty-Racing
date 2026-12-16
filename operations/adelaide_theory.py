"""The Adelaide Theory (owner 16 Dec 2026 11:13-11:20).

Owner 11:20: every day, (1) the single best qualifier goes on the main Sweet Spot & Roughies slip as a roughie marked
only "(AT)" (no explanation), and (2) the one-per-race list goes on a separate private "Adelaide Theory" tipping slip
with green highlights (the main slip is gold, the results ticket maroon).

Owner's method: South Australian meetings, race 5 onwards, skip races with an odds-on favourite, take runners priced
about $18-$30 that have "a little bit of form" in their last 3-4 runs (not no-hopers).

Rules, fixed before any live result (research 16 Dec, Betfair 2020-Oct 2026: SA R5+ $18-30 with no odds-on
favourite was -1.3% ROI vs -5.6% elsewhere; excluding the 3 longest in the market ~+0.2%; form not testable there):
  * meeting is a South Australian track (SA_TRACKS), race number >= 5
  * favourite's captured TAB price >= $2.00 (no odds-on favourite)
  * runner's captured TAB price $18.00-$30.00 inclusive
  * form: a top-4 finish in its last 4 held runs (PuntersEdge race form cache; runs dated before race day with
    status 'ran'). No held form -> not selected (never guessed); the slip says how many were skipped for that.
One per race: the qualifier with the most top-4 finishes in its last 4, then the better (lower) barrier, then the
better last start, then the price closest to $22 (owner: "usually I pick one, around $22-$23"); skipped if the horse is already on the slip. Standalone WIN,
The best one (main slip): most top-4 finishes in its last 4, then Monty's V6 rating against its price (V6 chance ÷
market chance), then the lower barrier. Scorecard lines: 'adelaide_theory' (the main-slip pick, also on the results
ticket as (AT)) and 'adelaide_theory_slip' (every pick on the separate slip). No provider calls.
"""
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

SA_TRACKS = {'balaklava', 'bordertown', 'clare', 'gawler', 'halidon', 'mindarie halidon', 'kangaroo island',
             'kingscote', 'morphettville', 'morphettville parks', 'mount gambier', 'murray bridge', 'naracoorte',
             'oakbank', 'penola', 'port augusta', 'port lincoln', 'strathalbyn', 'ceduna', 'roxby downs', 'quorn',
             'jamestown', 'lucindale', 'kimba', 'streaky bay', 'hawker', 'penong', 'millicent'}
FIRST_RACE, MIN_FAV, LOW, HIGH, LAST_RUNS, TOP = 5, 2.0, 18.0, 30.0, 4, 4


from operations.win_strategy import CONFIDENCE_LEGEND


def _norm(text):
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in str(text or '').lower()).split())


def is_sa(meeting):
    name = _norm(meeting)
    return name in SA_TRACKS or any(name.endswith(' ' + t) for t in SA_TRACKS)


def recent(runner, day, n=LAST_RUNS):
    """Positions of the last n held runs before race day (newest first); None if no form is held."""
    runs = [r for r in runner.get('runs') or [] if r.get('status') == 'ran' and str(r.get('date') or '') < str(day)
            and isinstance(r.get('position'), int)]
    if not runs:
        return None
    runs.sort(key=lambda r: r['date'], reverse=True)
    return [r['position'] for r in runs[:n]]


def candidates(forecast, forms):
    """forms: {(meeting norm, race): {saddlecloth: pe runner}} from the PuntersEdge form cache."""
    day = forecast.get('date')
    picks, no_form = [], 0
    for race in forecast.get('races') or []:
        try:
            number = int(race['race'])
        except (KeyError, TypeError, ValueError):
            continue
        if number < FIRST_RACE or not is_sa(race.get('meeting')):
            continue
        ranked = ((race.get('models') or {}).get('V6') or {}).get('ranked_runners') or []
        prices = [r['odds'] for r in ranked if isinstance(r.get('odds'), (int, float)) and r['odds'] > 1]
        if not prices or min(prices) < MIN_FAV:
            continue
        form = forms.get((_norm(race['meeting']), number)) or {}
        for runner in ranked:
            odds = runner.get('odds')
            if not isinstance(odds, (int, float)) or not LOW <= odds <= HIGH:
                continue
            held = form.get(str(runner.get('number')))
            positions = recent(held, day) if held else None
            if positions is None:
                no_form += 1
                continue
            if min(positions) > TOP:
                continue
            barrier = held.get('barrier') if isinstance(held.get('barrier'), int) else None
            picks.append(dict(meeting=race['meeting'], race=str(number), number=str(runner['number']),
                              horse=runner.get('horse'), odds=float(odds), last=positions, barrier=barrier,
                              distance_m=race.get('provider_distance_m'), probability=runner.get('probability'),
                              market_probability=runner.get('market_probability'),
                              favourite=min(prices), captured_at=race.get('captured_at') or forecast.get('captured_at'),
                              scheduled_start=race.get('scheduled_start'), model_version='V6'))
    # Owner 16 Dec 11:12-11:17: one per race. Most top-4 finishes in the last 4 (form), then the better barrier for
    # the race (lower is better; unknown barrier ranks last), then the better last start, then price nearest $22.
    best = {}
    for p in picks:
        rank = (-sum(x <= TOP for x in p['last']), p['barrier'] if p['barrier'] is not None else 99,
                p['last'][0], abs(p['odds'] - 22.0))
        key = (_norm(p['meeting']), p['race'])
        if key not in best or rank < best[key][0]:
            best[key] = (rank, p)
    picks = [p for _, p in best.values()]
    picks.sort(key=lambda p: (p['scheduled_start'] or '', p['meeting'], int(p['race'])))
    return picks, no_form


def load_forms(sink, day):
    """{(meeting, race): {number: runner}} from the day's private PuntersEdge form cache (no provider calls)."""
    out = {}
    for item in sink.api(f'contents/pe-form-cache/{day}?ref={sink.branch}', optional=True) or []:
        if not str(item.get('name', '')).endswith('.json'):
            continue
        raw = sink.read(f"pe-form-cache/{day}/{item['name']}")
        try:
            form = json.loads(raw) if raw else None
        except ValueError:
            form = None
        if not form or not form.get('venue') or form.get('race_number') is None:
            continue
        out[(_norm(form['venue']), int(form['race_number']))] = {str(r.get('number')): r for r in form.get('runners') or []}
    return out


def merge(ledger, picks, run_no, now):
    """Cumulative over the day's manual runs, like the main slip: earlier picks keep their first published price."""
    ledger = dict(ledger or dict(schema='monty.adelaide-theory-ledger.v1', picks=[]))
    have = {(_norm(p['meeting']), p['race'], p['number']) for p in ledger['picks']}
    added = [dict(p, run_no=run_no, published_at=now.isoformat()) for p in picks
             if (_norm(p['meeting']), p['race'], p['number']) not in have]
    ledger['picks'] = ledger['picks'] + added
    ledger['run_id'] = f'adelaide-theory-{run_no}R'
    return ledger, len(added)


def value(p):
    try:
        return float(p['probability']) / float(p['market_probability'])
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return 0.0


def best(picks):
    """The one for the main slip: most top-4 finishes in the last 4, then V6 rating vs price, then lower barrier."""
    if not picks:
        return None
    return min(picks, key=lambda p: (-sum(x <= TOP for x in p['last']), -value(p),
                                     p.get('barrier') if p.get('barrier') is not None else 99))


def arrow(p):
    """Owner 16 Dec 11:36: confidence arrow on the AT slip. ↑ 3+ top-4s in the last 4 and V6 rates it at or above the
    market; ↓ only 1 top-4 and V6 rates it below the market; → everything in between."""
    top4, rated = sum(x <= TOP for x in p.get('last') or []), value(p) >= 1.0
    if top4 >= 3 and rated:
        return '↑'
    if top4 <= 1 and not rated:
        return '↓'
    return '→'


def text(day, ledger):
    from datetime import date
    d = date.fromisoformat(day)
    lines = ['MONTY RACING', 'ADELAIDE THEORY TIPPING SLIP', f'{d:%A} {d.day} {d:%B %Y}', '']
    for p in ledger['picks']:
        star = '  ★ main slip' if p.get('main') else ''
        lines += [f"{p['meeting']} R{p['race']}  WIN{star}", f"  #{p['number']} {p['horse']}  ${p['odds']:.2f} {arrow(p)}"
                  f"  · barrier {p.get('barrier') or '?'} · last {'-'.join(str(x) for x in p['last'])}"]
    if not ledger['picks']:
        lines.append('No qualifiers today.')
    lines += ['', CONFIDENCE_LEGEND, 'IN MONTY WE TRUST', '']
    return '\n'.join(lines)


def png(day, ledger):
    from datetime import date
    from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
    from operations.ticket_png import FOOTER, MASTER_SHA256, wrap
    raw = (Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg').read_bytes()
    if sha256(raw).hexdigest() != MASTER_SHA256:
        raise ValueError('Approved master artwork hash mismatch')
    with Image.open(BytesIO(raw)) as original:
        logo = original.convert('RGB')
        logo.thumbnail((150, 150), Image.Resampling.LANCZOS)
    width, margin = 960, 48
    ink, grey, rule, green = '#101010', '#6B6B6B', '#D9D9D9', '#1E7B34'     # owner 16 Dec 11:20: green highlights
    f = ImageFont.truetype
    bold, regular = 'DejaVuSans-Bold.ttf', 'DejaVuSans.ttf'
    canvas = Image.new('RGB', (width, 3000), 'white')
    draw = ImageDraw.Draw(canvas)
    canvas.paste(logo, (margin, 40))
    x, y = margin + logo.width + 34, 40
    d = date.fromisoformat(day)
    for line, font, fill, gap in (('MONTY RACING', f(bold, 46), ink, 56), ('ADELAIDE THEORY', f(bold, 36), green, 46),
                                  ('TIPPING SLIP', f(bold, 34), ink, 46)):
        draw.text((x, y), line, font=font, fill=fill)
        y += gap
    draw.text((x, y), f'{d:%A} {d.day} {d:%B %Y}', font=f(regular, 26), fill=grey)
    y = max(y + 46, 40 + logo.height + 24)
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    y += 26
    c_sel, c_odds, c_arrow = 330, width - margin - 92, width - margin - 58
    for label, col, anchor in (('Meeting', margin, 'la'), ('Selection', c_sel, 'la'), ('Odds', c_odds, 'ra')):
        draw.text((col, y), label, font=f(bold, 26), fill=ink, anchor=anchor)
    y += 42
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    for i, p in enumerate(ledger['picks']):
        y += 16
        draw.text((margin, y), f"{p['meeting']} R{p['race']}", font=f(regular, 28), fill=ink)
        draw.text((margin, y + 36), f"barrier {p.get('barrier') or '?'} · last {'-'.join(str(v) for v in p['last'])}",
                  font=f(regular, 22), fill=grey)
        for j, line in enumerate(wrap(f"{p['number']}. {p['horse']}", f(bold, 28), c_odds - c_sel - 120)):
            draw.text((c_sel, y + 36 * j), line, font=f(bold, 28), fill=ink)
        draw.text((c_odds, y), f"${p['odds']:.2f}", font=f(regular, 28), fill=ink, anchor='ra')
        draw.text((c_arrow, y - 2), arrow(p), font=f(bold, 32), fill=green, anchor='ma')
        if p.get('main'):
            draw.text((width - margin - 16, y - 2), '★', font=f(bold, 30), fill=green, anchor='ma')
        y += 80
        if i < len(ledger['picks']) - 1:
            draw.line((margin, y, width - margin, y), fill=rule, width=1)
    if not ledger['picks']:
        y += 20
        draw.text((width // 2, y), 'No qualifiers today', font=f(regular, 28), fill=grey, anchor='ma')
        y += 50
    y += 24
    draw.line((margin, y, width - margin, y), fill=rule, width=2)
    y += 20
    draw.text((margin, y), CONFIDENCE_LEGEND, font=f(regular, 23), fill=grey)
    y += 34
    draw.text((margin, y), "★ also on the main slip", font=f(regular, 23), fill=grey)
    y += 56
    draw.text((width // 2, y), FOOTER, font=f(bold, 30), fill=ink, anchor='ma')
    canvas = canvas.crop((0, 0, width, y + 70))
    info = PngImagePlugin.PngInfo()
    info.add_text('Monty-master-sha256', MASTER_SHA256)
    out = BytesIO()
    canvas.save(out, format='PNG', pnginfo=info)
    return out.getvalue()


def record(sink, day, board_path, run_no, now, on_slip=()):
    """Merge this manual run's qualifiers into the day's ledger, mark the single best for the main slip and render
    the separate green slip. Returns (files to commit, ledger, prefix)."""
    raw = sink.read(board_path + 'forecast.json')
    if not raw:
        return {}, None, None
    picks, no_form = candidates(json.loads(raw), load_forms(sink, day))
    shown = {(_norm(m), str(r), str(n)) for m, r, n in on_slip}
    picks = [p for p in picks if (_norm(p['meeting']), p['race'], p['number']) not in shown]
    ledger, added = merge(json.loads(sink.read(f'adelaide-theory/{day}.json') or b'null'), picks, run_no, now)
    ledger['skipped_no_form'] = no_form
    if not any(p.get('main') for p in ledger['picks']):      # the main-slip pick, once chosen, stays for the day
        top = best(ledger['picks'])
        if top:
            top['main'] = True
    from operations.private_delivery import encoded
    prefix = f'adelaide-theory/{day}/{run_no}R'
    files = {f'adelaide-theory/{day}.json': encoded(ledger), prefix + '.txt': text(day, ledger).encode(),
             prefix + '.png': png(day, ledger)}
    return files, ledger, prefix


def slip_rows(ledger):
    """The single main-slip pick as a roughie row: bare (AT) tag, no arrow, no pairing."""
    return [dict(p, note='  (AT)', qualification='AT', adelaide_theory=True)
            for p in (ledger or {}).get('picks', []) if p.get('main')]
