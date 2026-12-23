"""Research-only longshot visibility and complete exclusion accounting.

No scoring, betting approval, quota or threshold modification. A positive EV
caused only by normalising an underround is never a model-value candidate.
"""
from datetime import timedelta
import math
from operations.market_integrity import timestamp,MAX_AGE_SECONDS

MIN_ROUGHIE_ODDS = 10.0
# Owner 15 Dec 2026 16:15 (Y, research/EDGE_CHECKS_20261215.md): slip roughies capped at $25 from 16 Dec.
# TAB SP returns $25-50 -46c and $50+ -53c per $1; the TAB shortens long prices hardest.
MAX_ROUGHIE_ODDS, MAX_ROUGHIE_FROM = 25.0, '2026-12-16'
# Owner 16 Dec 2026 11:34 (Y): $30 cap when the favourite is $5+. Betfair 2020-Oct 2026, fav $5+: $25-30 ROI -3.7%
# vs $10-25 -7.2%; $30-40 back down to -8.6%, so the stretch stops at $30.
OPEN_RACE_MAX_ODDS, OPEN_RACE_MIN_FAVOURITE = 30.0, 5.0


def roughie_price_ok(odds, today=None, favourite=None):
    """$10+ always; from 16 Dec also at most $25 ($30 if the race favourite is $5+). `today` = Brisbane date."""
    if type(odds) not in (int, float) or odds < MIN_ROUGHIE_ODDS:
        return False
    if today is None:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        today = datetime.now(ZoneInfo('Australia/Brisbane')).date().isoformat()
    if str(today) < MAX_ROUGHIE_FROM or odds <= MAX_ROUGHIE_ODDS:
        return True
    return (isinstance(favourite, (int, float)) and favourite >= OPEN_RACE_MIN_FAVOURITE
            and odds <= OPEN_RACE_MAX_ODDS)


