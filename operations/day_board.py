"""Day board: today's best bets and roughies from every whole-day capture, globally reranked per engine.

Each whole-day run stores its complete candidate pool (candidate-pool.json): every eligible best-bet
candidate and every eligible $10+ roughie candidate for V6 and V7, plus the races that engine scored.
The board keeps, per race, only the latest capture that scored it, so a superseded assessment never
resurfaces and scratched runners drop out. Races inside the pre-jump freeze are removed. The pool is
then ranked again with the unchanged scores and selection rules:
  best bets: all standard qualifiers, relaxed fill to three, $4 ladder already applied per race;
  roughies: $10+, one per race, none in a best-bet race (precedence applied after best bets), all
            standard qualifiers, relaxed fill to three.
V6 and V7 are ranked separately and never averaged. The combined slip shows V6 (official engine) and
adds V7 research selections only in races V6 does not use; the audit lists agreement and disagreement.
A selection from an earlier capture keeps its earlier price, labelled with that capture's time.
Runs from before candidate pools existed fall back to their receipt's shortlists.
"""
from datetime import datetime, timedelta, timezone

BRISBANE = timezone(timedelta(hours=10))
FREEZE = timedelta(0)   # no pre-jump freeze; the board drops races at their advertised start
ENGINES = ('V6', 'V7')
STRATEGY_START = '2026-12-13'
STRATEGY_HEADLINE = 'SWEET SPOT & ROUGHIES'
STRATEGY_ID = 'sweet_spot_roughies.v1'


def strategy_active(day):
    return bool(day and day >= STRATEGY_START)


def strategy_picks(best, rough):
    from operations.daily_best_bets import pick_sweet_spot, tied_groups
    from operations.ruffies import roughie_rank

    tops = [dict({k: v for k, v in row.items() if k != 'provisional_intelligence'},
                 **row['frozen_top']) for row in best if row.get('frozen_top') and row.get('country') == 'AU']
    sweet = pick_sweet_spot(tops)
    occupied = {_key(row) for row in sweet}
    unique = {}
    ranked = sorted((row for row in rough if row['country'] == 'AU' and row['odds'] >= 10 and _key(row) not in occupied),
                    key=lambda row: roughie_rank(dict(row, provisional_intelligence={})))
    for row in ranked:
        key = _key(row)
        current = unique.get(key)
        if current is None or (row['qualification'] == 'STANDARD' and current['qualification'] != 'STANDARD'):
            unique[key] = row
    ranked = [row for row in ranked if unique[_key(row)] is row]
    standard = [row for row in ranked if row['qualification'] == 'STANDARD']
    relaxed = [row for row in ranked if row['qualification'] == 'RELAXED']
    if len(standard) < 3:
        standard += tied_groups(relaxed, lambda row: row['ruffy_score'], minimum=3 - len(standard))
    selected = {_key(row) for row in standard}
    return sweet, [dict(row) for row in ranked if _key(row) in selected]


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def _key(row):
    return row.get('country', 'AU'), row['meeting'].casefold(), str(row['race'])


def pool_document(forecast, now):
    """The complete candidate pool of one capture, for private storage (both engines)."""
    from operations.daily_best_bets import candidate_pool
    from operations.ruffies import roughie_pool
    races = forecast.get('races', [])
    out = dict(schema='monty.candidate-pool.v1', run_id=forecast.get('run_id'), captured_at=forecast.get('captured_at'),
               engines={}, official_top_recorded=True)
    for version in ENGINES:
        scored = [dict(country=r['country'], meeting=r['meeting'], race=str(r['race']), scheduled_start=r.get('scheduled_start'),
                       race_class=r.get('provider_race_class'),
                       field_size=len((r.get('models') or {}).get(version, {}).get('ranked_runners') or []) or None)
                  for r in races if (r.get('models') or {}).get(version, {}).get('status') == 'SCORED'
                  and not r.get('single_race_assessment')]
        out['engines'][version] = dict(
            assessed_races=scored,
            best_bets=list(candidate_pool(forecast, version, now).values()),
            roughies=[_slim(r) for r in roughie_pool(races, version, now).values()])
    return out


ROUGHIE_FIELDS = ('country', 'meeting', 'race', 'number', 'horse', 'odds', 'bookmaker', 'ruffy_score',
                  'numerical_expected_value', 'qualification', 'scheduled_start', 'captured_at', 'price_observed_at',
                  'price_valid_until', 'race_price_observed_at', 'model_probability', 'normalised_market_probability',
                  'model_rank', 'market_rank', 'model_version')


