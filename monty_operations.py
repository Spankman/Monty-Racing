"""ChatGPT command contract and shared-snapshot inference; no model fitting."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from zoneinfo import ZoneInfo
from operations.timing import timed
from operations.single_race import RaceUnavailable
from operations.assessment import OutputContractError, classify, diagnostic, feature_evidence, validate_output, provider_inventory, summarize

TZ = ZoneInfo('Australia/Brisbane')
V7_COMMIT = 'efc51abb1595ef1eb8417e2d4e0d591f6d3c9378'
V7_MODEL_SHA = 'c7e42a414fc672539ed6a6403e9902f5cb3349d699b7d5d78547ba5c8db3f324'
MAX_AGE_SECONDS = 300
SCHEMA = 'monty.operations.v1'
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'monty_v6'))


def utcnow():
    return datetime.now(timezone.utc)


def timestamp(s):
    d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('Timezone required')
    return d.astimezone(timezone.utc)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


from operations.meeting_names import same_meeting


def command(text, date=None, country=None):
    text = ' '.join(text.split())
    text = re.sub(r'^(?:please\s+)?run\s+monty\s+(?:for\s+)?', '', text, flags=re.I)
    text = re.sub(r'\s+please[.!]?$', '', text, flags=re.I)
    text = re.sub(r'^RMV([67])PS(?=\s|$)', r'RM\1PS', text, flags=re.I)
    exotics = bool(re.match(r'^EXOTICS\s+', text, re.I))
    if exotics:
        text = re.sub(r'^EXOTICS\s+', '', text, flags=re.I)
    race_suffix = r'\s+(?:race\s+|R\s*)?([1-9]|[1-4][0-9]|50)'
    track_name = r"([A-Za-z][A-Za-z .\x27-]{0,59}?)"
    if re.fullmatch(track_name + race_suffix, text, re.I):
        text='RM6 '+text
    match = re.fullmatch(r'(RM[67](?:PS)?)(?:\s+' + track_name + race_suffix + r')?', text, re.I)
    if exotics and (not match or not match.group(2)):
        raise ValueError('Use EXOTICS track race or EXOTICS RM7 track race')
    if text.strip().upper() == 'C':
        return dict(command='C', view='status')
    if text.strip().upper() in ('RS', 'RESULT SLIP', 'RESULTS SLIP', 'RESULTS TICKET', 'RESULT TICKET'):
        # Owner 13 Dec 11:48: RS = the day's results ticket for the published Sweet Spot & Roughies. Settles through
        # the scorecard (one results call, ~2 credits); never captures prices or runs the model.
        day = date or utcnow().astimezone(TZ).date().isoformat()
        return dict(command='RS', view='results', version='V6', date=day, meeting=None, race=None, country=country)
    sweet = {'BEST BETS': 'traditional-best-bets', 'SS': 'sweet-spot', 'SWEET SPOT': 'sweet-spot', 'SWEETSPOT': 'sweet-spot',
             'RMA SS': 'plus-sweet', 'RMA+SS': 'plus-sweet', 'RMA + SS': 'plus-sweet', 'RMASS': 'plus-sweet',
             'RMA SWEET SPOT': 'plus-sweet', 'ALL SS': 'plus-sweet'}.get(text.strip().upper())
    if sweet:
        from operations.win_strategy import active
        ticket_day = date or utcnow().astimezone(TZ).date().isoformat()
        if sweet == 'traditional-best-bets' and not active(ticket_day):
            raise ValueError('Use RM6 for traditional best bets before 13 December 2026')
        # Owner 12 Dec: SS = the Sweet Spot ticket ($4-$10 best bets); RMA SS = best bets, roughies + Sweet Spot on one
        # slip. Same flow as RMA (capture only when policy allows, else a free rebuild); only the delivered ticket differs.
        day = date or utcnow().astimezone(TZ).date().isoformat()
        return dict(command='RMA', version='V6', view='provisional', date=day, meeting=None, race=None,
                    country=country, provisional_requested=True, recovery=True, consolidated=True, automatic=False,
                    ticket=sweet)
    if text.strip().upper() in ('RMA', 'ALL RM', 'RUN MONTY ALL', 'ALL'):
        # RMA (Run Monty All, 7 Dec 2026): one daily command. Every capture already scores V6 and V7 in all
        # four views and rebuilds the day board across all of today's runs. The first RMA of the day captures;
        # later ones follow the recovery policy (buy only when new prices can exist), share concurrent
        # captures, and otherwise reply with the current day board without spending.
        day = date or utcnow().astimezone(TZ).date().isoformat()
        return dict(command='RMA', version='V6', view='provisional', date=day, meeting=None, race=None,
                    country=country, provisional_requested=True, recovery=True, consolidated=True, automatic=False)
    venue_auto = re.fullmatch(r'RMR AUTO VENUE\s+(' + track_name + r')', text.strip(), re.I)
    if venue_auto:
        # 8 Dec P0: automatic near-jump recovery of one venue (whole-day mode: coverage + day board).
        day = date or utcnow().astimezone(TZ).date().isoformat()
        return dict(command='RMR', version='V6', view='provisional', date=day, meeting=None, race=None,
                    country=country, provisional_requested=True, recovery=True, automatic=True,
                    venue=venue_auto.group(1).strip())
    if text.strip().upper() in ('RMR', 'RECOVERY', 'RUN MONTY RECOVERY', 'RMR AUTO'):
        # Recovery: a fresh shared whole-day capture (V6 and V7), merged into the daily coverage register;
        # delivered as the combined provisional slip of everything currently priced.
        day = date or utcnow().astimezone(TZ).date().isoformat()
        return dict(command='RMR', version='V6', view='provisional', date=day, meeting=None, race=None,
                    country=country, provisional_requested=True, recovery=True,
                    automatic=text.strip().upper() == 'RMR AUTO')
    if not match:
        raise ValueError('Use RMA, RM6, RM7, RM6PS, RM7PS, RMR, RM6 track race, RM7 track race, or C')
    model, track, race = match.groups()
    day = date or utcnow().astimezone(TZ).date().isoformat()
    if datetime.strptime(day, '%Y-%m-%d').date().isoformat() != day:
        raise ValueError('Date must be YYYY-MM-DD')
    if country not in (None, 'AU', 'NZ'):
        raise ValueError('country must be AU or NZ')
    canonical = model.upper() + (f' {track.upper()} {race}' if track else '')
    return dict(command=('EXOTICS ' if exotics else '') + canonical, exotics_requested=exotics, version=model[:3].upper().replace('RM','V'),
                view='provisional' if model.upper().endswith('PS') or track else 'shadow' if model.upper() == 'RM7' else 'official',
                date=day, meeting=track, race=race, country=country,
                provisional_requested=model.upper().endswith('PS'))


POST_START_SECONDS = 120   # delayed starts: a verified-open race's assessment lapses sooner


def freshness(record, now=None):
    now = now or utcnow()
    try:
        age = (now-timestamp(record['captured_at'])).total_seconds()
        if age < 0 or age >= MAX_AGE_SECONDS:
            return 'STALE — REQUEST A FRESH RUN'
        observed = record.get('price_observed_at')
        if observed and not 0 <= (now - timestamp(observed)).total_seconds() < MAX_AGE_SECONDS:
            return 'STALE — REQUEST A FRESH RUN'
        # No pre-jump freeze (owner 5 Dec). Past the advertised start a result stays current only when the
        # market was verified open at capture, and then for at most POST_START_SECONDS after capture.
        start = timestamp(record['scheduled_start'])
        if start <= now:
            if not record.get('market_open_verified') or timestamp(record['captured_at']) < start:
                return 'CLOSED — JUMP TIME REACHED'
            if (now - timestamp(record['captured_at'])).total_seconds() >= POST_START_SECONDS:
                return 'STALE — REQUEST A FRESH RUN'
    except (ValueError, KeyError, TypeError):
        return 'UNVERIFIED TIMING — NO BET'
    return 'FRESH AT CHECK TIME'


def selectable(record, now=None):
    """Owner 11 Dec 10:56: best bets and roughies use whatever is known when asked -- prices may be minutes or
    hours old (their time is shown). A race stays selectable until its advertised start, or after it only while
    the market was verified open at capture (POST_START_SECONDS). Inference-time gates are unchanged."""
    now = now or utcnow()
    try:
        start = timestamp(record['scheduled_start'])
        if start > now:
            return True
        return bool(record.get('market_open_verified')) and timestamp(record['captured_at']) >= start and \
            0 <= (now - timestamp(record['captured_at'])).total_seconds() < POST_START_SECONDS
    except (ValueError, KeyError, TypeError):
        return False


def current_result(race, saved, mode, now, allow_older=False):
    from copy import deepcopy
    result = deepcopy(saved)
    if result.get('market_integrity'):
        from operations.market_integrity import refresh,attach
        attach(result,refresh(result['market_integrity'],now))
    result['freshness_at_retrieval']=freshness(race, now)
    result['freshness_checked_at']=now.isoformat()
    # Owner 11 Dec: an older price is still the best we have (time shown) until the race starts; official view unchanged.
    older = (allow_older and mode != 'official' and result['freshness_at_retrieval'].startswith('STALE')
             and selectable(race, now))
    if older:
        result['older_price_observed_at'] = race.get('price_observed_at') or race.get('captured_at')
        result['delivery_classification'] = 'OLDER PRICE — LATEST UNAVAILABLE'
    elif result['freshness_at_retrieval'].startswith(('STALE','CLOSED')):
        result['delivery_classification']='EXPIRED'
        result['betting_decision']='EXPIRED'
    from operations.ruffies import attach as attach_ruffies
    if result.get('ruffies_to_watch') and not result.get('ranked_runners'):
        from operations.ruffies import refresh as refresh_ruffies
        result['ruffies_to_watch']=refresh_ruffies(result['ruffies_to_watch'],result,now)
    else:attach_ruffies(race,result,result.get('model_version','UNKNOWN'),now)
    existing_diagnostic=result.pop('diagnostic_assessment', None)
    if mode=='official' and result['freshness_at_retrieval'] == 'FRESH AT CHECK TIME':
        if existing_diagnostic and result.get('market_integrity'):
            from operations.market_integrity import attach
            attach(existing_diagnostic,result['market_integrity'])
        result['diagnostic_assessment'] = existing_diagnostic or diagnostic(result)
    usable = result['freshness_at_retrieval'] == 'FRESH AT CHECK TIME' or older
    if not usable:
        result['ruffies_to_watch'].update(rows=[],research_candidates=0,assessment_state='INSUFFICIENT DATA TO ASSESS RUFFIES — EXPIRED',none_reason='EXPIRED OR CLOSED — no current research watches; request a fresh assessment')
    if mode=='official' or not usable:
        for key in ('best_bets', 'ordered_selections', 'roughies'):
            result[key] = []
        result.pop('best_chance', None)
        for key in ('ranked_runners','most_likely','value_selection'):result.pop(key,None)
        result['progression_bet_type'] = result['recommended_bet_type'] = 'NO BET'
    return result


def refresh_view(view, now=None):
    now = now or utcnow()
    return dict(view, races=[
        dict(race, result=current_result(race, race['result'], view['view'], now))
        for race in view['races']
    ])


def projection(forecast, request, now=None):
    """Explicit official/provisional view; never turn a stale price into a current tip."""
    if request.get('view') == 'status':
        return {k:forecast.get(k) for k in ('schema','run_id','status','date','generated_at','models','blockers','receipt')}
    now = now or utcnow()
    selected=[]
    for race in forecast.get('races', []):
        if request.get('meeting') and not same_meeting(request['meeting'], race['meeting']):
            continue
        if request.get('race') and str(race['race']) != str(request['race']):
            continue
        if request.get('country') and race['country'] != request['country']:
            continue
        if 'market_integrity' not in race and 'data_completeness' in race:
            from operations.market_integrity import archived_race
            race=archived_race(race,race.get('captured_at',forecast.get('captured_at')),now)
        item=dict(race)
        result = current_result(race, race['models'][request['version']], request['view'], now,
                                allow_older=bool(request.get('allow_older')))
        from operations import win_strategy
        scope = forecast.get('request_scope') or {}
        if (win_strategy.active(forecast['date']) and (request.get('meeting') or scope.get('meeting')
                or race.get('single_race_assessment')) and not win_strategy.exotics_requested(request, scope)):
            result = win_strategy.win_only(result)
        item['result']=result
        item.pop('models')
        selected.append(item)
    daily_ruffies = {}
    if request.get('private_daily_ruffies') and not request.get('meeting') and not request.get('race'):
        from operations.ruffies import daily_shortlist
        from operations.daily_best_bets import annotate, race_key, select
        eligible = [race for race in forecast.get('races', [])
                    if request.get('country') in (None, race['country'])]
        choices = select(dict(forecast, races=eligible), request['version'], now)
        daily_ruffies['daily_ruffies'] = daily_shortlist(
            eligible, request['version'], now, excluded_races=choices)
        selected = [dict(race, result=annotate(race['result'], choices[race_key(race)]))
                    for race in selected if race_key(race) in choices]
        selected.sort(key=lambda race: (race['meeting'].casefold(), int(race['race'])))
        daily_ruffies['daily_best_bets'] = list(choices.values())
        # Baseline (overlay off) retained for separate performance tracking.
        baseline = select(dict(forecast, races=eligible), request['version'], now, intelligence=False)
        daily_ruffies['daily_best_bets_baseline'] = list(baseline.values())
        daily_ruffies['daily_ruffies_baseline'] = daily_shortlist(
            eligible, request['version'], now, excluded_races=baseline, intelligence=False)
    if (forecast.get('provider_fallback') or {}).get('outcome')=='USED':
        selected=[dict(r,note=(r.get('note') or '')+'  KROK') for r in selected]
    return dict(**daily_ruffies, schema=SCHEMA,run_id=forecast['run_id'],date=forecast['date'],view=request['view'],
                version=request['version'],status=forecast['status'],races=selected,
                receipt=forecast.get('receipt'),blockers=forecast.get('blockers',[]),
                operational_outcome=forecast.get('operational_outcome'), operational_reason=forecast.get('operational_reason'),
                operational_evidence=forecast.get('operational_evidence'),
                provider=(KROK_LABEL if (forecast.get('provider_fallback') or {}).get('outcome')=='USED' else forecast.get('provider')),
                captured_at=forecast.get('captured_at'),valid_until=forecast.get('valid_until'),
                delivery_visibility=forecast.get('delivery_visibility'),privacy_notice=forecast.get('privacy_notice'))


# PuntersEdge single-race gaps where Krok may still cover the race. Never jumped/closed/abandoned/stale-after-start.
KROK_FALLBACK_CODES = {'meeting_absent_from_provider_snapshot', 'race_absent_from_provider_snapshot',
                       'provider_duplicate_race_identity', 'ambiguous_meeting_identity', 'ambiguous_race_identity',
                       'provider_dated_race_unpriced', 'provider_discovered_race_unpriced',
                       'provider_tab_observation_expired'}
KROK_LABEL = 'Krok fallback · Data provided by Krok Odds'
KROK_FETCH = None   # test hook only; live runs use krok_adapter.fetch


def krok_fallback(day, request, result, gap_code, fetch=None):
    """One Krok read for a race PuntersEdge could not cover. Returns (payload, captured, source, facts) or None.

    Labelled, never silent: the forecast records provider=Krok and provider_fallback, and every slip says so.
    Raw Krok pages are not retained (evidence policy: Krok private retention not reviewed). Free-plan Krok
    credits are limited; a missing key, error or a Krok-side block leaves the original PuntersEdge outcome."""
    from operations.single_race import prepare
    note = dict(primary='PuntersEdge', primary_reason=gap_code, label=KROK_LABEL, attempted_at=utcnow().isoformat())
    inventory = (result.get('provider_acquisition_diagnostics') or {}).get('discovered_races') or []
    candidates = [r for r in inventory if same_meeting(request.get('meeting'), r.get('meeting'))
                  and str(r.get('race')) == str(request.get('race'))]
    try:
        future = len(candidates) == 1 and timestamp(candidates[0]['scheduled_start']) > utcnow()
    except (KeyError, ValueError, TypeError):
        future = False
    if not future:
        result['provider_fallback'] = dict(note, outcome='NOT_ATTEMPTED', reason='No verified future scheduled race identity')
        return None
    key = os.environ.get('KROK_API_KEY', '').strip()
    if not key:
        result['provider_fallback'] = dict(note, outcome='NOT_ATTEMPTED', reason='Krok key not configured')
        return None
    try:
        fetch = fetch or KROK_FETCH
        if fetch is None:
            from krok_adapter import fetch
        usage = []
        payload = fetch(day, key, meter=usage, command=request['command'], country=request.get('country'))
        result.setdefault('provider_usage', []).extend(usage)
        captured = utcnow()
        if captured >= timestamp(candidates[0]['scheduled_start']):
            raise RaceUnavailable('DATA BLOCKED', 'fallback_crossed_advertised_start')
        source, facts = prepare(payload, day, request)
    except RaceUnavailable as exc:
        result['provider_fallback'] = dict(note, outcome='KROK_BLOCKED', reason=exc.code)
        return None
    except Exception as exc:
        result['provider_fallback'] = dict(note, outcome='KROK_UNAVAILABLE', reason=type(exc).__name__)
        return None
    result['provider'] = 'Krok'
    result['provider_fallback'] = dict(note, outcome='USED')
    return payload, captured, source, facts


def normalized_snapshot(payload, day, allow_restricted=False, allow_maiden_2yo=True):
    from krok_adapter import normalize
    snapshot,audit=normalize(payload, day, allow_restricted_classes=allow_restricted, allow_maiden_2yo=allow_maiden_2yo)
    # V7 requires explicit false authorisation flags; these are safety labels,
    # not claims that a provider verified field completeness or eligibility.
    for row in snapshot['runners']:
        row['betting_authorised']=False
        # Quote field names are not bookmaker identities. Preserve the raw
        # provenance and use the evidenced fixed operator as the common label.
        row['_provider_price_field']=row['_price_source']
        if row.get('_bookmaker'):row['_price_source']=row['_bookmaker']
    for row in snapshot['races']:
        row['betting_authorised']=False
    return snapshot,audit


def metadata(payload, day):
    result={}
    for meeting in payload.get('data',[]):
        if str(meeting.get('date',''))[:10]!=day or meeting.get('country') not in ('AU','NZ') or meeting.get('type') not in ('T','R'):
            continue
        for race in meeting.get('races',[]):
            from operations.market_integrity import quote_evidence
            raw_declared=race.get('runners')
            declared = [r for r in raw_declared if isinstance(r,dict)] if isinstance(raw_declared,list) else []
            invalid_declared=not isinstance(raw_declared,list) or len(declared)!=len(raw_declared)
            key=(str(meeting.get('venue','')).casefold(),str(race.get('number')))
            row=dict(country=meeting['country'],meeting=meeting.get('venue'),race=str(race.get('number')),
                     scheduled_start=race.get('jump_time'),price_observed_at=race.get('price_observed_at'),provider_status=race.get('status'),
                     market_open_verified=race.get('market_open_verified'),live_status=race.get('live_status'),
                     assessed_after_advertised_start=race.get('assessed_after_advertised_start'),
                     early_indicative=bool(race.get('early_indicative')),
                     provider_track_condition=race.get('track_condition') or meeting.get('track_hint'),
                     provider_surface=race.get('surface') or meeting.get('surface'),
                     # Card attributes published before capture; overlay input only, never engine input.
                     provider_race_class=race.get('race_class') or race.get('class'),
                     provider_distance_m=race.get('distance_m') if race.get('distance_m') is not None else race.get('distance'),
                     market_context=dict(declared_count=race.get('runner_count'),observed_declared_count=len(declared),
                         active_identities=[[str(r.get('number')),r.get('name')] for r in declared if r.get('is_scratched') is False],
                         unknown_scratching_status=invalid_declared or any(type(r.get('is_scratched')) is not bool for r in declared),
                         quote_evidence=[quote_evidence(r) for r in declared if r.get('is_scratched') is False]),
                     scratchings=[dict(number=str(r.get('number')),horse=r.get('name')) for r in (race.get('runners') if isinstance(race.get('runners'), list) else []) if isinstance(r,dict) and r.get('is_scratched') is True])
            if key in result:
                raise ValueError('Ambiguous country or duplicate race identity')
            result[key]=row
    return result


FEATURE_PRESENCE={}   # 9 Dec input audit: per-input live presence counts for this run (V6)


def invoke(version, snapshot_path, meta, directory, v7_root):
    """Separate interpreters avoid monty/v7 import collisions; no fallback."""
    directory.mkdir(parents=True)
    if version=='V6':
        program='from run_day import run; import sys; run(sys.argv[1],sys.argv[2],sys.argv[3])'
        args=[sys.executable,'-c',program,str(snapshot_path),meta['date'],str(directory)]
        cwd=ROOT
    else:
        args=[sys.executable,'-m','v7.run_provisional_race',str(snapshot_path),
              '--meeting',meta['meeting'],'--race',meta['race'],'--date',meta['date'],
              '--country',meta['country'],'--output-dir',str(directory)]
        # Caller already classified/restricted request explicitly; only a single
        # requested race can reach the restricted-class opt-in.
        if meta.get('single_race'):
            args.append('--allow-restricted')
        cwd=v7_root
    p=subprocess.run(args,cwd=cwd,capture_output=True,text=True,timeout=120)
    if p.returncode:
        raise RuntimeError(version+' inference failed')  # No private stdout/error disclosure.
    import csv
    file=directory/('monty_selections.csv' if version=='V6' else 'v7_research_scores.csv')
    with file.open() as f:
        rows=list(csv.DictReader(f))
    from operations.model_audit import trace
    component_trace=trace(version,directory,v7_root,ROOT/'monty_v6')
    if version=='V6':
        try:
            fp=json.loads((directory/'feature_presence.json').read_text())
            FEATURE_PRESENCE['runners']=FEATURE_PRESENCE.get('runners',0)+fp['runners']
            for n,c in fp['present'].items():FEATURE_PRESENCE.setdefault('present',{})[n]=FEATURE_PRESENCE.get('present',{}).get(n,0)+c
        except Exception:
            pass
    value_watch=None
    if version=='V7':
        value_watch=json.loads((directory/'provisional_selection.json').read_text()).get('provisional_value_candidate')
    return [dict(number=str(r['number'] if version=='V6' else r['runner_id']),horse=r['horse'],
                 odds=float(r['odds'] if version=='V6' else r['fixed_win_odds']),
                 probability=float(r['monty_prob'] if version=='V6' else r['v7_win_probability']),
                 score_trace=component_trace[str(r['number'] if version=='V6' else r['runner_id'])],
                 **({'negative_factor_counterfactual':component_trace[str(r['runner_id'])].get('negative_factor_counterfactual',{})} if version=='V7' else {}),
                 feature_coverage=float(r['feature_coverage']) if version=='V6' else None,
                 known_feature_count=int(r['known_feature_count']) if version=='V7' else None,
                 research_category=r.get('research_category'),
                 value_watch=value_watch if value_watch and str(value_watch['number'])==str(r['runner_id']) else None) for r in rows]


def selection(rows,version='V6'):
    from monty_single_race_ladder import price_ladder
    if len({r['number'] for r in rows})!=len(rows) or not rows:
        raise OutputContractError('invalid_scoring_identities')
    if not all(math.isfinite(r['probability']) and 0<r['probability']<=1 and math.isfinite(r['odds']) and r['odds']>1 for r in rows):
        raise OutputContractError('invalid_scored_values')
    if not math.isclose(sum(r['probability'] for r in rows),1,abs_tol=1e-6):
        raise OutputContractError('unnormalized_race_probabilities')
    market_total=sum(1/r['odds'] for r in rows)
    ranked=[dict(r,market_probability=(1/r['odds'])/market_total,
                 fair_win_odds=1/r['probability'],numerical_win_edge=r['probability']*r['odds']-1)
            for r in sorted(rows,key=lambda r:-r['probability'])]
    ladder=price_ladder(ranked,short_price=4.0)
    # V7's single value-watch marker is separate from the roughie shortlist.
    from operations.ruffies import MIN_ROUGHIE_ODDS
    min_probability = 0 if version == 'V6' else .06
    roughies = [r for r in ranked if r['odds'] >= MIN_ROUGHIE_ODDS
                and r['probability'] >= min_probability
                and r['probability'] * r['odds'] > 1]
    # Scoped selections retain one strongest standard roughie per race.
    total=sum(1/r['odds'] for r in ranked)
    roughies=sorted(roughies,key=lambda r:(r['probability']-(1/r['odds'])/total,r['probability']*r['odds']-1),reverse=True)[:1]
    return dict(ranked_runners=ranked,ordered_selections=ladder['selections'],progression_bet_type=ladder['bet_type'],
                recommended_bet_type='NO BET',best_bets=[],
                best_chance=ranked[0],roughies=[dict(**r,bet_type='WIN',classification='PROVISIONAL VALUE WATCH — NO BET') for r in roughies],
                official_classification='DATA BLOCKED',provisional_classification='RESEARCH ONLY' if version=='V7' else 'PROVISIONAL',
                value_evidence=dict(calibration_verified=False,
                    method='probability * captured fixed-win odds - 1; diagnostic only',
                    approval_evaluator='not implemented; numerical edge cannot authorise betting'),
                betting_authorised=False)


def execute(day, output, v7_root, *, run_id, payload=None, captured=None, request=None, fixture=False, scorer=invoke, timings=False, evidence_policy=None, evidence_certificate=None, evidence_raw_pages=None, acquisition=None, evidence_source=None):
    """Capture once, run both frozen models on byte-identical per-race snapshots."""
    execution_started=monotonic();durations={}
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    public=output/'public';public.mkdir()
    v7_root=Path(v7_root).resolve()
    started=utcnow();request=request or command('RM6',day)
    request_scope={k:request.get(k) for k in ('command','meeting','race','exotics_requested') if request.get(k)}
    result=dict(schema=SCHEMA,date=day,timezone='Australia/Brisbane',run_id=str(run_id),request_scope=request_scope,
                generated_at=started.isoformat(),receipt=f'runs/{day}/{run_id}/receipt.json',source_mode='SIMULATED FIXTURE' if fixture else 'LIVE',
                status='FAILED',models={},races=[],blockers=[],coverage={},qualifying_forecasts=0)
    from operations.evidence.store import Recorder
    source=evidence_source or ('SIMULATED FIXTURE' if fixture else ((payload.get('meta') or {}).get('provider','Krok') if isinstance(payload,dict) else os.getenv('MONTY_PRICE_PROVIDER','PuntersEdge')))
    recorder=Recorder(output,run_id,source,policy=evidence_policy,certificate=evidence_certificate)
    for body,endpoint in evidence_raw_pages or []:recorder.raw(body,endpoint)
    pins={}
    from krok_adapter import IncompleteFields
    stage='date_validation'
    try:
        if not fixture and day!=started.astimezone(TZ).date().isoformat():
            raise ValueError('Live request date is not today in Brisbane')
        stage='frozen_artifact_verification';phase_started=monotonic()
        with timed('frozen_verification', run_id, enabled=timings):
            from monty.integrity import verify_artifacts, validate_model_contract
            verify_artifacts(ROOT/'monty_v6')
            pins={'V6':sha(ROOT/'monty_v6/results/frozen_model.json'),'V7':sha(v7_root/'v7/artifacts/fold_3_model.json')}
            if pins['V7']!=V7_MODEL_SHA:
                raise ValueError('Pinned V7 model hash mismatch')
            for version,root in [('V6',ROOT),('V7',v7_root)]:
                commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
                if version=='V7' and commit!=V7_COMMIT:
                    raise ValueError('Pinned V7 commit mismatch')
                result['models'][version]=dict(commit=commit,model_sha256=pins[version],status='NOT_RUN',research_only=version=='V7')
        durations['frozen_verification_seconds']=monotonic()-phase_started
        v6_model=json.loads((ROOT/'monty_v6/results/frozen_model.json').read_text())
        v7_model=json.loads((v7_root/'v7/artifacts/fold_3_model.json').read_text())
        schemas={'V6':(v6_model['input_feature_names'],validate_model_contract(v6_model,v6_model['input_feature_names'])),
                 'V7':(v7_model.get('names',[]),[n for n,a in zip(v7_model.get('names',[]),v7_model.get('active',[])) if a])}
        stage='provider_capture'
        phase_started=monotonic()
        if payload is None and acquisition is not None:
            payload=acquisition(recorder)
        if payload is None:
            provider=os.getenv('MONTY_PRICE_PROVIDER','PuntersEdge')
            if provider not in ('PuntersEdge','Krok'):raise ValueError('Unsupported configured provider')
            result['provider']=provider
            key=os.environ.get('PUNTERSEDGE_API_KEY' if provider=='PuntersEdge' else 'KROK_API_KEY','').strip()
            result['provider_credentials_configured']=bool(key)
            if not key:raise ValueError('Configured provider credential absent; no fallback attempted')
            # Price-independent preparation starts before the price board is read, so the time between
            # the prices and inference stays short (5 Dec: 49/81 races expired while enrichment ran).
            prefetch=None if fixture else start_prefetch(day)
            with timed('provider_fetch',run_id,enabled=timings):
                result['provider_usage']=[]
                if provider=='PuntersEdge':
                    from puntersedge_adapter import fetch_board
                    payload,captured=fetch_board(day,key,meter=result['provider_usage'],command=request['command'],country=request.get('country'),scope=request if request.get('meeting') else None,observer=recorder.raw if recorder.enabled else None,**({'venue':request['venue']} if request.get('venue') else {}),early=True)
                else:
                    from krok_adapter import fetch
                    payload=fetch(day,key,meter=result['provider_usage'],command=request['command'],country=request.get('country'),**({'observer':recorder.raw} if recorder.enabled else {}))
        result.setdefault('provider',(payload.get('meta') or {}).get('provider','Krok'))
        quote_finish=None
        if not fixture and locals().get('provider')=='PuntersEdge':
            # IDEA-011/012 private quote summary (owner decision 8e71851): stored in the background from the board
            # just read -- no provider calls, and it never delays scoring or delivery.
            from operations import quote_archive
            quote_finish=quote_archive.start(day,str(run_id))
        result['provider_acquisition_diagnostics']={k:v for k,v in (payload.get('meta') or {}).items() if k in ('board_scope','board_races','board_at_limit','discovered_races','discovery_error','omissions','usage_summary','complete_national_coverage_verified',
             'dated_meeting_count','dated_race_count','dated_priced_count','dated_acceptances_error',
             'tab_clock_counts','duplicate_board_races','sponsored_meeting_aliases','account_usage','provider_duplicates_merged','non_thoroughbred_exclusions')}
        durations['provider_acquisition_seconds']=monotonic()-phase_started
        durations['provider_supplied_by_caller']=payload is not None and not result.get('provider_credentials_configured',False)
        recorder.snapshot(payload)
        recorder.checkpoint('provider_captured')
        captured=captured or utcnow()
        encoded=json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        result['provider_snapshot_sha256']=hashlib.sha256(encoded).hexdigest()
        result['captured_at']=captured.isoformat()
        capture_age = (utcnow() - captured).total_seconds()
        if capture_age < 0:
            raise RaceUnavailable('DATA BLOCKED', 'provider_capture_in_future')
        if capture_age >= MAX_AGE_SECONDS:
            raise RaceUnavailable('EXPIRED', 'provider_capture_expired')
        stage='snapshot_validation'
        single=bool(request.get('meeting'))
        facts=None;model_ready=True
        if single:
            from operations.single_race import prepare
            try:
                source,facts=prepare(payload,day,request)
                pe_gap=facts.get('field_outcome')=='ODDS UNAVAILABLE' and result.get('provider')=='PuntersEdge'
                gap_code='provider_odds_unavailable'
            except RaceUnavailable as exc:
                if not (result.get('provider')=='PuntersEdge' and exc.code in KROK_FALLBACK_CODES):raise
                pe_gap,gap_code,pe_error=True,exc.code,exc
            if pe_gap and (not fixture or KROK_FETCH is not None):
                # Owner-approved labelled Krok fallback (6 Dec 13:42): only when PuntersEdge cannot cover the race.
                fallback=krok_fallback(day,request,result,gap_code)
                if fallback is not None:
                    payload,captured,source,facts=fallback
                    encoded=json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
                    result['provider_snapshot_sha256']=hashlib.sha256(encoded).hexdigest()
                    result['captured_at']=captured.isoformat()
                elif locals().get('pe_error'):
                    raise pe_error
        else:
            source = payload
            if request.get('country') and isinstance(payload, dict) and isinstance(payload.get('data'), list):
                source = dict(payload, data=[meeting for meeting in payload['data']
                                            if isinstance(meeting, dict) and meeting.get('country') == request['country']])
        meta=metadata(source,day)
        from krok_adapter import IncompleteFields
        try:
            if single and facts.get('field_outcome'):
                raise IncompleteFields('Incomplete requested field')
            snapshot,audit=normalized_snapshot(source,day,single)
        except IncompleteFields:
            if not single:raise
            model_ready=False
            snapshot=dict(runners=[],races=[dict(meeting=facts['meeting'],race=facts['race'])])
            audit={'skipped':['Requested field lacks complete valid active identities/prices or is closed']}
        from operations import v7_form_ledger
        v7_form_inputs = {} if not fixture and result['provider'] == 'PuntersEdge' and v7_form_ledger.enabled() else None
        if not fixture:
            # Official RQ form inputs for matched Queensland races; never blocks scoring.
            prefetch=locals().get('prefetch') or {}
            from operations.rq_enrichment import enrich
            with timed('enrich_rq',run_id,enabled=timings):
                result['rq_form_enrichment']=(enrich(snapshot,day,fetch=lambda _d:prefetch['rq'].result())
                                              if 'rq' in prefetch else enrich(snapshot,day))
            # Remaining races: PuntersEdge race form (cached per race per day, capped).
            from operations.pe_form_enrichment import enrich as pe_enrich
            with timed('enrich_pe_form',run_id,enabled=timings):
                acquisition_diag = result.get('provider_acquisition_diagnostics') or {}
                result['pe_form_enrichment'] = pe_enrich(
                    snapshot, day, acquisition_diag.get('discovered_races'),
                    board_usage=(acquisition_diag.get('usage_summary') or {})
                    if result['provider'] == 'PuntersEdge' else None,
                    account=acquisition_diag.get('account_usage') if result['provider'] == 'PuntersEdge' else None,
                    **({'v7_form_inputs': v7_form_inputs} if v7_form_inputs is not None else {}))
            # Horse history from official Betfair monthly files (V6's own history source), all states.
            from operations.betfair_history_enrichment import enrich as bf_enrich
            with timed('enrich_betfair_history',run_id,enabled=timings):
                result['betfair_history_enrichment']=(bf_enrich(snapshot,day,store=prefetch['store'].result())
                                                      if prefetch.get('store') and prefetch['store'].result() is not None
                                                      else bf_enrich(snapshot,day))
            # Rider/trainer records from the private ride table (FormFav, PuntersEdge, RQ matched to Betfair).
            from operations.connections_rides import enrich as connections_enrich
            with timed('enrich_connections',run_id,enabled=timings):
                result['connections_enrichment']=(connections_enrich(snapshot,day,table=prefetch['rides'].result())
                                                  if prefetch.get('rides') and prefetch['rides'].result() is not None
                                                  else connections_enrich(snapshot,day))
            # Drift since Monty first priced each runner today (experimental drifter signal).
            from operations.price_movement import enrich as movement_enrich
            result['price_movement']=movement_enrich(snapshot,day)
            # Read-only Betfair exchange prices (owner's key) for the exchange-vs-bookmaker input.
            from operations.betfair_exchange import enrich as exchange_enrich
            result['betfair_exchange']=exchange_enrich(snapshot,day)
        result['coverage']=dict(provider_inventory=provider_inventory(source,day),provider_meetings=len({(r['country'],r['meeting']) for r in meta.values()}),provider_races=len(meta),
            accepted_races=len(snapshot['races']),scored_both=0,independently_verified=0,
            complete_au_nz_coverage_verified=False,provider_skips=audit['skipped'],
            jurisdictions_observed=sorted({r['country'] for r in meta.values()}),
            limitation='Provider-only AU/NZ card; independent TAB meeting completeness unavailable')
        for race in snapshot['races']:
            k=(race['meeting'].casefold(),str(race['race']))
            m=meta.get(k)
            if not m or request.get('country') and m['country'] != request['country']:
                continue
            if request.get('meeting') and (not same_meeting(request['meeting'],k[0]) or k[1]!=str(request['race']) or request.get('country') not in (None,m['country'])):
                continue
            m=dict(m,date=day,single_race=bool(request.get('meeting')))
            runners=[r for r in snapshot['runners'] if (r['meeting'].casefold(),str(r['race']))==k]
            record=dict(**{n:m[n] for n in ['meeting','race','country','scheduled_start','scratchings']},
                        captured_at=captured.isoformat(),price_observed_at=m.get('price_observed_at'),independent_verification=False,
                        provider_track_condition=m.get('provider_track_condition'),provider_surface=m.get('provider_surface'),
                        provider_race_class=m.get('provider_race_class'),provider_distance_m=m.get('provider_distance_m'),
                        pi_runner_inputs={str(r['number']):{k:r['pi_'+k] for k in PI_INPUTS if 'pi_'+k in r} for r in runners if any('pi_'+k in r for k in PI_INPUTS)},
                        scratching_status='PROVIDER ASSERTION ONLY',models={},
                        market_open_verified=m.get('market_open_verified'),live_status=m.get('live_status'),
                        assessed_after_advertised_start=m.get('assessed_after_advertised_start'))
            if m.get('early_indicative'):
                record['early_indicative']=True   # prices older than 5 minutes: EARLY board only, never current
            if single:
                record['single_race_assessment']=True
                record['assessment_facts']=dict(facts,captured_at=captured.isoformat(),scheduled_start=m['scheduled_start'])
            reasons=['independent_fields_scratchings_and_going_unverified','historical_form_incomplete','prospective_value_unverified']
            if single and not model_ready:reasons.append('complete_market_field_required_by_frozen_models')
            if any(not r.get('_bookmaker') for r in runners):
                reasons.append('named_bookmaker_fixed_win_not_available_for_entire_field')
            try:
                # No pre-jump freeze: after the advertised start only a verified-open market may be assessed.
                if timestamp(m['scheduled_start'])<=utcnow() and (not m.get('market_open_verified') or captured < timestamp(m['scheduled_start'])):reasons.append('race_already_due')
            except (TypeError,ValueError):reasons.append('jump_time_unverified')
            record['data_completeness']=dict(active_runners=facts['active_runners'] if single else len(runners),form_history_verified=False)
            blocked_by=['race_already_due','jump_time_unverified','complete_market_field_required_by_frozen_models']
            # A missing TAB attribution is an official evidence gap, not a
            # missing market input. Complete provider prices support research.
            if not any(x in reasons for x in blocked_by):
                # 11 Dec: 55 of 73 races were fresh at capture but their price passed 5 minutes before inference, and
                # were dropped entirely. They now fall to the EARLY board (labelled, never official) when the capture
                # itself is fresh and the race is still open; the official 5-minute rule is unchanged.
                if (not record.get('early_indicative') and freshness(record)!='FRESH AT CHECK TIME'
                        and freshness(dict(record,price_observed_at=record['captured_at']))=='FRESH AT CHECK TIME'):
                    record['early_indicative']=True
                    record['aged_before_inference']=True
                private=output/'private'/str(len(result['races']))
                common=private/'snapshot.json'
                write(common,dict(date=day,runners=runners,races=[race]))
                record['shared_model_input_sha256']=sha(common)
                for version in ['V6','V7']:
                    try:
                        if version=='V7':
                            v7_gap='V7_minimum_three_runners_not_met' if len(runners)<3 else 'V7_requires_consistent_price_provenance' if len({r['_price_source'] for r in runners})!=1 else None
                            if v7_gap:
                                record['models'][version]=dict(status='BLOCKED',official_classification='NO BET',ordered_selections=[],no_bet_reasons=reasons+[v7_gap],betting_authorised=False)
                                continue
                        # 9 Dec two-stage: an early (older-price) race is scored for the EARLY board only. The capture
                        # itself must be fresh and the race not closed; the price age is labelled, never hidden.
                        gate=dict(record,price_observed_at=record['captured_at']) if record.get('early_indicative') else record
                        if freshness(gate)!='FRESH AT CHECK TIME':
                            record['models'][version]=dict(status='BLOCKED',expired_at_completion=True,ordered_selections=[],no_bet_reasons=['capture_expired_or_race_closed_before_inference'])
                            continue
                        model_started=monotonic()
                        rows=scorer(version,common,m,private/version,v7_root)
                        model_seconds=monotonic()-model_started
                        if sha(common)!=record['shared_model_input_sha256']:
                            raise OutputContractError('shared_model_input_mutated')
                        validate_output(rows,runners)
                        books={r['number']:r.get('_bookmaker') for r in runners}
                        rows=[dict(r,bookmaker=books[r['number']]) for r in rows]
                        expired_at_completion=freshness(gate)!='FRESH AT CHECK TIME'
                        form_comparison = None
                        if version == 'V7' and v7_form_inputs and not expired_at_completion:
                            form_key = (m['meeting'].casefold(), str(m['race']))
                            rows, form_comparison = v7_form_ledger.adjust(
                                rows, v7_form_inputs.get(form_key), m['scheduled_start'])
                        astra_comparison = None
                        if version == 'V7' and not expired_at_completion:
                            # Owner 30 Dec: Human Astra Candidate A live in V7 (supplants native families).
                            from operations import v7_human_astra
                            rows, astra_comparison = v7_human_astra.adjust(rows, runners, m['scheduled_start'])
                        s3_comparison = None
                        if version == 'V7' and not expired_at_completion:
                            # Owner 30 Dec: EXPERIMENTAL stewards S3 nudge (wide without cover last start), override.
                            from operations import v7_stewards_s3
                            rows, s3_comparison = v7_stewards_s3.adjust(rows, runners, m['scheduled_start'])
                        if version == 'V7':
                            for row in rows:
                                trace = row.get('score_trace')
                                if trace:
                                    trace.pop('v7_form_native', None)
                                    trace.pop('v7_human_astra_native', None)
                        view=selection(rows,version)
                        if version == 'V7' and v7_form_inputs is not None:
                            view['v7_form_ledger'] = form_comparison or dict(
                                revision=v7_form_ledger.REVISION, status='NEUTRAL',
                                same_probability_vector=True)
                        if version == 'V7':
                            from operations import v7_human_astra
                            view['v7_human_astra'] = astra_comparison or dict(
                                revision=v7_human_astra.REVISION, status='NEUTRAL' if v7_human_astra.enabled() else 'OFF',
                                same_probability_vector=True)
                            from operations import v7_stewards_s3
                            view['v7_stewards_s3'] = s3_comparison or dict(
                                revision=v7_stewards_s3.REVISION, status='NEUTRAL' if v7_stewards_s3.enabled() else 'OFF',
                                experimental=True, same_probability_vector=True)
                        view['input_evidence']=feature_evidence(runners,*schemas[version])
                        if single:
                            origins={r['number']:r['_price_source'] for r in runners}
                            ranked=[dict(r,price_source=origins[r['number']]) for r in view['ranked_runners']]
                            candidates=view['roughies'] if version=='V7' else [r for r in ranked if r.get('research_category') in ('BEST BET','RUFFY') and r['probability']*r['odds']>1]
                            view.update(ranked_runners=ranked,most_likely=ranked[0],value_selection=max(candidates,key=lambda r:r['probability']*r['odds']-1) if candidates else None,reduced_confidence=True)
                        view.update(status='SCORED',model_elapsed_seconds=model_seconds,decision_at=utcnow().isoformat(),no_bet_reasons=reasons.copy(),
                                    bookmaker='TAB ('+result['provider']+' attributed)' if all(r.get('_price_source')=='TAB' for r in runners) else (('Named fixed-win quotes: '+'/'.join(sorted({str(r.get('_bookmaker')) for r in runners}))+' ('+result['provider']+' attributed; TAB unavailable for this field)') if result['provider']!='Krok' else 'Named fixed-win quotes (Krok attributed)') if all(r.get('_bookmaker') for r in runners) else 'Provider win quotes — attribution incomplete',quoted_at=captured.isoformat(),
                                    model_version=version,model_commit=result['models'][version]['commit'])
                        if expired_at_completion:
                            view['expired_at_completion']=True
                            view['no_bet_reasons'].append('race_closed_or_snapshot_expired_during_inference')
                        if version=='V7':view['no_bet_reasons'].append('V7_RESEARCH_ONLY_NOT_APPROVED')
                        if record.get('early_indicative'):
                            view['no_bet_reasons'].append('EARLY_BOARD_ONLY_PRICES_OLDER_THAN_5_MINUTES')
                        record['models'][version]=view
                    except Exception as exc:
                        record['models'][version]=dict(status='FAILED',official_classification='NO BET',ordered_selections=[],
                            no_bet_reasons=[exc.code if isinstance(exc,OutputContractError) else 'inference_failed_'+type(exc).__name__],betting_authorised=False)
                if all(x['status']=='SCORED' for x in record['models'].values()):result['coverage']['scored_both']+=1
            else:
                for v in ['V6','V7']:
                    record['models'][v]=dict(status='BLOCKED',official_classification='NO BET',ordered_selections=[],no_bet_reasons=reasons.copy(),betting_authorised=False)
            for version in ['V6','V7']:classify(record['models'][version],version)
            from operations.market_integrity import analyze,attach
            context=m.get('market_context') or {}
            evidence={r['number']:r for r in context.get('quote_evidence',[])}
            quote_rows=[dict(r,quote_timestamps=evidence.get(r['number'],{}).get('quote_timestamps',[]),
                             quote_time_basis=evidence.get(r['number'],{}).get('quote_time_basis'),
                             bookmaker=r.get('_bookmaker')) for r in runners]
            market_audit=analyze(quote_rows,expected_active=record['data_completeness']['active_runners'],
                captured_at=captured.isoformat(),now=utcnow(),context=context)
            record['market_integrity']=market_audit
            for version,model in record['models'].items():
                attach(model,market_audit)
                for row in model.get('ranked_runners',[]):
                    row['quote_timestamps']=evidence.get(row['number'],{}).get('quote_timestamps',[])
                    row['quote_time_basis']=evidence.get(row['number'],{}).get('quote_time_basis')
                from operations.ruffies import attach as attach_ruffies
                attach_ruffies(record,model,version,utcnow())
                model['quoted_at']=None  # Capture time does not establish upstream offer age.
                model['quote_capture_at']=captured.isoformat()
            if single:
                outcome = ('DATA BLOCKED' if 'race_already_due' in reasons else
                           facts.get('field_outcome', 'FIELD UNAVAILABLE') if not model_ready else None)
                if outcome:
                    result['operational_outcome'] = record['operational_outcome'] = outcome
                    result['operational_reason'] = ('scheduled_jump_time_reached_status_unconfirmed'
                                                    if 'race_already_due' in reasons else 'incomplete_requested_field')
                    for model in record['models'].values():
                        model.update(prediction_classification=outcome, betting_decision=outcome)
                from operations.single_race import annotate
                for version in ['V6','V7']:annotate(record,version)
            result['races'].append(record)
            recorder.checkpoint('race_scored')
        result['status']=summarize(result,request['version'])
        if FEATURE_PRESENCE:result['v6_feature_presence']=dict(FEATURE_PRESENCE)
        result['blockers']=['Betting approval DATA BLOCKED: no independent field/conditions attestation, compatible as-of history or validated prospective approval evaluator','V7 remains research only']
    except RaceUnavailable as exc:
        result.update(status='EXPIRED' if exc.outcome == 'EXPIRED' else 'DATA_BLOCKED', operational_outcome=exc.outcome,
                      operational_reason=exc.code, blockers=[exc.outcome + ' — ' + exc.code])
        if exc.code in ('provider_meeting_status', 'provider_race_status'):
            result['operational_evidence'] = 'KROK PROVIDER ASSERTION ONLY'
    except Exception as exc:
        # Do not expose arbitrary exception strings or URLs containing credentials.
        result['blockers']=[stage+': '+type(exc).__name__]
        result['status']='DATA_BLOCKED' if isinstance(exc,IncompleteFields) else 'FAILED'
    finally:
        if 'operational_outcome' not in result and result['status'] in ('DATA_BLOCKED', 'FAILED', 'EXPIRED'):
            result['operational_outcome'] = {'DATA_BLOCKED': 'DATA BLOCKED', 'FAILED': 'EXECUTION FAILED',
                                             'EXPIRED': 'EXPIRED'}[result['status']]
        for version,path in [('V6',ROOT/'monty_v6/results/frozen_model.json'),('V7',v7_root/'v7/artifacts/fold_3_model.json')]:
            if version in pins and sha(path)!=pins[version]:raise RuntimeError('Frozen model changed')
    result['generated_at']=utcnow().isoformat()
    result['valid_until']=(captured+timedelta(seconds=MAX_AGE_SECONDS)).isoformat() if captured else None
    report_started=monotonic()
    durations['before_report_seconds']=report_started-execution_started
    from operations.evidence.store import public_result
    if not fixture and result.get('source_mode')=='LIVE' and not request.get('meeting'):
        # Daily coverage register (private): what Monty has assessed today and why the rest is missing.
        from operations.coverage import update as coverage_update
        with timed('coverage_register',run_id,enabled=timings):
            result['coverage_register']=coverage_update(day,dict(result,credits=credit_report(result)),
                                                        str(run_id)+('-auto' if request.get('automatic') else ''))
    if not fixture and result.get('source_mode')=='LIVE':
        if locals().get('quote_finish'):
            with timed('quote_archive_wait',run_id,enabled=timings):
                result['quote_archive']=quote_finish()
    if not fixture and result.get('source_mode')=='LIVE' and (result.get('provider')=='PuntersEdge' or result.get('provider_fallback')):
        from operations import credit_ledger
        with timed('credit_ledger',run_id,enabled=timings):
            spent=credit_report(result)
            result['credit_ledger']=credit_ledger.record(dict(
                run=str(run_id),command=request.get('command'),amounts=credit_ledger.categorise(request,result,spent),
                account_usage=(result.get('provider_acquisition_diagnostics') or {}).get('account_usage')))
    evidence=recorder.seal(result)
    import shutil
    private_path=output/'private'
    cleanup_status='NOT_CREATED'
    if private_path.exists():
        try:
            if private_path.is_symlink():private_path.unlink()
            else:shutil.rmtree(private_path)
            cleanup_status='REMOVED'
        except OSError:cleanup_status='FAILED; RUNNER_TEARDOWN_REQUIRED'
    result=public_result(result,evidence,recorder)
    write(public/'forecast.json',result)
    durations['forecast_write_seconds']=monotonic()-report_started
    delivery_views=[]
    for version in ['V6','V7']:
        modes = ['official', 'provisional', 'shadow'] if version == 'V7' else ['official', 'provisional']
        for mode in modes:
            view = projection(result, dict(version=version, view=mode))
            filename=version.lower()+'-'+mode+'.json'
            value=dict(view,snapshot_only=True)
            write(public/filename,value)
            delivery_views.append((filename,value))
    from operations.delivery import manifest
    delivery_hash=manifest(public,result,delivery_views)
    receipt=dict(schema=SCHEMA,run_id=str(run_id),date=day,status=result['status'],
                 forecast_sha256=sha(public/'forecast.json'),provider_snapshot_sha256=result.get('provider_snapshot_sha256'),
                 provider=result.get('provider'),models=result['models'],generated_at=result['generated_at'],source_mode=result['source_mode'],
                 operational_outcome=result.get('operational_outcome'), operational_reason=result.get('operational_reason'),
                 processing_timings=durations,delivery_manifest_sha256=delivery_hash,
                 provider_usage=result.get('provider_usage'),
                 credits=credit_report(result),
                 qualifying_forecasts=0,model_artifacts_unchanged=len(pins)==2,evidence=result['evidence'],private_plaintext_cleanup=cleanup_status)
    write(public/'receipt.json',receipt)
    return result


PI_INPUTS=('beaten_fav_step_up','drifter','exchange_discount','portable_recent')


def start_prefetch(day):
    """Start price-independent loads in background threads; results are joined after the capture."""
    from concurrent.futures import ThreadPoolExecutor
    pool=ThreadPoolExecutor(max_workers=3,thread_name_prefix='monty-prefetch')
    jobs={}
    def safe(fn):
        def run():
            try:return fn()
            except Exception:return None  # the step falls back to its own loader and never blocks scoring
        return run
    if os.environ.get('MONTY_RQ_FORM','').strip().lower()=='on':
        from operations.rq_enrichment import _download
        from datetime import date as _date
        jobs['rq']=pool.submit(lambda:_download(_date.fromisoformat(str(day))))
    mode=os.environ.get('MONTY_BETFAIR_HISTORY','').lower()
    if mode in ('on','context') and os.environ.get('MONTY_BETFAIR_HISTORY_PATH'):
        from operations.betfair_history_enrichment import load_store
        jobs['store']=pool.submit(safe(lambda:load_store(open(os.environ['MONTY_BETFAIR_HISTORY_PATH'],'rb').read())))
    if os.environ.get('MONTY_CONNECTIONS','').lower()=='on' and os.environ.get('MONTY_CONNECTIONS_PATH'):
        from operations.connections_rides import load
        jobs['rides']=pool.submit(safe(lambda:load(open(os.environ['MONTY_CONNECTIONS_PATH'],'rb').read())))
    pool.shutdown(wait=False)
    return jobs


def credit_report(result):
    """PuntersEdge credits this run actually spent, from the provider's own per-call cost headers."""
    from operations.data_acquisition import usage_summary
    capture = ((result.get('provider_acquisition_diagnostics') or {}).get('usage_summary')
               or usage_summary(result.get('provider_usage') or []))
    form = (result.get('pe_form_enrichment') or {}).get('credits_measured') or usage_summary([])
    parts = [capture, form]
    known = all(p['total_credits'] is not None for p in parts)
    return dict(capture=capture, pe_form=form, measured_total=sum(p['measured_credits'] for p in parts),
                total_credits=sum(p['total_credits'] for p in parts) if known else None)


