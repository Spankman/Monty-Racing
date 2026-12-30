"""Owner-approved V7 Human Astra adjustment (30 Dec 2026): Stage 2 Candidate A.

Candidate A (pre-registered research/PREREG_HUMAN_ASTRA_SWEEP_20261230.md, run 52646917226, re-run in parallel
52647781771): class rise + relative barrier + relative weight, each +0.025 log-odds per 2021 SD, measured on top of
the market. Selected on 2021, held in 2022 (95% CI −0.00147 to −0.00060 nats/race) and in 2023 (−0.00076).

Applied to V7 only, like #920: V7 is market + native corrections, so the native barrier, benchmark-class-change
and weight families are SUPPLANTED (removed and replaced), never stacked. A missing input stays neutral.
Final probabilities are renormalised with every runner's ratio bounded to 0.85–1.15.
Off switch: MONTY_V7_HUMAN_ASTRA=off restores the exact previous vector. Both vectors are kept for scoring.
"""
from datetime import datetime, timezone
import math
import os

from operations.v7_form_ledger import bounded_normalise, clock, finite

REVISION = 'V7-HUMAN-ASTRA-20261230.1'
# Raw-unit log-odds per unit = 0.025 / (2021 SD). 2021 means are the neutral value for a missing input.
SD = {'class_rise': 0.2016811063647342, 'barrier_rel': 0.31962007243785, 'weight_rel': 2.1405993303898936}
MEAN = {'class_rise': 0.04247980226509757, 'barrier_rel': 0.4991588180352296, 'weight_rel': 0.021649945666700757}
WEIGHT_PER_SD = 0.025
COEF = {name: WEIGHT_PER_SD / sd for name, sd in SD.items()}
NATIVE = {
    'barrier': ('barrier', 'barrier_fraction', 'inside_three', 'outside_barrier', 'barrier_x_distance'),
    'class': ('benchmark_class_change',),
    'weight': ('allocated_weight', 'effective_weight', 'weight_change'),
}


def enabled():
    return os.getenv('MONTY_V7_HUMAN_ASTRA', '').strip().lower() not in ('off', 'false', '0', 'disabled')


def native_terms(values, term_names):
    """Per-runner calibrated contribution of each native family (including its missing indicators)."""
    out = {}
    for family, names in NATIVE.items():
        idx = [i for i, t in enumerate(term_names) if t in names or t.removesuffix('_missing') in names]
        if idx:
            out[family] = [float(v) for v in values[:, idx].sum(axis=1)]
    return out


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def inputs(runners):
    """Live inputs from the validated field: barrier, allocated weight, PE benchmark class change."""
    n = len(runners)
    weights = {str(r['number']): number(r.get('weight') if r.get('weight') is not None else r.get('allocated_weight'))
               for r in runners}
    known = [w for w in weights.values() if w is not None and w > 0]
    mean_weight = sum(known) / len(known) if len(known) >= 2 else None
    out = {}
    for r in runners:
        key = str(r['number'])
        barrier = number(r.get('barrier'))
        change = number(r.get('benchmark_class_change'))
        w = weights[key]
        out[key] = dict(
            barrier_rel=((barrier - 1) / (n - 1)) if barrier is not None and barrier >= 1 and n > 1 else None,
            weight_rel=(w - mean_weight) if w is not None and w > 0 and mean_weight is not None else None,
            class_rise=(1. if change > 0 else 0.) if change is not None else None)
    return out


def contribution(values):
    total = 0.
    for name, coef in COEF.items():
        x = values.get(name)
        if x is not None:
            total += coef * (min(max(x, -1.), 2.) - MEAN[name] if name == 'barrier_rel'
                             else (min(max(x, -8.), 8.) - MEAN[name]) if name == 'weight_rel' else x - MEAN[name])
    return total


def adjust(rows, runners, scheduled_start, now=None):
    """Return adjusted V7 rows plus a private comparison; with no usable input, the original objects."""
    if not enabled():
        return rows, None
    start = clock(scheduled_start)
    now = now or datetime.now(timezone.utc)
    if not start or now >= start:
        return rows, None
    live = inputs(runners)
    before = [row['probability'] for row in rows]
    if not math.isclose(sum(before), 1, abs_tol=1e-6):
        return rows, None
    delta, used = [], {}
    for row in rows:
        key = str(row['number'])
        values = live.get(key) or {}
        native = (row.get('score_trace') or {}).get('v7_human_astra_native') or {}
        ours = contribution(values)
        # Supplant: take out V7's own barrier/class/weight families before adding the Candidate A terms.
        removed = sum(v for v in native.values() if finite(v))
        delta.append(ours - removed)
        used[key] = dict(inputs={k: v for k, v in values.items() if v is not None}, native_removed=round(removed, 6),
                         added=round(ours, 6))
    if not any(abs(d) > 1e-12 for d in delta):
        return rows, None
    centred = [d - sum(delta) / len(delta) for d in delta]
    after = bounded_normalise(before, centred)
    out = [dict(row, probability=p) for row, p in zip(rows, after)]
    return out, dict(revision=REVISION, status='APPLIED', return_basis='hypothetical gross; no commission',
                     coefficients={k: round(v, 6) for k, v in COEF.items()}, runners=used,
                     without={str(r['number']): p for r, p in zip(rows, before)},
                     with_factors={str(r['number']): p for r, p in zip(rows, after)})
