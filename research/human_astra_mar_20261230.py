"""Human Astra Stage 0/1: Form Ledger inventory and market-adjusted Form Momentum (MAR).

Pre-registration: research/PREREG_HUMAN_ASTRA_MAR_20261230.md (committed before outcomes were examined).
Aggregates only are written. No per-runner output, no provider calls, no production change.
"""
from collections import Counter, defaultdict, deque
import csv
from datetime import date
import gzip
import json
import math
import os
from pathlib import Path
import re
import sys
import unicodedata

import numpy as np
from scipy.optimize import minimize, minimize_scalar

PREREG = 'research/PREREG_HUMAN_ASTRA_MAR_20261230.md'
ARCHIVE = '389217b56db527668fbbbbd184e04106c2db5475'
YEARS = (2020, 2021, 2022, 2023)
SHRINK = 3.0
WINDOW_DAYS = 365
MAX_PRIOR = 6
REPS = 2000
MIN_TEST_RACES = 5000
MIN_CELL = 500
FEATURES = ('F1_won_res', 'F2_rank_res', 'F3_trend', 'F4_improved_losing', 'F5_faded_fav', 'F6_has_history')
INTERACTIONS = ('class_drop', 'first_up', 'field_12plus', 'roughie_10plus', 'sweet_4_10', 'distance_move_200')
KEEP = ('date', 'country', 'meeting', 'race', 'number', 'horse', 'horse_ref', 'field_size', 'scheduled_off_back',
        'finish_position', 'outcome_status', 'race_class', 'distance_m', 'class_change', 'prep_stage',
        'distance_change_m', 'scratched')


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (ValueError, TypeError):
        return None


def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', str(value or '')).casefold() if c.isalnum())


def winner(row):
    position = number(row.get('finish_position'))
    if position is not None and position > 0:
        return int(position == 1)
    return {'win_flag_only': 1, 'loss_flag_only': 0}.get(row.get('outcome_status'))


def identity(row):
    return row.get('horse_ref') or f"{row.get('country')}:{norm(row.get('horse'))}"


def category(text):
    text = text or ''
    if re.search(r'(?i)maiden|\bmdn\b', text):
        return 'maiden'
    if re.search(r'(?i)\bgroup\b|\bg[123]\b|listed|\blr\b', text):
        return 'listed_group'
    if re.search(r'(?i)benchmark|\bbm\s*\d+|\bbm\b', text):
        return 'benchmark'
    return 'class_other'