def ticket(view, *, archived=False, now=None):
    if not archived:
        view = refresh_view(view, now)
    version=view['version'];mode=view['view']
    title=f'MONTY {version} — '+('OFFICIAL SELECTION SLIP' if version=='V6' and mode=='official' else 'SHADOW SELECTION SLIP (RESEARCH ONLY)' if version=='V7' else 'PROVISIONAL SELECTION SLIP')
    if mode=='combined':title='MONTY — SMART BETTING TICKET'
    lines=[title,view['date']+' · Australia/Brisbane','Provider: '+str(view.get('provider') or 'UNVERIFIED')+' · Capture: '+str(view.get('captured_at') or 'UNVERIFIED'),'No qualified wagers — see prediction and betting decisions separately','']
    if view.get('privacy_notice'):lines.extend([view['privacy_notice'],''])
    if mode=='provisional':lines.insert(2,'PROVISIONAL ASSESSMENT — incomplete verification; not a qualified bet')
    if archived:
        lines.insert(2, 'ARCHIVED SNAPSHOT — check request freshness before use')
    from operations.single_race import quote_text
    from operations.ruffies import daily_text, MIN_ROUGHIE_ODDS
    daily = 'daily_ruffies' in view
    if not archived:
        lines.extend(daily_text(view, now))
    for race in view['races']:
        lines.append(race['meeting']+' R'+str(race['race']))
        result=race['result'];rows=result.get('ordered_selections',[])
        if result.get('daily_best_bet') and result.get('freshness_at_retrieval') == 'FRESH AT CHECK TIME':
            from operations.daily_best_bets import label
            lines.append(label(result['daily_best_bet']))
        if result.get('assessment_engine'):
            lines.append(result['assessment_engine'])
        market=result.get('market_integrity') or race.get('market_integrity')
        if market:
            book='UNKNOWN (incomplete field)' if market['book_percentage'] is None else f"{market['book_percentage']:.3f}%"
            lines.append('MARKET '+market['status']+' · book '+book+' · NO BET')
            lines.append('Market warnings: '+', '.join(market['warnings']))
        lines.append('Prediction: '+result.get('prediction_classification',result.get('status','UNKNOWN'))+' · Betting: '+result.get('betting_decision',result.get('official_classification','UNKNOWN')))
        diag=result.get('diagnostic_assessment')
        if diag:
            lines.append('DIAGNOSTIC '+diag['classification']+' — genuine model assessment; NOT QUALIFIED')
            rows=diag['ordered_selections']
        if race.get('single_race_assessment'):
            lines.append(result.get('assessment_level','NO CURRENT ASSESSMENT'))
            lines.append('REDUCED CONFIDENCE — missing data disclosed; betting approval unavailable')
        if result.get('form_assessment_request') and not result.get('freshness_at_retrieval','').startswith(('STALE','CLOSED')):
            lines.append('No Monty model rankings were generated.')
        if rows:
            lines.append((diag['progression_bet_type'] if diag else result['progression_bet_type'])+' assessment only — no wager authorised')
            for i,r in enumerate(rows):
                text=f"#{r['number']} {r['horse']} — {quote_text(r)}"
                if r.get('bookmaker'):text+=' ('+r['bookmaker']+')'
                lines.append(('**'+text+'**') if i==0 else text)
        if race.get('single_race_assessment') and rows:
            value=result.get('value_selection')
            lines.append('MOST LIKELY: #'+str(rows[0]['number'])+' '+rows[0]['horse']+' — not automatically a value bet')
            lines.append(('PROVISIONAL VALUE WATCH · WIN ONLY · #'+str(value['number'])+' '+value['horse']+' — '+quote_text(value)+' · NO BET') if value else 'VALUE: no supported positive-edge candidate')
        section=result.get('ruffies_to_watch') or {}
        displayed=set(section.get('covered_runner_numbers',[]))
        for roughie in (() if daily else (diag or result).get('roughies', [])):
            if (roughie.get('odds') or 0) < MIN_ROUGHIE_ODDS or str(roughie['number']) in displayed:continue
            book = f" ({roughie['bookmaker']})" if roughie.get('bookmaker') else ''
            lines.append(f"RUFFY / VALUE WATCH · WIN ONLY · #{roughie['number']} {roughie['horse']} — {quote_text(roughie)}{book} · {roughie.get('assessment_engine', 'diagnostic')} · NO BET")
            if roughie.get('value_attribution'):lines.append('  '+roughie['value_attribution']+' · diagnostic only')
        if mode == 'combined' and result.get('freshness_at_retrieval') == 'FRESH AT CHECK TIME':
            for engine, state in result.get('combined_ruffie_assessments', {}).items():
                lines.append(f"Ruffy research assessment ({engine}): {state}")
        elif not daily:
            from operations.ruffies import text as ruffie_text
            lines.extend(ruffie_text(result))
        lines.append('Limitations: '+', '.join(result.get('no_bet_reasons',[])))
        timing = 'Historical quote' if archived else result.get('freshness_at_retrieval', 'UNKNOWN')
        lines.append('Quote '+str(race['captured_at'])+' · '+timing)
        lines.append('')
    lines.append('LEGEND: WIN · Q = 2-horse boxed quinella · T = 3-horse boxed trifecta · FF = 4-horse boxed first four. $4 progression uses ranked fixed-win odds; ruffies WIN ONLY. Provisional/research assessments are not approved wagers.')
    lines.append('IN MONTY WE TRUST')
    return '\n'.join(lines)+'\n'


