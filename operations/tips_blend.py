"""Owner 14 Dec 2026 23:41 (Y): expert tips enter the OFFICIAL daily selections from 15 Dec at 10%.

For each race, V6 runner probability becomes (1 - W) * V6 + W * tip share, where tip share = tips on the horse /
tips in the race. Both sum to one, so the blend does too. Only tips published before the capture time (and before
the race starts) count. Races without tips are unchanged. Any failure loading tips means pure V6, never a block.
Switch off by setting "v6_weight" to 0 in operations/tips_policy.json.
"""
import copy
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

POLICY = Path(__file__).with_name('tips_policy.json')
_cache = {}


def policy():
    try:
        return json.loads(POLICY.read_text())
    except (OSError, ValueError):
        return dict(v6_weight=0.0)


def when(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def load_rows(day, sink=None):
    """Tip rows for `day` from every capture on the private expert-research branch (that day and the day before)."""
    if day in _cache:
        return _cache[day]
    from operations.private_delivery import Sink
    sink = sink or Sink(branch='expert-research')
    rows = []
    base = datetime.fromisoformat(day).date()
    for folder in (base - timedelta(days=1), base):
        for stamp in sink.api(f'contents/feeds/{folder}?ref=expert-research', optional=True) or []:
            raw = sink.read(f"feeds/{folder}/{stamp['name']}/tips.json")
            if raw:
                doc = json.loads(raw)
                rows += [r for r in doc.get('rows', []) if r.get('date') == day]
                rows += [dict(r, needs_field_match=True) for r in doc.get('article_candidates', []) if r.get('date') == day]
    _cache[day] = rows
    return rows


def counts(rows, captured_at):
    """{(meeting.lower(), race): {number: tips}} from tips published before the capture."""
    from operations.tip_feeds_parse import dedupe
    out = defaultdict(lambda: defaultdict(int))
    cutoff = when(captured_at)
    for row in dedupe(rows):
        if when(row['published_at']) < cutoff:
            from operations.meeting_names import normal
            out[(normal(row['meeting']), int(row['race']))][int(row['number'])] += 1
    return out


def race_tips_key(meeting, race, tips):
    """The tips key for a forecast race: exact venue, sponsored-name venue, or known racecourse name."""
    from operations.meeting_names import course_venue, normal, same_meeting
    names = [normal(meeting), course_venue(meeting)]
    for name in names:
        if name and (name, race) in tips:
            return name, race
    for tip_meeting, tip_race in tips:
        if tip_race == race and same_meeting(tip_meeting, meeting):
            return tip_meeting, tip_race
    return normal(meeting), race


def apply(forecast, rows=None, weight=None, band_weight=None, v7_weight=None, *, paired=None):
    """A copy of the forecast with V6 (and, from 16 Dec, V7) probabilities blended with tip share. Returns (forecast, summary)."""
    from operations import sweet_band
    weight = policy().get('v6_weight', 0.0) if weight is None else weight
    day = forecast.get('date')
    band_weight = sweet_band.weight_for(day) if band_weight is None else band_weight
    if (not weight and not band_weight) or not day or not forecast.get('captured_at'):
        return forecast, dict(status='OFF', weight=0.0)
    tips, tip_status = {}, 'OFF'
    if weight:
        try:
            rows = load_rows(day) if rows is None else rows
            from operations.tip_feeds_parse import bind_article_rows
            candidates = [r for r in rows if r.get('needs_field_match') or r.get('source') == 'beforeyoubet']
            legacy = [r for r in rows if not r.get('needs_field_match') and r.get('source') != 'beforeyoubet']
            tips = counts(legacy + bind_article_rows(candidates, forecast), forecast['captured_at'])
            tip_status = 'ON'
        except Exception as error:                              # never block selections
            tips, tip_status = {}, 'UNAVAILABLE'
            if not band_weight:
                return forecast, dict(status='UNAVAILABLE', weight=0.0, reason=type(error).__name__)
    # Owner 16 Dec 10:11: the same tips blend for V7, so both engines compete on equal terms for the top 3.
    v7_weight = policy().get('v7_weight', 0.0) if v7_weight is None else v7_weight
    v7_weight = v7_weight if (weight and tip_status == 'ON') else 0.0
    engines = [('V6', weight, band_weight)] + ([('V7', v7_weight, 0.0)] if v7_weight else [])
    out, blended = _blend(forecast, tips, engines)
    if paired is not None:
        paired['result'], _ = _blend(paired['forecast'], tips, engines)
    return out, dict(status=tip_status if weight else 'OFF', weight=weight if tip_status == 'ON' else 0.0,
                     v7_weight=v7_weight if tip_status == 'ON' else 0.0,
                     band_weight=band_weight, races_blended=blended, tip_rows=len(rows or []))


def _blend(forecast, tips, engines):
    out = copy.deepcopy(forecast)
    blended = 0
    for race in out.get('races') or []:
        try:
            key = race_tips_key(race['meeting'], int(race['race']), tips)
            start = race.get('scheduled_start')
            if start and when(forecast['captured_at']) >= when(start):
                continue
        except (KeyError, TypeError, ValueError):
            continue
        done = [blend_model((race.get('models') or {}).get(engine) or {}, key, tips, w_engine, band_engine)
                for engine, w_engine, band_engine in engines]
        blended += 1 if any(done) else 0
    return out, blended


def blend_model(model, key, tips, weight, band_weight):
    """Blend one engine's ranked runners in place. Returns 1 if the race was blended, else 0."""
    from operations import sweet_band
    if True:
        ranked = model.get('ranked_runners') or []
        numbers = {}
        for row in ranked:
            try:
                numbers[int(row['number'])] = row
            except (KeyError, TypeError, ValueError):
                pass
        counted = {n: c for n, c in (tips.get(key) or {}).items() if n in numbers}
        total = sum(counted.values())
        band = sweet_band.shares(ranked) if band_weight else {}
        if (not total and not band) or not all(isinstance(r.get('probability'), (int, float)) for r in ranked):
            return 0
        w_tip = weight if total else 0.0
        w_band = band_weight if band else 0.0
        # Owner 14–15 Dec: rating = (1 - tips - band) V6 + tips share + $6–$7.99 band share (factors present only).
        for number, row in numbers.items():
            row['probability_v6_pure'] = row['probability']
            row['probability'] = ((1 - w_tip - w_band) * row['probability']
                                  + (w_tip * counted.get(number, 0) / total if total else 0.0)
                                  + w_band * band.get(number, 0.0))
            row['tips'] = counted.get(number, 0)
            if number in band:
                row['band_share'] = band[number]
        model['tips_factor'] = dict(weight=w_tip, tips=total, band_weight=w_band, band_runners=len(band))
        if model.get('best_bets'):          # keep standard qualifiers pointing at the same rows
            by_number = {str(n): r for n, r in numbers.items()}
            model['best_bets'] = [dict(b, probability=by_number[str(b['number'])]['probability'])
                                  if str(b.get('number')) in by_number else b for b in model['best_bets']]
        return 1