def _slim(row):
    """Keep what ranking, display and later audit need (scores, prices, times, PI contribution)."""
    out = {k: row[k] for k in ROUGHIE_FIELDS if k in row}
    pi = row.get('provisional_intelligence')
    if pi:
        out['provisional_intelligence'] = {k: pi[k] for k in ('version', 'pi_probability', 'pi_ruffy_score', 'signals') if k in pi}
    return out


def _legacy(receipt, version, starts):
    """Older runs: only their shortlists are known; they count as assessing just those races."""
    best = [dict(r, scheduled_start=r.get('scheduled_start') or starts.get(_key(r)))
            for r in (receipt.get('daily_best_bet_tracking') or {}).get(version) or []]
    rough = list((receipt.get('daily_roughie_tracking') or {}).get(version) or [])
    assessed = {_key(r): dict(country=r.get('country', 'AU'), meeting=r['meeting'], race=str(r['race']),
                              scheduled_start=r.get('scheduled_start')) for r in best + rough}
    return dict(assessed_races=list(assessed.values()), best_bets=best, roughies=rough)


def board(runs, now, version='V6', current_run=None):
    """runs: [dict(run_id, captured_at, pool | receipt (+starts))]. Returns ranked best bets and roughies."""
    from operations.daily_best_bets import pick_best_bets, pick_sweet_spot
    from operations.ruffies import pick_roughies
    from operations.meeting_names import race_tags
    latest = {}                      # race -> (captured_at, run_id, engine pool)
    classes = {}
    for run in sorted(runs, key=lambda r: r['captured_at'] or ''):
        pool = (run.get('pool') or {}).get('engines', {}).get(version) if run.get('pool') else \
            _legacy(run.get('receipt') or {}, version, run.get('starts') or {})
        if not pool:
            continue
        for race in pool['assessed_races']:
            latest[_key(race)] = (run['captured_at'], run['run_id'], pool, race.get('scheduled_start'))
            classes[_key(race)] = (race.get('race_class'), race.get('field_size'))

    def open_(start):
        return bool(start) and _ts(start) > now + FREEZE

    best, rough = [], []
    for key, (captured, run_id, pool, start) in latest.items():
        if not open_(start):
            continue
        tag = dict(assessed_at=captured, run_id=run_id, engine=version)
        best += [dict(r, **tag) for r in pool['best_bets'] if _key(r) == key]
        rough += [dict(r, **tag) for r in pool['roughies'] if _key(r) == key and (r.get('odds') or 0) >= 10]
    best_rows = pick_best_bets(best)
    taken = {_key(r) for r in best_rows}
    rough_rows = pick_roughies([r for r in rough if _key(r) not in taken])
    active = strategy_active(now.astimezone(BRISBANE).date().isoformat()) and version == 'V6'
    sweet_rows, strategy_roughies = strategy_picks(best, rough) if active else (pick_sweet_spot(best), [])

    def note(row, valid_until):
        current = row['run_id'] == current_run and valid_until and now < _ts(valid_until)
        seen = row.get('price_observed_at') or row.get('race_price_observed_at') or row['assessed_at']
        return '' if current else f"  ({_ts(seen).astimezone(BRISBANE):%-I:%M} price)"

    for row in best_rows:
        row['note'] = note(row, row.get('capture_valid_until') or _valid(row))
    for row in rough_rows + strategy_roughies:
        row['note'] = note(row, row.get('price_valid_until'))
    for row in sweet_rows:
        row['note'] = note(row, row.get('capture_valid_until') or _valid(row))
    for row in best_rows + rough_rows + sweet_rows + strategy_roughies:
        for tag in race_tags(*classes.get(_key(row), (None, None))):
            row['note'] = row['note'] + f'  · {tag}'
    return dict(best_bets=best_rows, roughies=rough_rows, sweet_spot=sweet_rows, strategy_roughies=strategy_roughies, races_considered=len(latest),
                earlier_prices=sum(bool(r['note']) for r in best_rows + rough_rows))


def _valid(row):
    try:
        return (_ts(row['assessed_at']) + timedelta(minutes=5)).isoformat()
    except (KeyError, ValueError, TypeError):
        return None


