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
from hashlib import sha256

from operations import win_strategy

BRISBANE = timezone(timedelta(hours=10))
FREEZE = timedelta(0)   # no pre-jump freeze; the board drops races at their advertised start
ENGINES = ('V6', 'V7')


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def _key(row):
    return row.get('country', 'AU'), row['meeting'].casefold(), str(row['race'])


def pool_document(forecast, now):
    """The complete candidate pool of one capture, for private storage (both engines)."""
    from operations.daily_best_bets import candidate_pool
    from operations.ruffies import roughie_pool
    from operations import tips_blend, v7_form_ledger
    frozen_forecast = forecast
    baseline = v7_form_ledger.without_form(forecast, now) if any(
        (((r.get('models') or {}).get('V7') or {}).get('v7_form_ledger') or {}).get('without')
        for r in forecast.get('races', ())) else None
    paired = {'forecast': baseline} if baseline is not None else None
    forecast, tips_summary = tips_blend.apply(forecast, **({'paired': paired} if paired else {}))          # owner 14 Dec: V6 + tips 10% (official from 15 Dec)
    races = forecast.get('races', [])
    out = dict(schema='monty.candidate-pool.v1', run_id=forecast.get('run_id'), captured_at=forecast.get('captured_at'),
               provider=forecast.get('provider'), engines={}, tips_factor=tips_summary)
    from operations.black_book_slip import START, verified_fields
    if (forecast.get('date') or '') >= START:
        out['black_book_fields'] = verified_fields(races)
        adjusted_races = [r for r in races if v7_form_ledger.assessment_model(r) == 'V7']
        if adjusted_races:
            out['v7_form_exotic_fields'] = verified_fields(adjusted_races, version='V7')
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
        if version == 'V7' and win_strategy.active(forecast.get('date')):
            # Record candidate generation separately from the immutable V7 engine identity.
            import os, re
            runtime_sha = os.environ.get('GITHUB_SHA', '')
            out['engines'][version]['daily_weighting'] = dict(
                revision='V7-DAILY-PI-20261221.3',
                workflow_commit=runtime_sha if re.fullmatch(r'[0-9a-f]{40}', runtime_sha) else None,
                assessed_races=len(scored))
            if paired:
                out['engines'][version]['daily_weighting']['form_revision'] = v7_form_ledger.REVISION
                old = paired.get('result', baseline)
                out['v7_form_baseline_pool'] = dict(
                    assessed_races=scored,
                    best_bets=list(candidate_pool(old, version, now).values()),
                    roughies=[_slim(r) for r in roughie_pool(old['races'], version, now).values()],
                    sweet_candidates=list(candidate_pool(old, version, now, intelligence=True, top_rated=True).values()))
            # Owner 15 Dec 08:35: V7 runs the same Sweet Spot rule; its picks join the slip in races V6 doesn't use.
            out['engines'][version]['sweet_candidates'] = list(
                candidate_pool(forecast, version, now, intelligence=True, top_rated=True).values())
        if version == 'V6' and win_strategy.active(forecast.get('date')):
            from operations.sweet_fallback import ENABLED, relaxed_rows
            leaders = candidate_pool(forecast, version, now, intelligence=False, top_rated=True)
            out['engines'][version]['sweet_candidates'] = list(leaders.values())
            if forecast['date'] >= ENABLED:
                frozen_leaders = (candidate_pool(frozen_forecast, version, now, intelligence=False, top_rated=True)
                                  if tips_summary.get('races_blended') else leaders)
                out['engines'][version]['sweet_alternatives'] = relaxed_rows(frozen_forecast, frozen_leaders, now)
    return out


