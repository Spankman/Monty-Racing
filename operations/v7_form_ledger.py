"""Owner-approved V7 prep and distance-change replacement, from the existing PE cache."""
from datetime import date, datetime, timezone
import math
import os

REVISION = 'V7-FORM-LEDGER-20261228.1'
PREP = {1: -0.0016495525557205409, 2: 0.006427070243438149, 3: -0.005538784864321269, 'fit': 0.0}
DISTANCE = {'down': 0.01628958337350289, 'up': -0.0040761314065451085, 'small': 0.0}
NATIVE = {
    'prep': ('days_since_run_log', 'resuming_60d', 'quick_backup_7d'),
    'distance': ('distance_change_km', 'up_200m', 'down_200m'),
}
MIN_RATIO, MAX_RATIO = .85, 1.15


def enabled():
    return os.getenv('MONTY_V7_FORM_LEDGER', '').strip().lower() not in ('off', 'false', '0', 'disabled')


def clock(value):
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else None
    except (TypeError, ValueError):
        return None


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def cache_input(day, race_id, form, runner, observed_at):
    """Derive tags from the verified same-day PE cache, never from outcome/odds fields."""
    start = clock(form.get('start_time'))
    cutoff = clock(form.get('form_as_at'))
    if (form.get('meeting_date') != str(day) or str(form.get('race_id')) != str(race_id)
            or runner.get('scratched') is not False or not start or observed_at >= start
            or (cutoff is not None and cutoff > start)):
        return None
    try:
        today = date.fromisoformat(str(day))
        completed = [r for r in runner.get('runs') or [] if r.get('status') == 'ran']
        dated = [(date.fromisoformat(r['date']), r) for r in completed]
        if not dated or any(d >= today for d, _ in dated) or len({d for d, _ in dated}) != len(dated):
            return None
        dated.sort(key=lambda item: item[0], reverse=True)
        last_date, last = dated[0]
        if runner.get('last_start_date') and runner['last_start_date'] != last_date.isoformat():
            return None
    except (ValueError, TypeError, KeyError):
        return None
    dates = [today] + [d for d, _ in dated[:3]]
    gaps = [(a - b).days for a, b in zip(dates, dates[1:])]
    tags = {}
    stage = next((i for i, gap in enumerate(gaps, 1) if gap >= 60), None)
    if stage is not None or len(gaps) == 3:
        tags['prep'] = stage if stage is not None else 'fit'
    current, previous = form.get('distance_m'), last.get('distance_m')
    if all(finite(x) and x > 0 for x in (current, previous)):
        delta = current - previous
        tags['distance'] = 'up' if delta >= 200 else 'down' if delta <= -200 else 'small'
    if not tags:
        return None
    return dict(tags=tags, start=start.isoformat(), observed_at=observed_at.isoformat(),
                source=f'pe-form-cache/{day}/{race_id}.json')


def native_terms(values, term_names, finite_columns, feature_names):
    """Extract full calibrated old terms, including active missing indicators."""
    import numpy as np

    out = {}
    for family, names in NATIVE.items():
        if not set(names) <= set(feature_names):
            continue
        terms = [name for name in term_names if name in names or name.removesuffix('_missing') in names]
        if not set(names) <= set(terms) or not all(f'{name}_missing' in terms for name in names):
            continue
        indices = [term_names.index(name) for name in terms]
        contributions = values[:, indices].sum(axis=1)
        # Keep a distinction between a genuinely observed term and its imputation.
        observed = np.any(finite_columns[:, [feature_names.index(name) for name in names]], axis=1)
        out[family] = [(float(value), bool(known)) for value, known in zip(contributions, observed)]
    return out