def main():
    p=argparse.ArgumentParser();p.add_argument('--command',default='RM6');p.add_argument('--date');p.add_argument('--country',choices=['AU','NZ'])
    p.add_argument('--output',type=Path,required=True);p.add_argument('--v7-root',type=Path,required=True);p.add_argument('--run-id',required=True)
    p.add_argument('--fixture',type=Path)
    p.add_argument('--timings', action='store_true')
    a=p.parse_args();req=command(a.command,a.date,a.country)
    if req.get('view')=='status':raise SystemExit('C reads published latest.json; it never starts inference')
    payload=json.loads(a.fixture.read_text()) if a.fixture else None
    result=execute(req['date'],a.output,a.v7_root,run_id=a.run_id,request=req,payload=payload,fixture=bool(a.fixture),timings=a.timings)
    for path in (a.output/'public').glob('v[67]-*.json'):
        view = json.loads(path.read_text())
        path.with_suffix('.txt').write_text(ticket(view, archived=True))
    from operations.render import render_all
    render_all(a.output/'public')
    print(json.dumps({'run_id':a.run_id,'status':result['status'],'races':len(result['races']),'source_mode':result['source_mode']}))
    return 1 if result['status']=='FAILED' else 0


if __name__=='__main__':raise SystemExit(main())
