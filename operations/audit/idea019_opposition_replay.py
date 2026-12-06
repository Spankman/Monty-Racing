"""IDEA-019: prior-field quality of each runner's most recent matched start."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from historical_predictive_replay import load, observations, race_indices, train, predict, metrics


def form_inputs(data):
    name = data.name.astype("string").str.casefold().str.strip()
    name = name.str.replace(r"\s*\([a-z]{2,3}\)$", "", regex=True)
    name = name.str.replace(r"[^a-z0-9]", "", regex=True)
    unique = (~data.duplicated(["horse", "date"], keep=False)
              & ~pd.DataFrame({"name": name, "date": data.date}).duplicated(keep=False)
              & name.notna() & name.ne("")).to_numpy()
    horse = pd.factorize(data.horse)[0]
    idx, end, start, _, residual = observations(data, horse, unique, window=365)
    count = end - start
    assert len(idx) > 0
    last = idx[np.maximum(end - 1, 0)]
    day = data.day.to_numpy()
    p = data.market.to_numpy()
    # The daily index excludes every result on the anchor date.
    rating = np.where(unique & (count > 0), (residual[end] - residual[start]) / (count + 5), 0.)
    has_rating = unique & (count > 0)
    group = data.race
    known_other = pd.Series(has_rating.astype(int)).groupby(group).transform("sum").to_numpy() - has_rating
    rating_other = pd.Series(rating).groupby(group).transform("sum").to_numpy() - rating
    opponent_rating = np.where(known_other >= 3, rating_other / np.maximum(known_other, 1), np.nan)

    # Require the latest prior observed date for both folded name and exchange ID
    # to agree. A more recent different ID or an ambiguous blocked day vetoes it.
    births = pd.DataFrame({"name": name, "day": day}).dropna().drop_duplicates()
    births = births.sort_values(["name", "day"])
    births["prev_name_day"] = births.groupby("name")["day"].shift()
    last_by_name = pd.MultiIndex.from_frame(births[["name","day"]])
    prev_name = births.set_index(last_by_name)["prev_name_day"].reindex(
        pd.MultiIndex.from_arrays([name, day])).to_numpy()
    horse_day = pd.DataFrame({"horse":horse,"day":day}).drop_duplicates().sort_values(["horse","day"])
    horse_day["prev_id_day"] = horse_day.groupby("horse")["day"].shift()
    prev_id = horse_day.set_index(["horse","day"]).prev_id_day.reindex(
        pd.MultiIndex.from_arrays([horse, day])).to_numpy()
    eligible = has_rating & (prev_name == day[last]) & (prev_id == day[last])
    assert (day[last][eligible] < day[eligible]).all()
    prior_rating = np.where(eligible, rating, 0.)
    opp = np.where(eligible, opponent_rating[last], np.nan)
    return pd.DataFrame({"direct_rating":prior_rating, "history_known":eligible.astype(float),
                         "last_run_market":np.where(eligible, p[last], 0.),
                         "opposition":np.nan_to_num(opp), "opposition_known":np.isfinite(opp).astype(float)})


def run(path):
    data, meta = load(path)
    inputs = form_inputs(data)
    training = data.date.lt("2024-01-01").to_numpy()
    validation = data.date.between("2024-01-01","2024-12-31").to_numpy()
    test = data.date.ge("2025-01-01").to_numpy()
    # Standardise with training statistics only; never use outcome strata.
    mean = inputs.loc[training].mean()
    scale = inputs.loc[training].std().replace(0., 1.)
    x = ((inputs - mean) / scale).to_numpy()
    out = {"test_races":int(data.loc[test].race.nunique()), "test_rows":int(test.sum()),
           "test_known_opposition":int(inputs.loc[test,"opposition_known"].sum()),
           "train_races":int(data.loc[training].race.nunique()),
           "validation_races":int(data.loc[validation].race.nunique()),
           "db_integrity":meta["integrity"], "periods":{}}
    fit = data.loc[training]
    starts, sizes = race_indices(fit)
    offset = np.log(fit.market.to_numpy())
    defs = {"market":[], "market_plus_direct":[0,1,2], "market_plus_opposition":[0,1,2,3,4]}
    coefficients = {k: train(x[training][:, cols], fit.win.to_numpy(),offset,starts,sizes)
                    for k,cols in defs.items() if cols}
    for label, mask in (("2024_validation", validation),("2025_to_october_2026",test)):
        rows = data.loc[mask]
        starts, sizes = race_indices(rows)
        market = rows.market.to_numpy()
        losses = {}
        results = {}
        for k,cols in defs.items():
            p = predict(np.log(market),x[mask][:,cols],coefficients[k],starts,sizes) if cols else market
            results[k], losses[k] = metrics(rows,p,starts,sizes,bankroll=(label!="2024_validation"))
        delta = losses["market_plus_opposition"]-losses["market_plus_direct"]
        daily = pd.DataFrame({"date":rows.date.to_numpy()[starts],"delta":delta}).groupby("date").delta.agg(["sum","size"])
        draws = np.random.default_rng(560019).integers(0,len(daily),(4000,len(daily)))
        sums = daily.to_numpy()[draws].sum(axis=1)
        results["opposition_minus_direct"] = {"log_loss":float(delta.mean()),
            "paired_day_95pct":np.quantile(sums[:,0]/sums[:,1],[.025,.975]).tolist()}
        out["periods"][label] = results
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("db", type=Path)
    print(json.dumps(run(parser.parse_args().db),indent=2,allow_nan=False))