def bounded_normalise(base, delta):
    """Limit final, renormalised probability ratios while preserving total mass."""
    scores = [math.log(p) + d for p, d in zip(base, delta)]
    peak = max(scores)
    values = [math.exp(s - peak) for s in scores]
    total = sum(values)
    raw = [v / total for v in values]
    alpha = 1.0
    for p, q in zip(base, raw):
        change = q / p - 1
        if change > MAX_RATIO - 1:
            alpha = min(alpha, (MAX_RATIO - 1) / change)
        elif change < MIN_RATIO - 1:
            alpha = min(alpha, (MIN_RATIO - 1) / change)
    return [p + alpha * (q - p) for p, q in zip(base, raw)]


def adjust(rows, inputs, scheduled_start, now=None):
    """Return adjusted V7 rows plus a private comparison. No input means original objects."""
    if not enabled() or not inputs:
        return rows, None
    start = clock(scheduled_start)
    now = now or datetime.now(timezone.utc)
    if not start or now >= start:
        return rows, None
    before, delta, events = [], [], {}
    for row in rows:
        number = str(row['number'])
        before.append(row['probability'])
        info = inputs.get(number) or {}
        observed = clock(info.get('observed_at'))
        native = (row.get('score_trace') or {}).get('v7_form_native') or {}
        changes = {}
        if observed and clock(info.get('start')) == start and observed <= now:
            for family, coeffs in (('prep', PREP), ('distance', DISTANCE)):
                tag = info.get('tags', {}).get(family)
                prior = native.get(family)
                if tag in coeffs and prior is not None and finite(prior[0]):
                    # Supplant the existing direct family rather than adding another copy.
                    changes[family] = coeffs[tag] - prior[0]
        if changes:
            events[number] = dict(families=list(changes), source=info['source'],
                                  observed_at=info['observed_at'])
        delta.append(sum(changes.values()))
    if not events or not math.isclose(sum(before), 1, abs_tol=1e-6):
        return rows, None
    after = bounded_normalise(before, delta) if any(delta) else before
    if all(math.isclose(a, b, rel_tol=0, abs_tol=1e-15) for a, b in zip(after, before)):
        return rows, None
    out = [dict(row, probability=p) for row, p in zip(rows, after)]
    return out, dict(revision=REVISION, status='APPLIED', return_basis='hypothetical gross; no commission', inputs=events,
                     without={str(r['number']): p for r, p in zip(rows, before)},
                     with_factors={str(r['number']): p for r, p in zip(rows, after)})


def assessment_model(race):
    """Owner 28 Dec (option 2): BEST PLACE and Best Exotics stay on V6; the form factors act only on V7's own picks."""
    return 'V6'


def _assessment_model_v7(race):
    """Unused: the V7 switch for place/exotics, kept for a later owner decision."""
    models = race.get('models') or {}
    candidate = models.get('V7') or {}
    admission = candidate.get('v7_form_ledger') or {}
    return 'V7' if (enabled() and candidate.get('status') == 'SCORED'
                    and admission.get('revision') == REVISION and admission.get('status') == 'APPLIED') else 'V6'

def without_form(forecast, now):
    """Recreate the original V7 view from the exact pre-adjustment vector."""
    from monty_operations import selection
    from operations.market_integrity import attach
    from operations.ruffies import attach as attach_ruffies

    races = []
    changed = False
    for race in forecast.get('races', ()):
        model = race.get('models', {}).get('V7') or {}
        original = (model.get('v7_form_ledger') or {}).get('without')
        if not original:
            races.append(race)
            continue
        rows = [dict(row, probability=original[str(row['number'])]) for row in model['ranked_runners']]
        original_view = selection(rows, 'V7')
        restored = dict(model, **{key: original_view[key] for key in (
            'ranked_runners', 'ordered_selections', 'progression_bet_type', 'best_chance', 'roughies')})
        restored.pop('v7_form_ledger')
        if model.get('market_integrity'):
            attach(restored, model['market_integrity'])
        old_race = dict(race, models=dict(race['models'], V7=restored))
        attach_ruffies(old_race, restored, 'V7', now)
        races.append(old_race)
        changed = True
    return dict(forecast, races=races) if changed else None