def audit(race,model,version,now):
    rows=model.get('ranked_runners') or []
    expected=race.get('data_completeness',{}).get('active_runners')
    usable=bool(rows) and len(rows)==expected and len({str(r['number']) for r in rows})==len(rows)
    usable=usable and all(type(r.get('odds')) in (int,float) and math.isfinite(r['odds']) and r['odds']>1
                          and type(r.get('probability')) in (int,float) and 0<r['probability']<=1 for r in rows)
    usable=usable and math.isclose(sum(r['probability'] for r in rows),1,abs_tol=1e-6)
    saved=[]
    if not usable:
        # Legacy archives cannot recover a complete market from short ticket rows.
        seen={}
        for field in ('ordered_selections','roughies','best_bets','best_chance'):
            values=model.get(field) or []
            for row in [values] if isinstance(values,dict) else values:
                seen.setdefault(str(row['number']),row)
        rows=list(seen.values())
    total=sum(1/r['odds'] for r in rows) if usable else None
    market_audit=model.get('market_integrity') or race.get('market_integrity') or {}
    warnings=list(market_audit.get('warnings',[]))
    # Missing independent verification is disclosed, but does not suppress a
    # valid provider-field research comparison. Other anomalies stay blocked.
    essential=[s for s in warnings if s!='independent_field_unverified']
    if not market_audit:essential.append('market_integrity_audit_unavailable')
    if total is not None and total<1:essential.append('underround_requires_independent_verification')
    if usable and len({r.get('bookmaker') for r in rows})!=1:essential.append('mixed_bookmakers')
    legacy={str(r['number']) for r in model.get('roughies',[])}
    try:capture_until=(timestamp(race['captured_at'])+timedelta(seconds=MAX_AGE_SECONDS)).isoformat()
    except (ValueError,TypeError,KeyError,AttributeError):capture_until=None
    evidence=model.get('input_evidence') or model.get('input_summary') or {}
    # Owner 23 Dec 12:15: a roughie must be a genuine chance: 7%+ to win and 25%+ to run top 3 (model).
    top3={}
    if usable:
        from operations.best_place import place_chances
        top3=dict(zip((str(r['number']) for r in rows),place_chances([r['probability'] for r in rows])))
    for rank,row in enumerate(rows,1):
        if type(row.get('odds')) not in (int,float) or row['odds']<MIN_ROUGHIE_ODDS:continue
        odds=row['odds'];p=row.get('probability');market=(1/odds)/total if total else None
        delta=p-market if market is not None and type(p) in (int,float) else None
        edge=p*odds-1 if type(p) in (int,float) else None
        reasons=[]
        if model.get('status')!='SCORED':reasons.append('genuine_model_inference_unavailable')
        if not usable:reasons.append('complete_ranked_field_not_preserved')
        if market is None:reasons.append('normalised_full_market_unavailable')
        elif delta<=1e-12:reasons.append('no_positive_model_advantage_over_market')
        if edge is None or edge<=0:reasons.append('no_positive_captured_price_expected_value')
        # These mirror existing selection() criteria; they are not new cutoffs.
        if version=='V7' and type(p) in (int,float) and p<.06:reasons.append('existing_V7_probability_floor_6pct')
        t3=top3.get(str(row['number']))
        if type(p) in (int,float) and (p<MIN_WIN_CHANCE or (t3 is not None and t3<MIN_TOP3_CHANCE)):
            reasons.append('chance_floor_owner_23dec')
        if not row.get('bookmaker'):reasons.append('named_bookmaker_unverified')
        quotes=row.get('quote_timestamps') or []
        basis=row.get('quote_time_basis')
        if basis not in ('KROK_PROVIDER_OBSERVATION_NOT_BOOKMAKER_UPDATE','PUNTERSEDGE_PROVIDER_OBSERVATION_NOT_BOOKMAKER_UPDATE'):
            reasons.append('offer_observation_basis_unverified');quotes=[]
        quoted=None;expires=None
        try:
            times=[timestamp(q) for q in quotes]
            if not times or len(set(times))!=1:raise ValueError('No unique offer observation')
            quoted=times[0]
            expires=min(quoted+timedelta(seconds=MAX_AGE_SECONDS),timestamp(race['captured_at'])+timedelta(seconds=MAX_AGE_SECONDS),timestamp(race['scheduled_start']))
            if timestamp(race['captured_at'])>now:reasons.append('future_capture_timestamp')
            if quoted>now:reasons.append('future_offer_timestamp')
            if now>=expires:reasons.append('expired_offer_or_race_closed')
        except (ValueError,TypeError,KeyError,AttributeError):reasons.append('offer_observation_timestamp_unavailable' if quoted is None else 'capture_or_jump_timing_unavailable')
        reasons.extend(essential)
        reasons=list(dict.fromkeys(reasons))
        candidate=not reasons
        data_blocked=any(r not in ('no_positive_model_advantage_over_market','no_positive_captured_price_expected_value','existing_V7_probability_floor_6pct','chance_floor_owner_23dec') for r in reasons)
        numerical_watch=edge is not None and edge>0
        normalisation=1/total-1 if total else None
        # Only existing forecasts are inspected; missing values stay null.
        saved.append(dict(meeting=race['meeting'],race=str(race['race']),number=str(row['number']),horse=row['horse'],
            odds=odds,bookmaker=row.get('bookmaker'),model_version=version,model_probability=p,top3_probability=t3,
            normalised_market_probability=market,predictive_advantage=delta,
            numerical_expected_value=edge,market_normalisation_edge=normalisation,
            model_edge_contribution=delta*odds if delta is not None else None,
            value_attribution='BASELINE UNAVAILABLE' if delta is None else
              'NORMALIZATION-DRIVEN APPARENT VALUE' if edge>0 and delta<=1e-12 else
              'POSITIVE MODEL CONTRIBUTION — NOT VALIDATED VALUE' if delta>1e-12 else 'NO POSITIVE MODEL CONTRIBUTION',
            model_rank=rank if usable else None,market_rank=1+sum(r['odds']<odds for r in rows) if usable else None,
            status=('RESEARCH ONLY' if version=='V7' else 'PROVISIONAL RESEARCH') if candidate else 'DATA BLOCKED' if data_blocked else 'EXCLUDED',
            research_candidate=candidate,legacy_watch=str(row['number']) in legacy,
            display_watch=(candidate or numerical_watch) and 'expired_offer_or_race_closed' not in reasons,
            reasons=reasons or ['positive_model_contribution_and_point_EV; independent verification/value approval still absent'],
            data_quality=dict(full_scored_field=bool(usable),historical_form_verified=evidence.get('historical_form_verified',False),
                              fully_observed_active_features=evidence.get('fully_observed_active_features'),active_features=evidence.get('active_features'),warnings=warnings),
            confidence='REDUCED — point probability, not a validated per-runner confidence interval',
            price_observed_at=quoted.isoformat() if quoted else None,price_valid_until=expires.isoformat() if expires else None,
            capture_valid_until=capture_until,
            official_betting_approval='NOT APPROVED',betting_authorised=False,bet_type='WIN ONLY'))
    candidate_count=sum(r['research_candidate'] for r in saved)
    uncertain=bool(essential) or any(r['status']=='DATA BLOCKED' for r in saved)
    potential=any(r['numerical_expected_value'] is not None and r['numerical_expected_value']>0
                  and r['predictive_advantage'] is not None and r['predictive_advantage']>1e-12 for r in saved)
    state=('INSUFFICIENT DATA TO ASSESS RUFFIES' if not usable or model.get('status')!='SCORED' else
           'UNVERIFIED OR ANOMALOUS MARKET CONDITIONS' if uncertain else
           'RESEARCH RUFFIES IDENTIFIED — NOT APPROVED' if candidate_count else
           'RUFFIES IDENTIFIED BUT EXCLUDED' if potential else 'NO RUFFIES IDENTIFIED')
    return dict(schema='monty.ruffies.v1',assessment_state=state,version=version,complete_scored_field=bool(usable),
        expected_active_runners=expected,observed_ranked_runners=len(rows),
        longshots_identified=len(saved),unknown_unpreserved_runners=max(0,expected-len(rows)) if type(expected) is int else None,
        covered_runner_numbers=[r['number'] for r in saved],
        research_candidates=sum(r['research_candidate'] for r in saved),
        none_reason=None if any(r['research_candidate'] for r in saved) else
          'No $10+ runner passes the unchanged policy and research data checks; see exclusions.' if usable else
          'Full rankings/prices were not preserved; the missing $10+ population and its exclusions cannot be reconstructed.',
        rows=saved)