def combined(boards, v7_display_limit=3):
    """V6 selections, plus V7 research selections only in races V6 does not use. No race appears twice.
    At most v7_display_limit V7 best bets and roughies are added to keep the slip compact; the full V7
    ranking stays in day-board.json and the audit."""
    v6, v7 = boards['V6'], boards.get('V7') or dict(best_bets=[], roughies=[])
    used = {_key(r) for r in v6['best_bets'] + v6['roughies']}
    extra_best = [dict(r, note=r['note'] + '  · V7 research') for r in v7['best_bets'] if _key(r) not in used][:v7_display_limit]
    used |= {_key(r) for r in extra_best}
    extra_rough = [dict(r, note=r['note'] + '  · V7 research') for r in v7['roughies']
                   if _key(r) not in used][:v7_display_limit]
    return dict(best_bets=v6['best_bets'] + extra_best, roughies=v6['roughies'] + extra_rough,
                earlier_prices=sum(bool(r['note'].split('  · V7')[0]) for r in
                                   v6['best_bets'] + v6['roughies'] + extra_best + extra_rough))


def audit(boards):
    """Plain-text engine agreement/disagreement per race (private audit file)."""
    rows = {}
    for version, b in boards.items():
        for kind, items in (('best bet', b['best_bets']), ('roughie', b['roughies'])):
            for r in items:
                pick = '#' + str(r.get('primary_number') or r.get('number'))
                rows.setdefault(_key(r), {})[version] = f"{kind} {pick}"
    lines = ['MONTY DAY BOARD — ENGINE AUDIT (V6 official · V7 research only)', '']
    for key in sorted(rows, key=lambda k: (k[1], int(k[2]))):
        picks = rows[key]
        verdict = ('AGREE' if picks.get('V6') == picks.get('V7') else
                   'V6 ONLY' if 'V7' not in picks else 'V7 ONLY' if 'V6' not in picks else 'DISAGREE')
        lines.append(f"{key[1].title()} R{key[2]}: V6 {picks.get('V6', '—')} · V7 {picks.get('V7', '—')} · {verdict}")
    return '\n'.join(lines) + '\n'


def view(day, merged):
    """A slip view for operations.ticket_png (render with historical=True; closed races already dropped)."""
    races = [dict(country=r.get('country', 'AU'), meeting=r['meeting'], race=str(r['race']),
                  scheduled_start=r['scheduled_start'], captured_at=r['assessed_at'], note=r['note'],
                  result=dict(ordered_selections=r['selections'], progression_bet_type=r['assessment_type']))
             for r in merged['best_bets']]
    status = 'Day board — provisional selections, no approved wagers'
    if merged['earlier_prices']:
        status += ' · bracketed times are earlier prices, recheck before betting'
    return dict(date=day, version='V6', races=races, daily_ruffies=merged['roughies'], status_text=status)


def sweet_view(day, boards):
    """Owner 12 Dec Sweet Spot ticket: V6 official only, each a standalone WIN on the top-rated runner."""
    races = [dict(country=r.get('country', 'AU'), meeting=r['meeting'], race=str(r['race']),
                  scheduled_start=r['scheduled_start'], captured_at=r['assessed_at'], note=r['note'],
                  result=dict(ordered_selections=r['selections'][:1], progression_bet_type='WIN'))
             for r in boards['V6'].get('sweet_spot', [])]
    status = 'Sweet Spot — best bets paying $4 to $10 · provisional, no approved wagers'
    if any(r['note'] for r in boards['V6'].get('sweet_spot', [])):
        status += ' · bracketed times are earlier prices, recheck before betting'
    return dict(date=day, version='V6', races=races, daily_ruffies=[], status_text=status)


def daily_view(day, merged, boards):
    if not strategy_active(day):
        return view(day, merged)
    result = sweet_view(day, boards)
    result['daily_ruffies'] = [
        dict(row, note=(row.get('note') or '') + (' · relaxed' if row['qualification'] == 'RELAXED' else ''))
        for row in boards['V6']['strategy_roughies']]
    result['status_text'] = 'WIN assessments only · provisional, no approved wagers'
    result['headline'] = STRATEGY_HEADLINE
    for race in result['races']:
        race['result']['progression_bet_type'] = 'SS_WIN'
    for race, row in zip(result['races'], boards['V6']['sweet_spot']):
        label = ' · relaxed' if row['qualification'] == 'RELAXED' else ''
        race['note'] = f"  (capture {_ts(row['assessed_at']).astimezone(BRISBANE):%H:%M:%S} AEST)" + race['note'] + label
    for row in result['daily_ruffies']:
        row['note'] = f"  (capture {_ts(row['assessed_at']).astimezone(BRISBANE):%H:%M:%S} AEST)" + row['note']
    return result


