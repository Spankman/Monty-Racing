"""Fixed IDEA-021 form-rule screen and conditional calibration; retrospective only."""
import argparse
from pathlib import Path
import json

import numpy as np
import pandas as pd

from historical_predictive_replay import load, history, race_indices, ranks, train, predict, metrics, ret, profit


def paired_interval(dates, values):
    daily = pd.DataFrame({"date": dates, "delta": values}).groupby("date").delta.agg(["sum", "size"])
    draws = np.random.default_rng(560021).integers(0, len(daily), (4000, len(daily)))
    sums = daily.to_numpy()[draws].sum(axis=1)
    return np.quantile(sums[:, 0] / sums[:, 1], [.025, .975]).tolist()


def run(path):
    data, meta = load(path)
    form, _ = history(data)
    # Unknown starts are ineligible for a rule, not inferred race outcomes.
    distance = form.distance_change_km.to_numpy()
    days = np.expm1(form.days_log.to_numpy())
    flags = {
        "beaten_favourite_steps_up_200m": form.last_beaten_favourite.eq(1).to_numpy() & (distance >= .2),
        "last_winner_similar_trip_8_to_35_days": form.last_win.eq(1).to_numpy()
            & (np.abs(distance) <= .100001) & (days >= 8 - 1e-7) & (days <= 35 + 1e-7),
    }
    date = data.date.to_numpy()
    train_mask = date < "2024-01-01"
    fit = data.loc[train_mask]
    ix, ns = race_indices(fit)
    matrix = np.column_stack(list(flags.values())).astype(float)
    fit_offset = np.log(fit.market.to_numpy())
    coef = train(matrix[train_mask], fit.win.to_numpy(), fit_offset, ix, ns)
    result = {"coefficients": dict(zip(flags, coef.tolist())),
              "train_races": int(fit.race.nunique()), "db_integrity": meta["integrity"], "periods": {}}
    for name, mask in (("validation_2024", (date >= "2024-01-01") & (date < "2025-01-01")),
                       ("later_2025_through_october_2026", date >= "2025-01-01")):
        part = data.loc[mask].reset_index(drop=True)
        ix, ns = race_indices(part)
        market = part.market.to_numpy()
        adjusted = predict(np.log(market), matrix[mask], coef, ix, ns)
        a, loss_a = metrics(part, adjusted, ix, ns)
        b, loss_b = metrics(part, market, ix, ns)
        delta = loss_a - loss_b
        entries = {"market":b,"rules_plus_market":a,"delta_log_loss":float(delta.mean()),
                   "delta_95pct_day":paired_interval(part.date.to_numpy()[ix],delta),"rules":{}}
        bsp = part.bsp.to_numpy()
        # Full quotes pass load's hygiene. Exclude underrounds and incomplete BSP
        # fields as safeguards. Pick eligible runner by market rank (fixed tie-break).
        eligible = ((np.add.reduceat(1/part.quote.to_numpy(),ix) >= 1)
                    & (np.add.reduceat((np.isfinite(bsp) & (bsp > 1)).astype(int),ix) == ns))
        y = part.win.to_numpy()
        pnl = profit(bsp,y.astype(bool))
        for key,flag in flags.items():
            pick = ranks(market,ix,ns,flag[mask] & np.repeat(eligible,ns))
            matched = np.isin(part.race,part.iloc[pick].race)
            base = ranks(market,ix,ns,matched)
            if not np.array_equal(part.iloc[base].race.to_numpy(),part.iloc[pick].race.to_numpy()):
                raise ValueError("Matched stakes mismatch")
            rows = part[["date","win"]].copy().assign(profit=pnl)
            diff = pnl[pick] - pnl[base]
            entries["rules"][key] = {"system":ret(rows.iloc[pick]),"market_same_races":ret(rows.iloc[base]),
                                    "expected_wins_market":float(market[pick].sum()),
                                    "paired_delta_roi":float(diff.mean()),
                                    "paired_delta_roi_day_95pct":paired_interval(part.date.to_numpy()[pick],diff)}
        result["periods"][name] = entries
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("db",type=Path)
    print(json.dumps(run(parser.parse_args().db),indent=2,allow_nan=False))