def attach(race,model,version,now):
    model['ruffies_to_watch']=audit(race,model,version,now)


def text(model):
    section=model.get('ruffies_to_watch')
    if not section:return []
    lines=['RUFFIES TO WATCH — WIN ONLY · RESEARCH · NO BET','Scope: $10+ audit; original lower-price watch rules remain unchanged.','Assessment: '+section.get('assessment_state','INSUFFICIENT DATA TO ASSESS RUFFIES')]
    if section.get('none_reason'):lines.append(section['none_reason'])
    for row in section['rows']:
        if not row['display_watch']:continue
        def percent(v):return 'UNAVAILABLE' if v is None else f'{100*v:.3f}%'
        prefix='RUFFY / VALUE WATCH · ' if row['legacy_watch'] else 'RESEARCH DIAGNOSTIC · '
        lines.extend([prefix+f"{row['meeting']} R{row['race']} · #{row['number']} {row['horse']} · ${row['odds']:.2f} ({row['bookmaker'] or 'BOOK UNVERIFIED'}) · {row['model_version']}",
            f"{row['status']} · model {percent(row['model_probability'])}; market {percent(row['normalised_market_probability'])}; advantage {percent(row['predictive_advantage'])}; point EV {percent(row['numerical_expected_value'])}",
            'Attribution: '+row['value_attribution']+'; market-only EV '+percent(row['market_normalisation_edge'])+'; model contribution '+percent(row['model_edge_contribution']),
            'Quality: active features '+str(row['data_quality']['fully_observed_active_features'])+'/'+str(row['data_quality']['active_features'])+'; '+row['confidence']+'; history '+('VERIFIED' if row['data_quality']['historical_form_verified'] else 'INCOMPLETE'),
            'Reason: '+'; '.join(row['reasons']),
            'Price observed '+str(row['price_observed_at'] or 'UNKNOWN')+' · expires '+str(row['price_valid_until'] or 'UNVERIFIED')+' · Official approval: NOT APPROVED'])
    return lines


