"""The Adelaide Theory (owner 16 Dec 2026 11:13-11:15): extra roughies on the main slip, marked only "(AT)".

Owner 11:15: no separate ticket and no explanation on the slip ("so I'm the only one who knows"). Qualifiers join
the ROUGHIES section of the Sweet Spot & Roughies slip with the bare tag (AT), in addition to the top-3 roughies.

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
scored as their own scorecard line ('adelaide_theory') and shown on the results ticket as (AT). No provider calls.
"""
import json

SA_TRACKS = {'balaklava', 'bordertown', 'clare', 'gawler', 'halidon', 'mindarie halidon', 'kangaroo island',
             'kingscote', 'morphettville', 'morphettville parks', 'mount gambier', 'murray bridge', 'naracoorte',
             'oakbank', 'penola', 'port augusta', 'port lincoln', 'strathalbyn', 'ceduna', 'roxby downs', 'quorn',
             'jamestown', 'lucindale', 'kimba', 'streaky bay', 'hawker', 'penong', 'millicent'}
FIRST_RACE, MIN_FAV, LOW, HIGH, LAST_RUNS, TOP = 5, 2.0, 18.0, 30.0, 4, 4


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
                              distance_m=race.get('provider_distance_m'),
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


def record(sink, day, board_path, run_no, now, on_slip=()):
    """Qualifiers for this manual run merged into the day's AT ledger. on_slip: (meeting, race, number) already shown.
    Returns (files to commit, ledger)."""
    raw = sink.read(board_path + 'forecast.json')
    if not raw:
        return {}, None
    picks, no_form = candidates(json.loads(raw), load_forms(sink, day))
    shown = {(_norm(m), str(r), str(n)) for m, r, n in on_slip}
    picks = [p for p in picks if (_norm(p['meeting']), p['race'], p['number']) not in shown]
    ledger, added = merge(json.loads(sink.read(f'adelaide-theory/{day}.json') or b'null'), picks, run_no, now)
    ledger['skipped_no_form'] = no_form
    from operations.private_delivery import encoded
    return {f'adelaide-theory/{day}.json': encoded(ledger)}, ledger


def slip_rows(ledger):
    """AT picks as roughie rows for the main slip: bare (AT) tag, no arrow, no pairing."""
    return [dict(p, note='  (AT)', qualification='AT', adelaide_theory=True) for p in (ledger or {}).get('picks', [])]
