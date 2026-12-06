"""Offline V6 versus market validation on an owner-private runner matrix."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar


def races(ids):
    return [np.flatnonzero(ids == key) for key in np.unique(ids)]


def normalize(logits, groups):
    result = np.empty_like(logits, dtype=float)
    for idx in groups:
        weights = np.exp(logits[idx] - max(logits[idx]))
        result[idx] = weights / weights.sum()
    return result


def frozen(model, matrix, prices, groups):
    base = normalize(-np.log(prices), groups)
    names = model['input_feature_names']
    numeric = model['numeric_feature_names']
    active = numeric[:len(numeric) // 2]
    assert matrix.ndim == 2 and matrix.shape == (len(prices), len(names))
    finite = np.isfinite(matrix)
    filled = np.where(finite, matrix, model['imputation_medians'])
    idx = [names.index(name) for name in active]
    values = np.column_stack((filled[:, idx], ~finite[:, idx]))
    standardized = (values - model['mean']) / model['scale']
    selected = model['models'][model['selected']]
    assert selected['kind'] == 'linear'
    columns = [i for i, name in enumerate(numeric) if name != 'log_market_probability']
    return base, normalize(np.log(base) + standardized[:, columns] @ selected['weights'], groups)


def paired_intervals(delta, days, repeats=10000, seed=24026):
    rng = np.random.default_rng(seed)

    def sample(total, size):
        estimates = np.empty(repeats)
        for i in range(repeats):
            idx = rng.integers(0, len(total), len(total))
            estimates[i] = total[idx].sum() / size[idx].sum()
        return np.quantile(estimates, [.025, .975]).tolist()

    day_groups = races(days)
    return dict(mean=float(np.mean(delta)), races=len(delta), days=len(day_groups),
                race_ci=sample(delta, np.ones(len(delta))),
                day_ci=sample(np.array([delta[idx].sum() for idx in day_groups]),
                              np.array([len(idx) for idx in day_groups])) if len(day_groups) > 1 else None)


def replay(model, earlier, later, repeats=10000):
    def prepare(data):
        group = races(data['race'])
        y, odds, day = data['y'], data['odds'], data['day']
        if (not np.isfinite(odds).all() or not (odds > 1).all()
                or not np.isin(y, [0, 1]).all()
                or any(y[idx].sum() != 1 or len(set(day[idx])) != 1 or len(idx) < 2
                       for idx in group)):
            raise ValueError('Invalid market, labels or race/date identity')
        return group, y, odds, day

    tg, ty, to, td = prepare(earlier)
    vg, vy, vo, vd = prepare(later)
    if max(td) >= min(vd):
        raise ValueError('Calibration must precede every evaluation day')
    optimum = minimize_scalar(
        lambda k: -np.log(normalize(-k * np.log(to), tg)[ty == 1]).mean(),
        bounds=(.25, 4), method='bounded')
    if not optimum.success:
        raise ValueError('Market recalibration failed')
    market, v6 = frozen(model, later['X'], vo, vg)
    adjusted = normalize(-optimum.x * np.log(vo), vg)
    winners = np.array([idx[vy[idx] == 1][0] for idx in vg])

    def metrics(prob):
        top = np.array([idx[np.argmax(prob[idx])] for idx in vg])
        won = vy[top] == 1
        return dict(log_loss=float(-np.log(prob[winners]).mean()),
                    strike=float(won.mean()),
                    quote_proxy_roi=float(np.mean(np.where(won, .95 * (vo[top] - 1), -1))))

    roughie = vo >= 10
    delta = (v6 - market)[roughie] * 100
    return dict(market=metrics(market), v6=metrics(v6), recalibrated_market=metrics(adjusted),
                exponent=float(optimum.x),
                v6_minus_market=paired_intervals(np.log(market[winners] / v6[winners]), vd[winners], repeats),
                v6_minus_recalibrated=paired_intervals(np.log(adjusted[winners] / v6[winners]), vd[winners], repeats),
                roughie_count=len(delta),
                roughie_delta_pp_quantiles=np.quantile(delta, [0, .05, .5, .95, 1]).tolist() if len(delta) else [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen_model', type=Path)
    parser.add_argument('--earlier', type=Path)
    parser.add_argument('--later', type=Path)
    args = parser.parse_args()
    model = json.loads(args.frozen_model.read_text())
    weights = dict(zip(model['linear_feature_names'], model['models'][model['selected']]['weights'], strict=True))
    if bool(args.earlier) != bool(args.later):
        parser.error('Provide both earlier and later arrays')
    if args.earlier:
        with np.load(args.earlier, allow_pickle=False) as earlier, np.load(args.later, allow_pickle=False) as later:
            result = replay(model, earlier, later)
    else:
        result = dict(source='stored_aggregates', market=model['validation']['market'],
                      v6=model['validation'][model['selected']],
                      largest_standardized_weight=max(weights.items(), key=lambda item: abs(item[1])),
                      residual_features=[name for name in weights if 'residual' in name and not name.endswith('_missing')])
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