def refresh(section,model,now):
    """Compact retrieval retains hash-bound calculations, never rebuilds a book
    from trimmed ticket rows. Refresh only time/quarantine, never approvals.
    """
    from copy import deepcopy
    out=deepcopy(section)
    warnings=(model.get('market_integrity') or {}).get('warnings',[])
    essential=[x for x in warnings if x!='independent_field_unverified']
    for row in out['rows']:
        try:expired=now>=timestamp(row['price_valid_until'])
        except (ValueError,TypeError,KeyError,AttributeError):expired=False
        if expired:
            row.update(research_candidate=False,display_watch=False,status='EXPIRED')
            if 'expired_offer_or_race_closed' not in row['reasons']:row['reasons'].append('expired_offer_or_race_closed')
        elif essential:
            row.update(research_candidate=False,status='DATA BLOCKED')
            row['reasons']=list(dict.fromkeys(row['reasons']+essential))
        row['official_betting_approval']='NOT APPROVED';row['betting_authorised']=False
    out['research_candidates']=sum(r['research_candidate'] for r in out['rows'])
    if any(r['status']=='EXPIRED' for r in out['rows']) and not any(r['display_watch'] for r in out['rows']):out['assessment_state']='INSUFFICIENT DATA TO ASSESS RUFFIES — EXPIRED'
    elif essential:out['assessment_state']='UNVERIFIED OR ANOMALOUS MARKET CONDITIONS'
    if not out['research_candidates']:out['none_reason']='No current research candidates pass the unchanged policy/data checks; inspect exclusions and expiry.'
    return out


def daily_shortlist(races, version, now, *, excluded_races, intelligence=True):
    """Exclude final best-bet races before auditing/ranking daily WIN watches.

    Callers must first finalise best bets, including provisional/exotic races.
    Raw research rankings and exotic legs are deliberately left untouched.
    """
    return pick_roughies(roughie_pool(races, version, now, excluded_races=excluded_races,
                                      intelligence=intelligence).values())


def open_weighted(score, factor):
    """Owner 21 Dec: the open-race factor always favours open races, even when a Ruffy Score is negative
    (x1.10 would push a negative score further down, so negatives are divided instead)."""
    if not isinstance(score, (int, float)) or not isinstance(factor, (int, float)) or factor <= 0:
        return score
    return score * factor if score >= 0 else score / factor


def roughie_rank(row):
    pi = (row.get('provisional_intelligence') or {}).get('pi_ruffy_score')
    # Owner 21 Dec (Astra): V7's research score gets the same open-race weight as the genuine Ruffy Score.
    score = open_weighted(pi, row.get('open_race_factor', 1.0)) if pi is not None else row['ruffy_score']
    return (-score, -row['numerical_expected_value'], row['country'],
            row['meeting'].casefold(), int(row['race']), int(row['number']))


def pick_roughies(rows):
    """Owner 12 Dec: one roughie per race (its highest Ruffy Score), ranked nationally by genuine Ruffy Score;
    whole tied groups until at least three, then stop. Standard/relaxed stays a label only."""
    from operations.daily_best_bets import race_key, tied_groups
    best_per_race = {}
    for row in sorted(rows, key=roughie_rank):
        best_per_race.setdefault(race_key(row), row)
    ranked = sorted(best_per_race.values(), key=roughie_rank)
    return tied_groups(ranked, lambda row: -roughie_rank(row)[0])


PRICE_AGE_REASONS = {'expired_offer_or_race_closed', 'stale_price', 'capture_stale_or_future'}
SOFT_REASONS = {'no_positive_model_advantage_over_market', 'no_positive_captured_price_expected_value',
                'existing_V7_probability_floor_6pct', 'chance_floor_owner_23dec'}   # floors can still top up (relaxed)
MIN_WIN_CHANCE = 0.07          # owner 23 Dec 12:15
MIN_TOP3_CHANCE = 0.25


# Owner 16 Dec 2026 11:31: weight roughies by how open the race is (favourite's captured price). Betfair 2020-Oct 2026:
# a $10+ horse won 20% of races with an odds-on favourite, 22% at $2-2.99, 24% at $3-3.99, 28% at $4-4.99 and 36% at
# $5+; backing every $10+ runner lost 16% / 12% / 11% / 9% / 2% respectively. The Ruffy Score is multiplied by the
# factor below for ranking only (raw score kept). Switch off with "enabled": false in open_race_policy.json.
OPEN_RACE_POLICY = __import__('pathlib').Path(__file__).with_name('open_race_policy.json')


