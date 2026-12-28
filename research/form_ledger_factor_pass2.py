"""Preregistered Form Ledger factor pass 2. Historical AU only."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
import json
import math
import os
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

PREREG = 'https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-8140981990'
ARCHIVE = '389217b56db527668fbbbbd184e04106c2db5475'
PATH = 'ledger/reports/form-ledger-factor-pass2'
YEARS = (2020, 2021, 2022, 2023)
GROUPS = (('first', 'second', 'third'), ('down', 'up'), ('drop', 'rise'))
REFERENCES = ('fit', 'small', 'same')
NAMES = ('prep', 'distance', 'class')
BANDS = ('<4', '4–<6', '6–<8', '8–<10', '10–<20', '20+')
REPS = 2000
ANALYSIS_FIELDS = ('number', 'field_size', 'scheduled_off_back', 'finish_position',
                   'outcome_status', 'sp', 'last5_positions', 'days_since_last', 'prep_stage',
                   'distance_change_m', 'class_change')


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (ValueError, TypeError):
        return None


def factors(row):
    """An empty prep stage is informative only when three gaps are observable."""
    positions = json.loads(row.get('last5_positions') or '[]')
    stage = {'1': 'first', '2': 'second', '3': 'third'}.get(row.get('prep_stage'))
    if stage is None and len(positions) >= 3 and row.get('days_since_last'):
        stage = 'fit'
    change = number(row.get('distance_change_m'))
    distance = None if change is None else 'down' if change <= -200 else 'up' if change >= 200 else 'small'
    change = number(row.get('class_change'))
    benchmark = None if change is None else 'drop' if change < 0 else 'rise' if change > 0 else 'same'
    poor = len(positions) == 5 and all(type(x) is int and x > 4 for x in positions)
    return stage, distance, benchmark, poor


def winner(row):
    position = number(row.get('finish_position'))
    flag = row.get('outcome_status')
    if position is not None and position > 0:
        return int(position == 1)
    return {'win_flag_only': 1, 'loss_flag_only': 0}.get(flag)


def read(root, years):
    games = defaultdict(list)
    diagnostics = Counter()
    for year in years:
        if year not in YEARS:
            raise ValueError('year_outside_preregistration')
        path = root / f'{year}.csv.gz'
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('untrusted_archive_path')
        with gzip.open(path, 'rt', encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream):
                day = date.fromisoformat(row['date'])
                if day.year != year:
                    raise ValueError('row_outside_admitted_partition')
                expected = 'history_validation' if year == 2023 else 'history_dev'
                if row['period'] != expected:
                    raise ValueError('row_period_conflict')
                if row['country'] != 'AU':
                    continue
                if row.get('scratched') == 'true':
                    diagnostics['scratchings'] += 1
                    continue
                games[(day.isoformat(), row['meeting'], row['race'])].append(
                    {field: row.get(field) for field in ANALYSIS_FIELDS})
    fields = []
    for key, rows in sorted(games.items()):
        back = [number(row.get('scheduled_off_back')) for row in rows]
        outcomes = [winner(row) for row in rows]
        n = len(rows)
        if (n < 2 or any(number(row.get('field_size')) != n for row in rows)
                or len({row['number'] for row in rows}) != n):
            diagnostics['incomplete_fields'] += 1
        elif any(price is None or price <= 1 for price in back):
            diagnostics['missing_price_fields'] += 1
        elif None in outcomes or sum(outcomes) != 1:
            diagnostics['unsettled_or_dead_heat_fields'] += 1
        else:
            fields.append((key, rows, back, outcomes))
    if not fields:
        raise ValueError('no_complete_races')
    return fields, dict(diagnostics)


def arrays(fields):
    size = [len(rows) for _, rows, _, _ in fields]
    starts = np.r_[0, np.cumsum(size)[:-1]]
    game = np.repeat(np.arange(len(fields)), size)
    days = np.array([key[0] for key, *_ in fields])
    overall_days, day_id = np.unique(days, return_inverse=True)
    data = [row for _, rows, _, _ in fields for row in rows]
    names = list(zip(*(factors(row) for row in data)))
    raw = np.concatenate([1 / np.array(back) for _, _, back, _ in fields])
    base = raw / np.add.reduceat(raw, starts)[game]
    y = np.concatenate([outcome for *_, outcome in fields])
    sp = np.array([number(row.get('sp')) or np.nan for row in data])
    exact = np.array([number(row.get('finish_position')) or np.nan for row in data])
    return dict(game=game, starts=starts, days=overall_days, day=day_id[game], race_day=day_id,
                x=np.log(base), y=y, sp=sp, exact=exact, bands=np.digitize(1 / raw, [4, 6, 8, 10, 20]),
                tags=[np.array(col, dtype=object) for col in names[:3]], poor=np.array(names[3], dtype=bool))


def design(data, factor):
    if factor is None:
        return data['x'][:, None]
    tags = data['tags'][factor]
    return np.column_stack([data['x']] + [tags == value for value in GROUPS[factor]])


def probabilities(scores, data):
    starts, game = data['starts'], data['game']
    exp = np.exp(scores - np.maximum.reduceat(scores, starts)[game])
    return exp / np.add.reduceat(exp, starts)[game]


def fit(data, factor):
    matrix = design(data, factor)
    initial = np.r_[1., np.zeros(matrix.shape[1] - 1)]

    def loss(coef):
        p = probabilities(matrix @ coef, data)
        value = -np.sum(np.log(p[data['y'] == 1])) + .5 * (coef[1:] @ coef[1:])
        gradient = (p - data['y']) @ matrix
        gradient[1:] += coef[1:]
        return value, gradient

    result = minimize(loss, initial, jac=True, method='L-BFGS-B',
                      bounds=[(.05, 5)] + [(-5, 5)] * (len(initial) - 1),
                      options={'ftol': 1e-12, 'gtol': 1e-5, 'maxiter': 150})
    if not result.success:
        raise ValueError('factor_fit_did_not_converge')
    return result.x.tolist()


def bootstrap(count):
    return np.random.default_rng(26027).multinomial(count, np.full(count, 1 / count), size=REPS)


def interval(values, confidence=.95):
    values = np.asarray(values)
    values = values[np.isfinite(values)]
    if len(values) < .95 * REPS:
        return None
    alpha = (1 - confidence) / 2
    return np.quantile(values, [alpha, 1 - alpha]).tolist()


def ratio(values, denominators):
    return np.divide(values, denominators, out=np.full_like(values, np.nan, dtype=float),
                     where=denominators != 0)


def totals(data, mask, values):
    day = data['day'][mask]
    return np.bincount(day, weights=values[mask], minlength=len(data['days']))


def subgroup(data, mask, p, weights):
    band_days = int(np.unique(data['day'][mask]).size)
    result = dict(runners=int(mask.sum()), days=band_days)
    if not result['runners']:
        return result
    win = data['y']
    known_top = np.isfinite(data['exact']) & (data['exact'] > 0)
    known_sp = np.isfinite(data['sp']) & (data['sp'] > 1)
    returns = np.where(win, (data['sp'] - 1) * .95, -1)
    gross = np.where(win, data['sp'] - 1, -1)
    result.update(winners=int(win[mask].sum()), expected_wins=float(p[mask].sum()))
    for key, eligible, values in [
        ('win', mask, win), ('top3', mask & known_top, data['exact'] <= 3),
        ('sp_net_roi', mask & known_sp, returns), ('sp_gross_roi', mask & known_sp, gross),
        ('win_residual', mask, win - p),
    ]:
        den = totals(data, eligible, np.ones_like(win))
        num = totals(data, eligible, values)
        result[key] = dict(value=float(num.sum() / den.sum()) if den.sum() else None,
                           n=int(den.sum()), ci95=None)
        if den.sum() >= 50 and np.count_nonzero(den) >= 20:
            result[key]['ci95'] = interval(ratio(weights @ num, weights @ den))
    return result


def contrast(data, first, second, eligible, values, weights):
    effects = []
    for mask in (first & eligible, second & eligible):
        n = totals(data, mask, np.ones_like(data['y']))
        if n.sum() < 500 or np.count_nonzero(n) < 60:
            return None
        v = totals(data, mask, values)
        effects.append((v.sum() / n.sum(), ratio(weights @ v, weights @ n)))
    return dict(delta=float(effects[0][0] - effects[1][0]),
                ci98_33=interval(effects[0][1] - effects[1][1], 1 - .05 / 3))


def report_split(data, coefficients):
    p = probabilities(design(data, None) @ coefficients[0], data)
    weights = bootstrap(len(data['days']))
    out = dict(races=len(data['starts']), days=len(data['days']), runners=len(p), factors={})
    base_loss = -np.log(p[data['y'] == 1])
    base_brier = np.add.reduceat((p - data['y']) ** 2, data['starts'])
    for i, name in enumerate(NAMES):
        tags = data['tags'][i]
        q = probabilities(design(data, i) @ coefficients[i + 1], data)
        delta = -np.log(q[data['y'] == 1]) - base_loss
        # The winning rows are in original race order, one row per race.
        day = data['race_day']
        numerator = np.bincount(day, weights=delta)
        denominator = np.bincount(day)
        exposure = np.isin(tags, GROUPS[i])
        stats = dict(baseline_logloss=float(base_loss.mean()), delta_logloss=float(delta.mean()),
                     delta_brier=float((np.add.reduceat((q - data['y']) ** 2, data['starts']) - base_brier).mean()),
                     ci98_33=interval(ratio(weights @ numerator, weights @ denominator), 1 - .05 / 3),
                     known_runners=int(sum(tag is not None for tag in tags)), exposed_runners=int(exposure.sum()),
                     exposed_days=int(np.unique(data['day'][exposure]).size), breakdown={})
        for tag in (REFERENCES[i], *GROUPS[i]):
            mask = tags == tag
            stats['breakdown'][tag] = {'all': subgroup(data, mask, p, weights)}
            for band, label in enumerate(BANDS):
                stats['breakdown'][tag][label] = subgroup(data, mask & (data['bands'] == band), p, weights)
        out['factors'][name] = stats
    poor = data['poor']
    fit_mask = (data['tags'][0] == 'fit') & poor
    out['exemptions'] = {}
    for stage in GROUPS[0]:
        stage_mask = (data['tags'][0] == stage) & poor
        known_sp = np.isfinite(data['sp']) & (data['sp'] > 1)
        net = np.where(data['y'], (data['sp'] - 1) * .95, -1)
        out['exemptions'][stage] = dict(stage=subgroup(data, stage_mask, p, weights),
                                      fit=subgroup(data, fit_mask, p, weights),
                                      win_residual=contrast(data, stage_mask, fit_mask, np.ones_like(p, dtype=bool),
                                                            data['y'] - p, weights),
                                      sp_net_roi=contrast(data, stage_mask, fit_mask, known_sp, net, weights))
    return out


def qualifies(item):
    return bool(item['exposed_runners'] >= 500 and item['exposed_days'] >= 60)


def decision(dev, validation):
    verdicts = {}
    for name in NAMES:
        source, test = dev['factors'][name], validation['factors'][name]
        ci = test['ci98_33']
        verdicts[name] = ('insufficient coverage' if not qualifies(source) or not qualifies(test) else
                          'improved' if ci and ci[1] < 0 else 'no demonstrated improvement')
    stages = {}
    for stage, comparison in validation['exemptions'].items():
        dev_stage = dev['exemptions'][stage]
        residual, roi = comparison['win_residual'], comparison['sp_net_roi']
        residual_ci = residual and residual['ci98_33']
        roi_ci = roi and roi['ci98_33']
        stage_verdict = 'retain provisionally (inconclusive)'
        if dev_stage['win_residual'] and dev_stage['sp_net_roi'] and residual_ci and roi_ci:
            if residual_ci[1] < 0 and roi_ci[1] < 0:
                stage_verdict = 'propose tightening this stage'
            elif residual_ci[0] > 0 and roi_ci[1] >= 0:
                stage_verdict = 'retain (positive validation)'
        stages[stage] = stage_verdict
    tighten = sum(v.startswith('propose') for v in stages.values())
    return dict(factors=verdicts, stages=stages,
                exemptions='propose removing all exemptions' if tighten == 3 else
                'propose tightening flagged stages only' if tighten else 'retain existing exemptions')


def render(report):
    dev, val = report['development'], report['validation']
    out = ['# Form Ledger factor pass 2', '', f'Preregistration {PREREG}', '',
           f"2020–22 fit: {dev['races']:,} races. 2023 validation: {val['races']:,} races / {val['runners']:,} runners.",
           '', '| Factor | 2023 exposed runners | Δ log loss | 98.33% CI | Verdict |',
           '|---|---:|---:|---|---|']
    for name, stats in val['factors'].items():
        ci = stats['ci98_33']
        ci_text = f'[{ci[0]:+.5f}, {ci[1]:+.5f}]' if ci else 'unavailable'
        out.append(f"| {name} | {stats['exposed_runners']:,} | {stats['delta_logloss']:+.5f} | {ci_text} | {report['decision']['factors'][name]} |")
    out += ['', f"Exemption verdict: **{report['decision']['exemptions']}**.", '',
            '| Stage | Poor-form runners / fit controls | Residual and net SP ROI contrast (98.33% CI) | Verdict |',
            '|---|---:|---|---|']
    for name, info in val['exemptions'].items():
        parts = []
        for metric in ('win_residual', 'sp_net_roi'):
            contrast_info = info[metric]
            ci = contrast_info and contrast_info['ci98_33']
            parts.append(f"{contrast_info['delta']:+.2%} [{ci[0]:+.2%}, {ci[1]:+.2%}]" if ci else 'insufficient')
        out.append(f"| {name} | {info['stage']['runners']:,} / {info['fit']['runners']:,} | {' / '.join(parts)} | {report['decision']['stages'][name]} |")
    out += ['', 'The benchmark uses archived scheduled-off Betfair prices. SP returns are hypothetical.',
            'Top-three rates are conditional on a known exact finishing position. This is retrospective evidence.',
            'Detailed observed rates, SP ROI, per-band samples, and uncertainty are in the private JSON report.']
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Retained rows can be opened only in the private Actions job')
    from operations.private_delivery import Sink
    sink = Sink()
    if sink.read(PATH + '/freeze.json') is not None:
        raise SystemExit('Pass 2 already frozen. Never reopen 2023 without a new approval.')
    source, dev_exclusions = read(args.root, (2020, 2021, 2022))
    development = arrays(source)
    del source
    coefficients = [fit(development, factor) for factor in (None, 0, 1, 2)]
    dev = report_split(development, coefficients)
    del development
    freeze = dict(preregistration=PREREG, archive=ARCHIVE, commit=os.environ.get('GITHUB_SHA'),
                  coefficients=coefficients)
    path = PATH + '/freeze.json'
    sink.commit({path: json.dumps(freeze, indent=2).encode()}, create_only=(path,),
                message='Freeze Form Ledger factor pass 2 before validation [skip ci]')
    sample, val_exclusions = read(args.root, (2023,))
    validation = report_split(arrays(sample), coefficients)
    results = dict(**freeze, development=dev, validation=validation,
                   exclusions=dict(development=dev_exclusions, validation=val_exclusions),
                   decision=decision(dev, validation))
    summary = render(results)
    files = {PATH + '/report.json': json.dumps(results, indent=2, allow_nan=False).encode(),
             PATH + '/report.md': summary.encode()}
    sink.commit(files, create_only=tuple(files), message='Private Form Ledger factor pass 2 results [skip ci]')
    notice = os.environ.get('MONTY_SUMMARY_FILE')
    if notice:
        Path(notice).write_text(summary)
    print(summary)


if __name__ == '__main__':
    main()