def read(root):
    """Stage 0 inventory plus races grouped by key. Sealed years are never read."""
    root = Path(root)
    inventory = {}
    races = defaultdict(list)
    for year in YEARS:
        path = root / f'{year}.csv.gz'
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('untrusted_archive_path')
        filled, rows_seen = Counter(), 0
        with gzip.open(path, 'rt', encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            columns = reader.fieldnames or []
            for row in reader:
                if date.fromisoformat(row['date']).year != year:
                    raise ValueError('row_outside_admitted_partition')
                if row.get('country') != 'AU' or row.get('scratched') == 'true':
                    continue
                rows_seen += 1
                for column in columns:
                    if row.get(column) not in (None, '', '[]', 'null'):
                        filled[column] += 1
                races[(row['date'], row['meeting'], row['race'])].append({k: row.get(k) for k in KEEP})
        inventory[year] = dict(rows=rows_seen, coverage={c: round(filled[c] / rows_seen, 4) if rows_seen else 0
                                                        for c in columns})
    return inventory, races


def prepare(races):
    """Price every complete field; mark target races; build lagged MAR features chronologically."""
    diagnostics = Counter()
    by_day = defaultdict(list)
    for key, rows in races.items():
        n = len(rows)
        back = [number(r.get('scheduled_off_back')) for r in rows]
        complete = (n >= 2 and all(number(r.get('field_size')) == n for r in rows)
                    and len({r.get('number') for r in rows}) == n)
        priced = complete and all(b is not None and b > 1 for b in back)
        if not priced:
            diagnostics['unpriced_or_incomplete_fields'] += 1
            continue
        raw = np.array([1 / b for b in back])
        q = raw / raw.sum()
        order = np.argsort(-q, kind='stable')
        rank = np.empty(n, dtype=int)
        rank[order] = np.arange(1, n + 1)
        outcomes = [winner(r) for r in rows]
        target = None not in outcomes and sum(outcomes) == 1
        if not target:
            diagnostics['unsettled_or_dead_heat_fields'] += 1
        by_day[key[0]].append(dict(key=key, rows=rows, back=back, q=q, rank=rank, y=outcomes, target=target))
    history = defaultdict(deque)
    prior_counts = defaultdict(Counter)
    for day in sorted(by_day):
        today = date.fromisoformat(day)
        for race in by_day[day]:
            feats, raws = [], []
            for row in race['rows']:
                past = [h for h in history[identity(row)] if (today - h['day']).days <= WINDOW_DAYS][-MAX_PRIOR:]
                feats.append(features(past))
                raws.append(raw_level(past))
                if race['target']:
                    n_prior = len(past)
                    prior_counts[today.year]['runners'] += 1
                    for floor in (1, 3, 6):
                        prior_counts[today.year][f'prior_{floor}plus'] += int(n_prior >= floor)
            race['F'] = np.array(feats)
            race['RAW'] = np.array(raws)[:, None]
        for race in by_day[day]:
            n = len(race['rows'])
            for i, row in enumerate(race['rows']):
                won = race['y'][i]
                finish = number(row.get('finish_position'))
                exact = finish is not None and finish > 0
                if won is None and not exact:
                    continue
                won = int(finish == 1) if exact else won
                history[identity(row)].append(dict(
                    day=today, won_res=won - race['q'][i], won=won, mrank=int(race['rank'][i]),
                    rank_res=((race['rank'][i] - finish) / (n - 1)) if exact else None,
                    finish=finish if exact else None, n=n))
                if len(history[identity(row)]) > 40:
                    history[identity(row)].popleft()
    return by_day, dict(diagnostics), {y: dict(c) for y, c in prior_counts.items()}


def features(past):
    if not past:
        return [0., 0., 0., 0., 0., 0.]
    n = len(past)
    exact = [h['rank_res'] for h in past if h['rank_res'] is not None]
    k = len(exact)
    f1 = sum(h['won_res'] for h in past) / (n + SHRINK)
    f2 = sum(exact) / (k + SHRINK)
    f3 = 0.
    if k >= 4:
        f3 = (np.mean(exact[-2:]) - np.mean(exact[:-2])) * k / (k + SHRINK)
    last = past[-1]
    f4 = float(last['won'] == 0 and last['rank_res'] is not None and last['rank_res'] >= .25)
    f5 = float(last['mrank'] == 1 and last['finish'] is not None and last['finish'] >= 4)
    return [f1, f2, f3, f4, f5, 1.]


def raw_level(past):
    exact = [h for h in past if h['finish'] is not None and h['n'] > 1]
    k = len(exact)
    if not k:
        return 0.
    return (sum(1 - (h['finish'] - 1) / (h['n'] - 1) for h in exact) - .5 * k) / (k + SHRINK)


def interaction(race, i, name, f2):
    row = race['rows'][i]
    n, back = len(race['rows']), race['back'][i]
    flag = {
        'class_drop': (number(row.get('class_change')) or 0) < 0,
        'first_up': row.get('prep_stage') == '1',
        'field_12plus': n >= 12,
        'roughie_10plus': back >= 10,
        'sweet_4_10': 4 <= back < 10,
        'distance_move_200': abs(number(row.get('distance_change_m')) or 0) >= 200,
    }[name]
    return f2 * float(flag)


def stack(by_day, years):
    races = [r for day in sorted(by_day) if int(day[:4]) in years for r in by_day[day] if r['target']]
    if not races:
        return None
    size = [len(r['rows']) for r in races]
    starts = np.r_[0, np.cumsum(size)[:-1]]
    game = np.repeat(np.arange(len(races)), size)
    days = np.array([r['key'][0] for r in races])
    _, day_id = np.unique(days, return_inverse=True)
    inter = np.array([[interaction(r, i, name, r['F'][i][1]) for name in INTERACTIONS]
                      for r in races for i in range(len(r['rows']))])
    return dict(races=races, starts=starts, game=game, race_day=day_id, n_days=day_id.max() + 1,
                x=np.log(np.concatenate([r['q'] for r in races])), y=np.concatenate([r['y'] for r in races]),
                F=np.vstack([r['F'] for r in races]), RAW=np.vstack([r['RAW'] for r in races]), I=inter,
                back=np.concatenate([r['back'] for r in races]),
                cat=np.array([category(r['rows'][0].get('race_class')) for r in races]),
                field=np.array([len(r['rows']) for r in races]),
                dist=np.array([number(r['rows'][0].get('distance_m')) or np.nan for r in races]),
                fav=np.array([min(r['back']) for r in races]))


def matrix(data, spec):
    parts = [data['x'][:, None]]
    if 'MAR' in spec:
        parts.append(data['F'])
    if 'RAW' in spec:
        parts.append(data['RAW'])
    for name in spec:
        if name in INTERACTIONS:
            parts.append(data['I'][:, [INTERACTIONS.index(name)]])
    return np.column_stack(parts)


def softmax(scores, data):
    starts, game = data['starts'], data['game']
    e = np.exp(scores - np.maximum.reduceat(scores, starts)[game])
    return e / np.add.reduceat(e, starts)[game]


def fit(data, spec):
    X = matrix(data, spec)
    start = np.r_[1., np.zeros(X.shape[1] - 1)]

    def loss(b):
        p = softmax(X @ b, data)
        value = -np.sum(np.log(p[data['y'] == 1])) + .5 * b[1:] @ b[1:]
        grad = (p - data['y']) @ X
        grad[1:] += b[1:]
        return value, grad

    res = minimize(loss, start, jac=True, method='L-BFGS-B',
                   bounds=[(.05, 5)] + [(-10, 10)] * (len(start) - 1), options={'maxiter': 300, 'ftol': 1e-12})
    if not res.success:
        raise ValueError(f'fit_did_not_converge:{spec}')
    return res.x


def predict(data, spec, b):
    return softmax(matrix(data, spec) @ b, data)


def race_loss(data, p):
    return -np.log(p[data['y'] == 1])


def boot(delta, data):
    """Day-block bootstrap of mean per-race delta."""
    day = data['race_day']
    sums = np.bincount(day, weights=delta, minlength=data['n_days'])
    counts = np.bincount(day, minlength=data['n_days'])
    rng = np.random.default_rng(20261230)
    draws = rng.multinomial(data['n_days'], np.full(data['n_days'], 1 / data['n_days']), size=REPS)
    means = (draws @ sums) / (draws @ counts)
    return float(delta.mean()), float(np.quantile(means, .025)), float(np.quantile(means, .975))


def brier(data, p):
    return float(np.mean(np.add.reduceat((p - data['y']) ** 2, data['starts'])))


def calibration_slope(data, p):
    logp = np.log(p)
    res = minimize_scalar(lambda c: -np.sum(np.log(softmax(c * logp, data)[data['y'] == 1])),
                          bounds=(.2, 3), method='bounded')
    return float(res.x)


def bands(data, p, q):
    out = {}
    for name, lo, hi in (('<4', 0, 4), ('4–<10', 4, 10), ('10+', 10, 1e9)):
        m = (data['back'] >= lo) & (data['back'] < hi)
        out[name] = dict(runners=int(m.sum()), winners=int(data['y'][m].sum()),
                         ae_model=round(float(data['y'][m].sum() / p[m].sum()), 4),
                         ae_market=round(float(data['y'][m].sum() / q[m].sum()), 4))
    return out


def roi(data, p, q):
    m = p / q >= 1.2
    bets = int(m.sum())
    if not bets:
        return dict(bets=0)
    won = data['y'][m] == 1
    gross = float(np.sum(data['back'][m][won]) - bets)
    net = float(np.sum((data['back'][m][won] - 1) * .95 + 1) - bets)
    return dict(bets=bets, winners=int(won.sum()), gross_roi_pct=round(100 * gross / bets, 2),
                net_5pct_roi_pct=round(100 * net / bets, 2))


def evaluate(train, test, spec, base_spec=('market',)):
    b, b0 = fit(train, spec), fit(train, base_spec)
    p, p0 = predict(test, spec, b), predict(test, base_spec, b0)
    delta = race_loss(test, p) - race_loss(test, p0)
    mean, lo, hi = boot(delta, test)
    return dict(spec='+'.join(spec), base='+'.join(base_spec), races=len(test['starts']), days=int(test['n_days']),
                coef=[round(float(v), 5) for v in b], delta_ll=round(mean, 6), ci95=[round(lo, 6), round(hi, 6)],
                brier_model=round(brier(test, p), 6), brier_base=round(brier(test, p0), 6),
                calibration_slope=round(calibration_slope(test, p), 4)), p, p0, delta


def passes(item):
    return item['races'] >= MIN_TEST_RACES and item['delta_ll'] < 0 and item['ci95'][1] < 0


def run(root):
    inventory, races = read(root)
    by_day, diagnostics, priors = prepare(races)
    d21, d22, d2122, d23 = stack(by_day, {2021}), stack(by_day, {2022}), stack(by_day, {2021, 2022}), stack(by_day, {2023})
    report = dict(prereg=PREREG, archive=ARCHIVE, inventory=inventory, diagnostics=diagnostics, prior_coverage=priors)
    q = lambda d: softmax(d['x'], d)  # noqa: E731
    primary, oof = {}, {}
    for fold, (train, test) in {'A_2021_to_2022': (d21, d22), 'B_2022_to_2021': (d22, d21)}.items():
        item, p, p0, delta = evaluate(train, test, ('market', 'MAR'))
        item['bands'] = bands(test, p, q(test))
        item['roi_value_1_2'] = roi(test, p, q(test))
        item['vs_raw'] = evaluate(train, test, ('market', 'MAR'), ('market', 'RAW'))[0]
        item['raw_plus_mar_vs_raw'] = evaluate(train, test, ('market', 'RAW', 'MAR'), ('market', 'RAW'))[0]
        item['raw_vs_market'] = evaluate(train, test, ('market', 'RAW'))[0]
        primary[fold] = item
        oof[fold] = (test, delta)
    report['primary'] = primary
    report['go'] = all(passes(v) for v in primary.values())
    inter = {}
    for name in INTERACTIONS:
        inter[name] = {fold: evaluate(train, test, ('market', 'MAR', name), ('market', 'MAR'))[0]
                       for fold, (train, test) in {'A_2021_to_2022': (d21, d22), 'B_2022_to_2021': (d22, d21)}.items()}
        inter[name]['go'] = all(passes(v) for k, v in inter[name].items() if k != 'go')
    report['interactions'] = inter
    exposed, p, p0, _ = evaluate(d2122, d23, ('market', 'MAR'))
    exposed['bands'] = bands(d23, p, q(d23))
    exposed['roi_value_1_2'] = roi(d23, p, q(d23))
    report['exposed_2023'] = exposed
    cats = defaultdict(list)
    for test, delta in oof.values():
        size = np.bincount(test['game'])
        race_delta = delta
        for label, values in (('category', test['cat']),
                              ('field', np.where(test['field'] >= 12, '12+', np.where(test['field'] >= 8, '8–11', '4–7'))),
                              ('distance', np.select([test['dist'] <= 1200, test['dist'] <= 1600, test['dist'] <= 2000],
                                                     ['≤1200', '1201–1600', '1601–2000'], '2000+')),
                              ('favourite', np.select([test['fav'] < 2.5, test['fav'] < 4], ['<2.5', '2.5–4'], '4+'))):
            for value in np.unique(values):
                m = values == value
                cats[(label, str(value))].append((race_delta[m], test, m))
        del size
    cells = {}
    for (label, value), parts in sorted(cats.items()):
        delta = np.concatenate([d for d, _, _ in parts])
        if len(delta) >= MIN_CELL:
            cells[f'{label}:{value}'] = dict(races=int(len(delta)), delta_ll=round(float(delta.mean()), 6),
                                             se=round(float(delta.std(ddof=1) / math.sqrt(len(delta))), 6))
    report['categories_out_of_fold'] = cells
    return report


def render(r):
    lines = ['## Human Astra Stage 0/1 — market-adjusted Form Momentum (MAR)', '',
             f"Prereg `{r['prereg']}` · ledger `{r['archive'][:10]}` · aggregates only · 2023 exposed · sealed untouched", '']
    lines.append('**Verdict: ' + ('GO' if r['go'] else 'NO_GO') + '** (both folds Δlog-loss < 0, 97.5% upper < 0, ≥5,000 races)')
    lines.append('')
    lines.append('| Fold | Races | ΔLL M1−M0 (95% CI) | M1 vs RAW | RAW+MAR vs RAW | RAW vs market | Calib slope | Value≥1.2 gross / net ROI |')
    lines.append('|---|---:|---|---|---|---|---:|---|')
    for fold, v in r['primary'].items():
        roi_ = v['roi_value_1_2']
        lines.append(f"| {fold} | {v['races']:,} | {v['delta_ll']:+.5f} ({v['ci95'][0]:+.5f}, {v['ci95'][1]:+.5f}) | "
                     f"{v['vs_raw']['delta_ll']:+.5f} | {v['raw_plus_mar_vs_raw']['delta_ll']:+.5f} | "
                     f"{v['raw_vs_market']['delta_ll']:+.5f} | {v['calibration_slope']} | "
                     f"{roi_.get('gross_roi_pct', '—')}% / {roi_.get('net_5pct_roi_pct', '—')}% ({roi_.get('bets', 0):,} bets) |")
    e = r['exposed_2023']
    lines += ['', f"2023 exposed (fit 2021–22): {e['races']:,} races, ΔLL {e['delta_ll']:+.5f} "
                  f"({e['ci95'][0]:+.5f}, {e['ci95'][1]:+.5f}); coef {e['coef']}", '',
              '**Interactions (vs M1, same gate):** ' + ', '.join(
                  f"{k} {'GO' if v['go'] else 'no'} ({v['A_2021_to_2022']['delta_ll']:+.5f}/{v['B_2022_to_2021']['delta_ll']:+.5f})"
                  for k, v in r['interactions'].items()), '',
              '**Categories (out-of-fold ΔLL, ±SE, ≥500 races):** ' + '; '.join(
                  f"{k} {v['delta_ll']:+.5f}±{v['se']:.5f} (n={v['races']:,})" for k, v in r['categories_out_of_fold'].items()), '',
              '**Prior coverage:** ' + '; '.join(
                  f"{y}: {c.get('runners', 0):,} runners, {100 * c.get('prior_3plus', 0) / max(1, c.get('runners', 1)):.0f}% with 3+ prior"
                  for y, c in sorted(r['prior_coverage'].items())), '',
              f"Diagnostics: {r['diagnostics']}"]
    return '\n'.join(lines) + '\n'


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Run only inside the authorised hosted workflow')
    report = run(sys.argv[1])
    text = render(report)
    Path(os.environ['MONTY_SUMMARY_FILE']).write_text(text)
    Path(os.environ['MONTY_REPORT_JSON']).write_text(json.dumps(report, sort_keys=True, default=str, indent=1))
    print(text)


if __name__ == '__main__':
    main()