def open_race(model, race):
    """(favourite's captured price, factor) for this race; factor 1.0 when off, unknown, or before the start date."""
    try:
        policy = __import__('json').loads(OPEN_RACE_POLICY.read_text())
    except (OSError, ValueError):
        return None, 1.0
    prices = [r['odds'] for r in model.get('ranked_runners') or [] if isinstance(r.get('odds'), (int, float)) and r['odds'] > 1]
    favourite = min(prices) if prices else None
    if not policy.get('enabled') or favourite is None or str(race.get('date') or race.get('scheduled_start') or '')[:10] < policy['from']:
        return favourite, 1.0
    for low, factor in sorted(((float(k), v) for k, v in policy['factors'].items()), reverse=True):
        if favourite >= low:
            return favourite, factor
    return favourite, 1.0


def roughie_pool(races, version, now, *, excluded_races=(), intelligence=True):
    """Every eligible $10+ daily roughie candidate (before selection), keyed by race and runner."""
    candidates = {}
    from monty_operations import selectable
    from operations.daily_best_bets import race_key
    from operations.provisional_intelligence import active_config, adjust, stamp
    config = active_config() if intelligence else None
    excluded_races = set(excluded_races)
    for race in races:
        if (race_key(race) in excluded_races or race.get('single_race_assessment')
                or not selectable(race, now)):
            continue
        model = race['models'].get(version, {})
        overlay = adjust(race, model.get('ranked_runners') or [], config) if config else None
        from operations.v7_portable_recent import augment
        overlay = augment(race, model.get('ranked_runners') or [], overlay, version, 'roughie')
        from operations.v7_negative_factors import augment as ablate
        overlay = ablate(race, model.get('ranked_runners') or [], overlay, version, 'roughie')
        for row in audit(race, model, version, now)['rows']:
            # 12 Dec: the audit still applies the 5-minute price age, so every candidate became DATA BLOCKED once the
            # slip was built >5 minutes after capture and the day board showed no roughies. Owner 11 Dec: daily
            # selections use any price age until the race starts (selectable() above), so age reasons do not block.
            other = [] if row['research_candidate'] else [r for r in row['reasons'] if r not in PRICE_AGE_REASONS]
            blocked = any(r not in SOFT_REASONS for r in other)
            if blocked or row['predictive_advantage'] is None:
                continue
            standard = not [r for r in other if r in SOFT_REASONS]
            identity = race['country'], race['meeting'].casefold(), str(race['race']), row['number']
            favourite, factor = open_race(model, race)
            entry = dict(row, country=race['country'],
                         ruffy_score=open_weighted(row['predictive_advantage'], factor),   # owner 16 Dec 11:31 / 21 Dec
                         ruffy_score_raw=row['predictive_advantage'], open_race_factor=factor,
                         favourite_odds=favourite,
                         qualification='STANDARD' if standard else 'RELAXED',
                         scheduled_start=race['scheduled_start'], captured_at=race['captured_at'],
                         race_price_observed_at=race.get('price_observed_at'))
            if overlay and row['number'] in overlay and row['normalised_market_probability'] is not None:
                adjusted = overlay[row['number']]
                entry['provisional_intelligence'] = dict(
                    stamp(config), pi_probability=adjusted['pi_probability'], signals=adjusted['signals'],
                    pi_ruffy_score=adjusted['pi_probability'] - row['normalised_market_probability'])
            if identity in candidates and candidates[identity] != entry:
                raise ValueError('Conflicting daily roughie identity')
            candidates[identity] = entry
    return candidates


def daily_text(view, now):
    if 'daily_ruffies' not in view:
        return []
    from monty_operations import selectable, utcnow
    now = now or utcnow()
    rows = [row for row in view['daily_ruffies'] if selectable(row, now)]   # owner 11 Dec: any price age, time shown
    lines = ['DAILY ROUGHIES · LONGSHOTS · NO PROVEN EDGE']
    for rank, row in enumerate(rows, 1):
        label = 'LOWER CONFIDENCE · RELAXED' if row['qualification'] == 'RELAXED' else 'STANDARD THRESHOLD'
        attribution = 'V7 RESEARCH ONLY' if row['model_version'] == 'V7' else 'V6 PROVISIONAL'
        lines.append(f"{rank}. {row['meeting']} R{row['race']} · #{row['number']} {row['horse']} · "
                     f"${row['odds']:.2f} ({row['bookmaker']}) · "
                     f"Ruffy Score {row['ruffy_score']:+.12g} · {label} · {attribution}"
                     + (f" · {overlay['version']} {overlay['pi_ruffy_score']:+.6g}"
                        if (overlay := row.get('provisional_intelligence')) else ''))
    if not rows:
        lines.append('No current eligible roughies.')
    return lines
