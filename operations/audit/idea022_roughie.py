"""Matched descriptive Ruffy evidence on previously examined archive dates."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from historical_predictive_replay import load, history, observations
from idea022_descriptive import interval_by_day


def cohort(data):
    flat = ~data["class"].str.strip().str.lower().isin(["hrd", "stpl", "hurdle", "steeplechase"])
    d = data.loc[flat].copy()
    ok = (d.bsp.gt(1) & np.isfinite(d.bsp)).groupby(d.race).transform("all")
    ids = (d.horse.notna() & ~d.duplicated(["race", "horse"], keep=False))
    ok &= ids.groupby(d.race).transform("all") & d.groupby("race").inv.transform("sum").ge(1)
    return d.loc[ok & d.fav.notna()].copy()


def stats(d):
    res = d.win - d.market
    return dict(runners=len(d), races=d.race.nunique(), wins=int(d.win.sum()),
                expected=float(d.market.sum()), win_rate=float(d.win.mean()),
                net_bsp_roi=float(d.pnl.mean()),
                roi_95pct_day=interval_by_day(d.pnl, d.date),
                residual_95pct_day=interval_by_day(res, d.date))


def compare(pool, feature, strata):
    d = pool.loc[feature.notna()].copy()
    d["signal"] = feature.loc[d.index].astype(bool)
    d["cell"] = strata.loc[d.index]
    counts = d.groupby(["cell", "signal"]).size().unstack(fill_value=0)
    both = counts.loc[(counts[False] > 0) & (counts[True] > 0)]
    d = d.loc[d.cell.isin(both.index)].copy()
    # Each arm gets the same total weight per cell. Keep every complete-case
    # row in an overlap cell, without sampling losers or picking an outcome.
    weight = both[False] * both[True] / (both[False] + both[True])
    d["weight"] = d.cell.map(weight) / np.where(d.signal, d.cell.map(both[True]), d.cell.map(both[False]))
    d["residual"] = d.win - d.market
    control, exposed = (d.loc[d.signal.eq(s)] for s in (False, True))
    means = [float(np.average(x.residual, weights=x.weight)) for x in (control, exposed)]
    net = [float(np.average(x.pnl, weights=x.weight)) for x in (control, exposed)]
    total_weight = float(exposed.weight.sum())
    assert np.isclose(control.weight.sum(), total_weight)
    influence = d.weight * np.where(d.signal, d.residual - means[1], -(d.residual - means[0]))
    days = influence.groupby(d.date).sum()
    se = float(np.sqrt((days ** 2).sum() * len(days) / (len(days) - 1)) / total_weight)
    delta = means[1] - means[0]
    return dict(missing=int(feature.isna().sum()), unmatched_known=int(feature.notna().sum() - len(d)),
                cells=len(both), off=stats(control), on=stats(exposed),
                weighted_residual_off=means[0], weighted_residual_on=means[1],
                weighted_bsp_roi_off=net[0], weighted_bsp_roi_on=net[1],
                delta_residual=delta, delta_residual_95pct_day=[delta - 1.96 * se, delta + 1.96 * se])


def prior_track_trip_and_class(data, form):
    venue = data.venue
    distance = data.distance
    known = form.prior_starts_log.notna() & venue.notna() & distance.gt(0)
    name = data.name.astype("string").str.strip().str.casefold().fillna("")
    safe = (name.ne("") & name.groupby(data.horse).transform("nunique").eq(1)
            & ~data.duplicated(["horse", "date"], keep=False))
    # Include eligible first observed starts as inputs to later vintages.
    ids = pd.factorize(pd.MultiIndex.from_arrays([data.horse, venue, distance]))[0]
    _, end, start, wins, _ = observations(data, ids, (safe & venue.notna() & distance.gt(0)).to_numpy())
    track_trip = pd.Series(np.where(known, (wins[end] > wins[start]).astype(float), np.nan), index=data.index)
    horse = pd.factorize(data.horse)[0]
    ordered, prior_end, prior_start, _, _ = observations(data, horse, safe.to_numpy())
    last = ordered[np.maximum(0, prior_end - 1)]
    # Class 1–6 labels only. Do not infer rating movement across class systems.
    label = data["class"].str.strip().str.lower().str.extract(r"^cl([1-6])$", expand=False)
    grade = pd.to_numeric(label, errors="coerce").to_numpy(dtype=float, na_value=np.nan)
    comparable = safe & (prior_end > prior_start) & np.isfinite(grade) & np.isfinite(grade[last])
    movement = pd.Series(np.where(comparable, grade - grade[last], np.nan), index=data.index)
    return track_trip, movement


def run(path):
    data, meta = load(path)
    admitted = cohort(data)
    d = admitted.loc[admitted.fav.eq(0) & admitted.quote.ge(10)].copy()
    d["pnl"] = np.where(d.win.eq(1), (d.bsp - 1) * .95, -1.0)
    assert admitted.race.nunique() == 106354 and d.win.sum() == 25710
    form, coverage = history(data)
    joint_win, class_move = prior_track_trip_and_class(data, form)
    h = form.loc[d.index]
    probability = pd.cut(d.market, [0, .01, .02, .03, .04, .05, .065, .08, .10, 1],
                         include_lowest=True).astype(str)
    size = pd.cut(d.field_size, [1, 8, 12, np.inf]).astype(str)
    trip = pd.cut(d.distance, [0, 1199, 1599, 1999, np.inf]).astype(str)
    race_type = d["class"].fillna("").str.strip().str.lower()
    kind = np.select([race_type.eq("mdn"), race_type.eq("hcap"), race_type.str.match(r"^cl[1-6]$"),
                      race_type.isin(["grp1", "grp2", "grp3", "listed"]), race_type.eq("")],
                     ["maiden", "handicap", "class1–6", "group/listed", "unknown"], "other")
    era = d.date.str[:4].astype(int)
    strata = pd.Series(pd.factorize(pd.MultiIndex.from_arrays([probability, size, trip, kind, era]))[0],
                      index=d.index)
    favourite = admitted.loc[admitted.fav.eq(1)].set_index("race").market
    covariates = {
        "beaten_last_observed_favourite": h.last_beaten_favourite,
        "steps_up_200m": h.up_200m,
        "steps_down_200m": h.down_200m,
        "prior_track_and_exact_distance_win": joint_win.loc[d.index],
        "class_1_to_6_label_decreased": class_move.loc[d.index].lt(0).where(class_move.loc[d.index].notna()),
        "positive_prior_market_residual": h.prior_market_residual.gt(0).where(h.prior_market_residual.notna()),
        "favourite_probability_below_25pct": d.race.map(favourite).lt(.25),
    }
    bands = pd.cut(d.quote, [10, 20, 50, np.inf], right=False, labels=["10–<20", "20–<50", "50+"])
    return dict(integrity=meta["integrity"], admitted_races=admitted.race.nunique(),
                total=stats(d), losses=len(d)-int(d.win.sum()), history_audit=coverage,
                odds_bands={str(k): stats(g) for k, g in d.groupby(bands, observed=True)},
                field_size={str(k): stats(g) for k, g in d.groupby(size, observed=True)},
                comparisons={k: compare(d, v, strata) for k, v in covariates.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    print(json.dumps(run(parser.parse_args().database), indent=2, allow_nan=False))