ROUGHIE_FIELDS = ('country', 'meeting', 'race', 'number', 'horse', 'odds', 'bookmaker', 'ruffy_score',
                  'numerical_expected_value', 'qualification', 'scheduled_start', 'captured_at', 'price_observed_at',
                  'price_valid_until', 'race_price_observed_at', 'model_probability', 'normalised_market_probability',
                  'model_rank', 'market_rank', 'model_version',
                  # Astra audit #8: the $30 open-race roughie needs the favourite's price at the board's re-check.
                  'favourite_odds', 'open_race_factor', 'ruffy_score_raw',
                  'tips')                         # owner 23 Dec: "tipsters agree" flag on the slip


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


def strategy_roughies(rows, sweet_spot, *, national_rule=False, today=None, intelligence=False):
    from operations.daily_best_bets import tied_groups
    from operations.ruffies import roughie_rank

    used = {_key(row) for row in sweet_spot}
    def genuine_rank(row):
        return roughie_rank(row if intelligence else dict(row, provisional_intelligence={}))

    from operations.ruffies import roughie_price_ok
    ranked = sorted((row for row in rows if roughie_price_ok(row['odds'], today, row.get('favourite_odds'))), key=genuine_rank)
    if national_rule:
        # Owner 15 Dec 08:43 (Y): the 12 Dec national rule — one per race, whole equal-Ruffy groups from the top
        # until at least three, then stop. Standard/relaxed is a label only.
        best = []
        for row in ranked:
            if _key(row) not in used:
                best.append(row)
                used.add(_key(row))
        return tied_groups(best, lambda row: -genuine_rank(row)[0])
    standard = []
    for row in ranked:
        if _key(row) not in used and row.get('qualification') == 'STANDARD':
            standard.append(row)
            used.add(_key(row))
    if len(standard) >= 3:
        return standard
    relaxed = []
    for row in ranked:
        if _key(row) not in used and row.get('qualification') == 'RELAXED':
            relaxed.append(row)
            used.add(_key(row))
    return sorted(standard + tied_groups(relaxed, lambda row: -genuine_rank(row)[0],
                                         minimum=3 - len(standard)), key=genuine_rank)