def plus_sweet_view(day, merged, boards):
    """Owner 12 Dec: the main slip with the Sweet Spot section added (V6 official)."""
    v = view(day, merged)
    v['sweet_spot'] = boards['V6'].get('sweet_spot', [])
    return v


def tickets(day, merged, boards, now, render_png, render_text):
    """Sweet Spot and merged (best bets, roughies + Sweet Spot) ticket files, keyed by file name."""
    sweet = sweet_view(day, boards)
    plus = daily_view(day, merged, boards) if strategy_active(day) else plus_sweet_view(day, merged, boards)
    return {'sweet-spot.txt': render_text(sweet, now, historical=True, headline='SWEET SPOT').encode(),
            'sweet-spot.png': render_png(sweet, now, historical=True, headline='SWEET SPOT'),
            'day-board-plus-sweet.txt': render_text(plus, now, historical=True,
                                                    headline=plus.get('headline', 'BEST BETS · ROUGHIES · SWEET SPOT')).encode(),
            'day-board-plus-sweet.png': render_png(plus, now, historical=True, headline=plus.get('headline', 'BEST BETS · ROUGHIES · SWEET SPOT'))}


def sweet_ledger(day, boards, run_id, now, existing):
    """Owner 12 Dec: Sweet Spot scorecard. The FIRST published Sweet Spot ticket of the day is the one scored
    (later revisions are research only), so the ledger is written once and never overwritten."""
    if existing:
        return None
    picks = [dict(model='V6', meeting=r['meeting'], race=str(r['race']), primary_number=str(r['primary_number']),
                  odds=r.get('odds'), probability=r.get('probability'), qualification=r.get('qualification'),
                  assessment_type='WIN', selections=r.get('selections', [])[:1]) for r in boards['V6'].get('sweet_spot', [])]
    roughies = [{k: r[k] for k in ('meeting', 'race', 'number', 'horse', 'odds', 'qualification', 'ruffy_score')}
               for r in boards['V6'].get('strategy_roughies', [])] if strategy_active(day) else []
    if not (picks or roughies):
        return None
    return dict(schema='monty.sweet-spot-ledger.v1', date=day, first_published_at=now.isoformat(),
                run_id=run_id, rule='SWEET_SPOT_4_10_TIED_GROUPS', picks=picks, roughies=roughies)


def gather(sink, day, current, *, branch):
    """Today's whole-day runs from the private archive plus the current one; current = (run_id, receipt, pool, races)."""
    import json
    runs = []
    for entry in sink.api(f'contents/runs/{day}?ref={branch}', optional=True) or []:
        run_id = entry.get('name')
        if entry.get('type') != 'dir' or run_id == current[0]:
            continue
        raw = sink.read(f'runs/{day}/{run_id}/receipt.json')
        if not raw:
            continue
        receipt = json.loads(raw)
        if receipt.get('daily_selection_rule') != 'best_bet_race_precedence.v1':
            continue  # single-race runs are not part of the day board
        pool_raw = sink.read(f'runs/{day}/{run_id}/candidate-pool.json')
        run = dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt,
                   pool=json.loads(pool_raw) if pool_raw else None, starts={})
        if strategy_active(day) and not (run['pool'] or {}).get('official_top_recorded'):
            from hashlib import sha256
            raw_forecast = sink.read(f'runs/{day}/{run_id}/forecast.json')
            if raw_forecast and sha256(raw_forecast).hexdigest() == receipt.get('forecast_sha256'):
                saved = json.loads(raw_forecast)
                if saved.get('date') == day and str(saved.get('run_id')) == str(run_id):
                    run['pool'] = pool_document(saved, now=_ts(current[1]['captured_at']))
        if not run['pool'] and any(not r.get('scheduled_start') for r in
                                   (receipt.get('daily_best_bet_tracking') or {}).get('V6') or []):
            forecast = sink.read(f'runs/{day}/{run_id}/forecast.json')
            if forecast:
                run['starts'] = {_key(r): r.get('scheduled_start') for r in json.loads(forecast).get('races', [])}
        runs.append(run)
    run_id, receipt, pool, races = current
    runs.append(dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt, pool=pool,
                     starts={_key(r): r.get('scheduled_start') for r in races}))
    return runs
