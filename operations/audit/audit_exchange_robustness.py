"""Secondary robustness checks on the already-exposed historical replay."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from historical_predictive_replay import history, load, metrics, predict, profit, race_indices, ranks, ret, train


def roi_interval(d, chosen):
    if not len(chosen):
        return None
    one = d.iloc[chosen][["day", "quote", "win"]].copy()
    one["profit"] = profit(one.quote.to_numpy(), one.win.to_numpy().astype(bool))
    weeks = one.groupby(one.day // 7).profit.agg(["sum", "count"]).to_numpy()
    draws = np.random.default_rng(20261201).integers(len(weeks), size=(10000, len(weeks)))
    values = weeks[draws].sum(axis=1)
    return np.quantile(values[:, 0] / values[:, 1], [.025, .975]).tolist()


def run(db):
    d, _ = load(db)
    d["book"] = d.inv.groupby(d.race).transform("sum")
    h, _ = history(d)
    output = {}
    for year in (2024, 2025, 2026):
        cut = str(year) + "-01-01"
        earlier, current = d.date.lt(cut), d.date.str.startswith(str(year))
        source = d.loc[earlier]
        target = d.loc[current].copy()
        observed = h.loc[earlier]
        mu = observed.mean()
        sd = observed.std().replace(0, 1)
        def standardized(mask):
            data = h.loc[mask]
            return np.column_stack((((data - mu) / sd).fillna(0).clip(-12, 12), data.isna()))
        x = standardized(earlier)
        start, size = race_indices(source)
        coef = train(x, source.win.to_numpy(), np.log(source.market.to_numpy()), start, size)
        start, size = race_indices(target)
        p = predict(np.log(target.market.to_numpy()), standardized(current), coef, start, size)
        output[str(year)] = {
            "train_races": source.race.nunique(), "test_races": target.race.nunique(),
            "book_below_one_races": target.loc[target.book.lt(1), "race"].nunique(),
        }
        for tag, value in (("market", target.market.to_numpy()), ("all_form_expanding", p)):
            tests, _ = metrics(target, value, start, size)
            quote = target.quote.to_numpy()
            ev = value * (1 + .95 * (quote - 1)) - 1
            eligible = (quote >= 10) & (ev > 0)
            chosen = ranks(ev, start, size, eligible)
            restricted = ranks(ev, start, size, eligible & target.book.ge(1).to_numpy())
            leader = ranks(value, start, size, np.ones(len(target), dtype=bool))
            frame = target[["date", "quote", "win"]].copy()
            frame["profit"] = profit(quote, target.win.to_numpy().astype(bool))
            tests.update(
                leader=ret(frame.iloc[leader]),
                roughie=ret(frame.iloc[chosen]),
                roughie_non_underround=ret(frame.iloc[restricted]),
                roughie_non_underround_roi_95=roi_interval(target, restricted),
                leader_roi_95=roi_interval(target, leader),
                roughie_underround_count=int(target.book.iloc[chosen].lt(1).sum()),
            )
            output[str(year)][tag] = tests

    target = d.loc[d.date.ge("2025-01-01")].copy()
    start, size = race_indices(target)
    price = target.quote.to_numpy()
    market = target.market.to_numpy()
    mask = (price >= 10) & (market * (1 + .95 * (price - 1)) > 1)
    chosen = ranks(market * (1 + .95 * (price - 1)) - 1, start, size, mask)
    output["fixed_market_anomaly"] = {
        "n": len(chosen), "underround": int(target.book.iloc[chosen].lt(1).sum()),
        "implied_total_min_max": [float(target.book.iloc[chosen].min()), float(target.book.iloc[chosen].max())],
        "unfiltered_nominal_roi_interval": roi_interval(target, chosen),
    }
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    print(json.dumps(run(parser.parse_args().database), indent=2, allow_nan=False))
