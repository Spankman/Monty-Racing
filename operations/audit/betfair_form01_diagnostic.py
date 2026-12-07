"""Single retrospective 2024 replay of Work's frozen FORM-01 candidate."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from betfair_form01 import day_interval, field, histories, loss, predict, setup


def compare(test, features, frozen):
    d, ix, size, win, market = test
    x = features[frozen['columns']].to_numpy(float)
    missing = ~np.isfinite(x)
    data = np.column_stack((np.where(missing, frozen['median'], x), missing.astype(float)))
    z = (data - frozen['mean']) / frozen['scale']
    base_logit = frozen['alpha'] * market
    blank = np.zeros((len(x), 1))
    base = predict(base_logit, blank, np.zeros(1), ix, size)
    challenger = predict(base_logit, z, np.asarray(frozen['coefficients']) * frozen['blend_weight'], ix, size)
    market_loss, model_loss = loss(base, win, ix), loss(challenger, win, ix)
    delta = model_loss - market_loss
    days = d.date.to_numpy()[ix]
    return dict(status='RETROSPECTIVE_DIAGNOSTIC_ONLY', races=len(ix), runners=len(x),
                days=len(set(days)), recalibrated_bsp_log_loss=float(market_loss.mean()),
                frozen_candidate_log_loss=float(model_loss.mean()), delta=float(delta.mean()),
                delta_95pct_day=day_interval(delta, days))


def run(db, development):
    d, _ = field(db, end_date='2025-01-01')
    earlier = d.date.lt('2024-01-01')
    roster = d.loc[earlier, ['date', 'race', 'horse', 'tab']]
    fingerprint = hashlib.sha256(pd.util.hash_pandas_object(roster, index=False).to_numpy().tobytes()).hexdigest()
    if fingerprint != development['development_roster_sha256']:
        raise ValueError('Development roster differs from frozen handoff')
    later = d.date.ge('2024-01-01')
    if not later.any():
        raise ValueError('Approved archive contains no eligible 2024 races')
    features, _ = histories(d)
    frozen = development['frozen']['primary_blend']
    if frozen['mode'] != 'form_and_blend' or frozen['alpha'] != development['alpha']:
        raise ValueError('Unexpected frozen primary model')
    return compare(setup(d, later), features.loc[later], frozen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('db', type=Path)
    parser.add_argument('frozen_development_json', type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.db, json.loads(args.frozen_development_json.read_text())),
                     indent=2, allow_nan=False))
