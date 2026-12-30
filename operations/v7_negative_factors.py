"""Human Astra: prospective native V7 term-zero ablation, not a refit.

The 2022/23 matrix tested related historical track/distance win/place groups.
Native V7 residuals are not identical: this is a transfer hypothesis, not a
validated gain. Use actual reconciled V7 term contributions, never invented
rates. Retain only counterfactual predictions (not raw form or term matrices).
"""
import math
import os

REVISION = 'V7-NEGATIVE-20261221.1'
TRACK = 'track_win_residual'
DISTANCE = 'distance_win_residual'


def counterfactuals(logits, contributions, term_names, feature_names, observed):
    """Return full-field probabilities after setting selected native weights to zero."""
    import numpy as np
    result = {}
    for purpose, terms in [('top', (TRACK,)), ('roughie', (TRACK, DISTANCE))]:
        active = [t for t in terms if t in term_names and t in feature_names
                  and observed[:, feature_names.index(t)].all()]
        if not active:
            continue
        scores = logits - contributions[:, [term_names.index(t) for t in active]].sum(axis=1)
        probs = np.exp(scores - scores.max())
        probs /= probs.sum()
        if np.isfinite(probs).all() and (probs > 0).all():
            result[purpose] = (active, probs)
    return result


def augment(race, rows, overlay, version, purpose):
    if (version != 'V7' or not overlay or purpose not in ('top', 'roughie')
            or os.getenv('MONTY_V7_NEGATIVE_FACTORS', 'on').lower() in ('off', '0', 'false', 'disabled')):
        return overlay
    try:
        numbers = [str(r['number']) for r in rows]
        if (len(numbers) < 3 or len(set(numbers)) != len(numbers)
                or set(numbers) != set(overlay)
                or len(numbers) != race['data_completeness']['active_runners']
                or len({r.get('bookmaker') for r in rows}) != 1
                or not all(r.get('bookmaker') for r in rows)):
            return overlay
        market = race.get('models', {}).get('V7', {}).get('market_integrity') or race.get('market_integrity') or {}
        if not market.get('complete_price_vector'):
            return overlay
        inputs = [r['negative_factor_counterfactual'][purpose] for r in rows]
        terms = inputs[0]['terms']
        allowed = {TRACK} if purpose == 'top' else {TRACK, DISTANCE}
        if not terms or not set(terms) <= allowed or len(terms) != len(set(terms)):
            return overlay
        if any(x['revision'] != REVISION or x['terms'] != terms for x in inputs):
            return overlay
        form_baseline = (race.get('models', {}).get('V7', {}).get('v7_form_ledger') or {}).get('without', {})
        # 30 Dec: if only Human Astra changed V7, its 'without' is the native vector (so its change is kept).
        form_baseline = form_baseline or (race.get('models', {}).get('V7', {}).get('v7_human_astra') or {}).get('without', {})
        form_baseline = form_baseline or (race.get('models', {}).get('V7', {}).get('v7_stewards_s3') or {}).get('without', {})
        baseline = [form_baseline.get(str(r['number']), r.get('probability_v6_pure', r['probability'])) for r in rows]
        alternate = [x['probability'] for x in inputs]
        current = [overlay[n]['pi_probability'] for n in numbers]
        for vector in (baseline, alternate, current):
            if not all(type(v) in (int, float) and math.isfinite(v) and 0 < v <= 1 for v in vector):
                return overlay
            if not math.isclose(sum(vector), 1, abs_tol=1e-6):
                return overlay
        # Incremental native log-ratio preserves the established PI blend. The
        # post-tips composition is experimental; frozen probabilities stay intact.
        delta = [math.log(a) - math.log(b) for a, b in zip(alternate, baseline)]
        scores = [math.log(p) + d for p, d in zip(current, delta)]
        peak = max(scores)
        exp = [math.exp(s - peak) for s in scores]
        total = sum(exp)
        return {n: dict(pi_probability=e/total, signals=list(overlay[n]['signals']) + [
            dict(signal='v7_native_negative_ablation', enabled=True, weight=0.0,
                 contribution=d, evidence=REVISION + '; zeroed ' + ','.join(terms) +
                 '; related historical group transfer, not validated')])
                for n, e, d in zip(numbers, exp, delta)}
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        return overlay
