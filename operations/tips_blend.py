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
                rows += [r for r in json.loads(raw).get('rows', []) if r.get('date') == day]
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


def apply(forecast, rows=None, weight=None):
    """A copy of the forecast with V6 probabilities blended with tip share. Returns (forecast, summary)."""
    weight = policy().get('v6_weight', 0.0) if weight is None else weight
    day = forecast.get('date')
    if not weight or not day or not forecast.get('captured_at'):
        return forecast, dict(status='OFF', weight=0.0)
    try:
        rows = load_rows(day) if rows is None else rows
        tips = counts(rows, forecast['captured_at'])
    except Exception as error:                                  # never block selections
        return forecast, dict(status='UNAVAILABLE', weight=0.0, reason=type(error).__name__)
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
        model = (race.get('models') or {}).get('V6') or {}
        ranked = model.get('ranked_runners') or []
        numbers = {}
        for row in ranked:
            try:
                numbers[int(row['number'])] = row
            except (KeyError, TypeError, ValueError):
                pass
        counted = {n: c for n, c in (tips.get(key) or {}).items() if n in numbers}
        total = sum(counted.values())
        if not total or not all(isinstance(r.get('probability'), (int, float)) for r in ranked):
            continue
        for number, row in numbers.items():
            row['probability_v6_pure'] = row['probability']
            row['probability'] = (1 - weight) * row['probability'] + weight * counted.get(number, 0) / total
            row['tips'] = counted.get(number, 0)
        model['tips_factor'] = dict(weight=weight, tips=total, sources_counted=True)
        if model.get('best_bets'):          # keep standard qualifiers pointing at the same rows
            by_number = {str(n): r for n, r in numbers.items()}
            model['best_bets'] = [dict(b, probability=by_number[str(b['number'])]['probability'])
                                  if str(b.get('number')) in by_number else b for b in model['best_bets']]
        blended += 1
    return out, dict(status='ON', weight=weight, races_blended=blended, tip_rows=len(rows))