def board(runs, now, version='V6', current_run=None, *, sweet_protected=None):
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

    best, rough, sweet_candidates, sweet_alternatives = [], [], [], []
    for key, (captured, run_id, pool, start) in latest.items():
        if not open_(start):
            continue
        tag = dict(assessed_at=captured, run_id=run_id, engine=version)
        best += [dict(r, **tag) for r in pool['best_bets'] if _key(r) == key]
        sweet_candidates += [dict(r, **tag) for r in pool.get('sweet_candidates', pool['best_bets']) if _key(r) == key]
        sweet_alternatives += [dict(r, **tag) for r in pool.get('sweet_alternatives', []) if _key(r) == key]
        from operations.ruffies import roughie_price_ok
        rough += [dict(r, **tag) for r in pool['roughies'] if _key(r) == key and roughie_price_ok(r.get('odds'), now.astimezone(__import__('zoneinfo').ZoneInfo('Australia/Brisbane')).date().isoformat(), r.get('favourite_odds'))]
    best_rows = pick_best_bets(best)
    taken = {_key(r) for r in best_rows}
    rough_rows = pick_roughies([r for r in rough if _key(r) not in taken])
    from operations.sweet_fallback import ENABLED
    current_rules = (version == 'V6' and any(r.get('captured_at') and
                     _ts(r['captured_at']).astimezone(BRISBANE).date().isoformat() >= ENABLED for r in runs))
    if current_rules:
        sweet_rows = [dict(row, sweet_spot_tier='STANDARD', sweet_spot=True, daily_rank=i)
                      for i, row in enumerate(sorted((r for r in sweet_candidates if 4 <= r['odds'] <= 10),
                                                     key=lambda r: (-r['probability'], _key(r))), 1)]
    else:
        sweet_rows = pick_sweet_spot(sweet_candidates)
    national = any(r.get('captured_at') and _ts(r['captured_at']).astimezone(BRISBANE).date().isoformat() >= '2026-12-15'
                   for r in runs)
    default_roughies = strategy_roughies(rough, sweet_rows, national_rule=national, today=now.astimezone(__import__('zoneinfo').ZoneInfo('Australia/Brisbane')).date().isoformat(), intelligence=version == 'V7')   # V7 uses existing evidence-weighted PI; V6 unchanged
    if version == 'V6' and sweet_protected is not None:
        from operations.sweet_fallback import fill, protection_key
        sweet_rows = fill(sweet_rows, sweet_alternatives,
                          sweet_protected | {protection_key(row) for row in default_roughies})

    def note(row, valid_until):
        current = row['run_id'] == current_run and valid_until and now < _ts(valid_until)
        seen = row.get('price_observed_at') or row.get('race_price_observed_at') or row['assessed_at']
        return '' if current else f"  ({_ts(seen).astimezone(BRISBANE):%-I:%M} price)"

    for row in best_rows:
        row['note'] = note(row, row.get('capture_valid_until') or _valid(row))
    for row in rough_rows + default_roughies:
        row['note'] = note(row, row.get('price_valid_until'))
    for row in sweet_rows:
        row['note'] = note(row, row.get('capture_valid_until') or _valid(row))
    for row in {id(r): r for r in best_rows + rough_rows + sweet_rows + default_roughies}.values():
        for tag in race_tags(*classes.get(_key(row), (None, None))):
            row['note'] = row['note'] + f'  · {tag}'
    return dict(best_bets=best_rows, roughies=rough_rows, sweet_spot=sweet_rows, default_roughies=default_roughies, races_considered=len(latest),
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


def v7_extras(boards):
    """Owner 15 Dec 08:35: V7 Sweet Spot and roughies under the same rules, only in races V6's slip doesn't use,
    each labelled V7 and scored under V7. V6 picks are never displaced."""
    v6, v7 = boards['V6'], boards.get('V7')
    if not v7:
        return [], []
    used = {_key(r) for r in v6.get('sweet_spot', []) + v6.get('default_roughies', [])}
    label = lambda r: dict(r, model_version='V7', engine='V7', note=(r.get('note') or '') + '  · V7')
    sweet = []
    for r in v7.get('sweet_spot', []):
        if _key(r) not in used:
            sweet.append(label(r))
            used.add(_key(r))
    rough = []
    for r in v7.get('default_roughies', []):
        if _key(r) not in used:
            rough.append(label(r))
            used.add(_key(r))
    return sweet, rough


def publication(day, boards, runs):
    """Use one strategy for fresh publication and provider-free archive rebuild."""
    if not win_strategy.active(day):
        merged = combined(boards)
        return merged, view(day, merged), {}
    v6 = boards['V6']
    v7_sweet, v7_rough = v7_extras(boards)
    sweet, roughies = v6['sweet_spot'] + v7_sweet, v6['default_roughies'] + v7_rough
    from operations.slip_runs import TOP3_COMBINED_FROM, top3_combined
    if str(day) >= TOP3_COMBINED_FROM:          # owner 16 Dec 10:09: top 3 overall (ties included), both sections
        sweet, roughies = top3_combined(sweet, roughies)
    merged = dict(best_bets=[], roughies=roughies, sweet_spot=sweet,
                  earlier_prices=sum(' price)' in row['note'] for row in sweet + roughies))
    latest = max((r['captured_at'] for r in runs if r['captured_at']), default=None)
    published = view(day, merged)
    published.update(sweet_spot=sweet, win_strategy=True)
    status = 'Official V6 engine · provisional assessments · ' + win_strategy.board_coverage({'v6': {'races': v6['races_considered']}})
    tips = [(r.get('pool') or {}).get('tips_factor') or {} for r in runs]
    if any(t.get('races_blended') and (t.get('weight') or t.get('band_weight')) for t in tips):
        # Owner 14–15 Dec: label the slip with the factors in the rating (tips 10%, $6–$7.99 band 5%).
        weight = max(t.get('weight') or 0 for t in tips)
        band = max(t.get('band_weight') or 0 for t in tips)
        v7 = max(t.get('v7_weight') or 0 for t in tips)
        parts = (['V6/V7' if v7 else 'V6'] + ([f'tips {weight:.0%}'] if weight else [])
                 + ([f'$6–7.99 {band:.0%}'] if band else []))
        label = ' + '.join(parts)
        published['tips_label'] = merged['tips_label'] = label
        status = status.replace('Official V6 engine', f'Official {label}')
    providers = sorted({r['pool']['provider'] for r in runs if (r.get('pool') or {}).get('provider')})
    if providers:
        status += ' · ' + ', '.join(providers)
    if latest:
        status += ' · latest capture ' + _ts(latest).astimezone(BRISBANE).strftime('%H:%M:%S AEST')
    if merged['earlier_prices']:
        status += ' · bracketed times show older prices'
    if v7_sweet or v7_rough:
        status += f' · V7 adds {len(v7_sweet) + len(v7_rough)} in races V6 does not use'
    if not sweet and not roughies:
        status += ' · No eligible selections at publication'
    published['status_text'] = status
    return merged, published, dict(headline=win_strategy.HEADLINE)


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


def without_form_runs(runs):
    return [dict(run, pool=dict(run['pool'], engines=dict(run['pool']['engines'],
                 V7=run['pool']['v7_form_baseline_pool'])))
            if (run.get('pool') or {}).get('v7_form_baseline_pool') else run for run in runs]


def preserve_at_exclusions(day, boards, runs, now, merged, current_run=None, sweet_protected=None):
    from operations.v7_form_ledger import enabled
    if not enabled() or not any((run.get('pool') or {}).get('v7_form_baseline_pool') for run in runs):
        return
    baseline_runs = without_form_runs(runs)
    baseline = dict(boards, V7=board(baseline_runs, now, 'V7', current_run=current_run,
                                      sweet_protected=sweet_protected))
    old_merged, _, _ = publication(day, baseline, baseline_runs)
    # Retain only the original exclusion identity and tie-order data for AT.
    keys = ('meeting', 'race', 'country', 'number', 'primary_number', 'scheduled_start', 'probability', 'ruffy_score')
    merged['at_baseline'] = {section: [{k: r[k] for k in keys if k in r}
                                       for r in old_merged.get(source, ())]
                             for section, source in (('sweet', 'sweet_spot'), ('roughies', 'roughies'))}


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
    from operations.sweet_fallback import ENABLED
    if day >= ENABLED:
        return dict(date=day, version='V6', races=[], sweet_spot=boards['V6'].get('sweet_spot', []),
                    daily_ruffies=[], win_strategy=True)
    races = [dict(country=r.get('country', 'AU'), meeting=r['meeting'], race=str(r['race']),
                  scheduled_start=r['scheduled_start'], captured_at=r['assessed_at'], note=r['note'],
                  result=dict(ordered_selections=r['selections'][:1], progression_bet_type='WIN'))
             for r in boards['V6'].get('sweet_spot', [])]
    status = 'Sweet Spot — best bets paying $4 to $10 · provisional, no approved wagers'
    if any(r['note'] for r in boards['V6'].get('sweet_spot', [])):
        status += ' · bracketed times are earlier prices, recheck before betting'
    return dict(date=day, version='V6', races=races, daily_ruffies=[], status_text=status)


def plus_sweet_view(day, merged, boards):
    """Owner 12 Dec: the main slip with the Sweet Spot section added (V6 official)."""
    v = view(day, merged)
    v['sweet_spot'] = boards['V6'].get('sweet_spot', [])
    return v


def tickets(day, merged, boards, now, render_png, render_text):
    """Sweet Spot and merged (best bets, roughies + Sweet Spot) ticket files, keyed by file name."""
    sweet = sweet_view(day, boards)
    plus = plus_sweet_view(day, merged, boards)
    best = view(day, dict(best_bets=[dict(row, selections=row['selections'][:1], assessment_type='WIN')
                                     for row in boards['V6']['best_bets']],
                          earlier_prices=boards['V6']['earlier_prices'], roughies=[]))
    if win_strategy.active(day):
        return {'sweet-spot.txt': render_text(sweet, now, historical=True, headline='SWEET SPOT').encode(),
                'sweet-spot.png': render_png(sweet, now, historical=True, headline='SWEET SPOT'),
                'traditional-best-bets.txt': render_text(best, now, historical=True, headline='BEST BETS').encode(),
                'traditional-best-bets.png': render_png(best, now, historical=True, headline='BEST BETS')}
    return {'sweet-spot.txt': render_text(sweet, now, historical=True, headline='SWEET SPOT').encode(),
            'sweet-spot.png': render_png(sweet, now, historical=True, headline='SWEET SPOT'),
            'day-board-plus-sweet.txt': render_text(plus, now, historical=True,
                                                    headline='BEST BETS · ROUGHIES · SWEET SPOT').encode(),
            'day-board-plus-sweet.png': render_png(plus, now, historical=True, headline='BEST BETS · ROUGHIES · SWEET SPOT')}


def sweet_ledger(day, boards, run_id, now, existing, *, combined=None):
    """Keep the first combined publication; the stand-alone render is a separate view."""
    if existing:
        return None
    from operations.slip_runs import TOP3_COMBINED_FROM
    if day >= TOP3_COMBINED_FROM:
        rows = (combined or {}).get('sweet_spot', [])
    else:
        rows = boards['V6'].get('sweet_spot', []) + (v7_extras(boards)[0] if win_strategy.active(day) else [])
    picks = [dict(model=r.get('model_version') or 'V6', meeting=r['meeting'], race=str(r['race']),
                  primary_number=str(r['primary_number']),
                  odds=r.get('odds'), probability=r.get('probability'), qualification=r.get('qualification'),
                  assessment_type='WIN', selections=r.get('selections', [])[:1]) for r in rows]
    if not picks:
        return None
    for pick, row in zip(picks, rows):
        if row.get('sweet_spot_tier'):
            pick['sweet_spot_tier'] = row['sweet_spot_tier']
    return dict(schema='monty.sweet-spot-ledger.v1', date=day, first_published_at=now.isoformat(),
                run_id=run_id, rule='SWEET_SPOT_4_10_TIED_GROUPS', picks=picks)


def roughie_ledger(day, merged, run_id, now, existing):
    """Record only the first published daily roughie set under the new policy."""
    if not win_strategy.active(day) or existing or not merged['roughies']:
        return None
    return dict(schema='monty.daily-roughies-ledger.v1', date=day, first_published_at=now.isoformat(),
                run_id=run_id, picks=merged['roughies'])


def gather(sink, day, current, *, branch, now=None):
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
        use_new_strategy = win_strategy.active(day)
        if use_new_strategy and (receipt.get('date'), receipt.get('run_id')) != (day, run_id):
            continue
        if use_new_strategy and pool_raw and sha256(pool_raw).hexdigest() != (receipt.get('files') or {}).get('candidate-pool.json'):
            pool_raw = None
        run = dict(run_id=run_id, captured_at=receipt.get('captured_at'), receipt=receipt,
                   pool=json.loads(pool_raw) if pool_raw else None, starts={})
        if use_new_strategy and 'sweet_candidates' not in ((run['pool'] or {}).get('engines') or {}).get('V6', {}):
            forecast = sink.read(f'runs/{day}/{run_id}/forecast.json')
            if not forecast or sha256(forecast).hexdigest() != receipt.get('forecast_sha256'):
                continue
            kept = json.loads(forecast)
            if (kept.get('date'), kept.get('run_id')) != (day, run_id):
                continue
            run['pool'] = pool_document(kept, now or _ts(receipt['captured_at']))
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
