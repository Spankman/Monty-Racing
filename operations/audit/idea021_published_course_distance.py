"""IDEA-021 published System Six archive proxy. One market-ranked qualifier per race."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from historical_predictive_replay import load, observations, profit, race_indices, ranks, ret
from idea021_form_systems import paired_interval


def run(db):
    data, meta = load(db)
    names = data.name.astype("string").str.casefold().str.strip().fillna("")
    identity_ok = (
        names.ne("") & names.groupby(data.horse).transform("nunique").eq(1)
        & ~data.duplicated(["horse", "date"], keep=False)
    ).to_numpy()
    valid_trip = identity_ok & data.venue.notna().to_numpy() & data.distance.gt(0).to_numpy()
    horse = pd.factorize(data.horse)[0]
    ordered, end, start, _, _ = observations(data, horse, identity_ok)
    last = ordered[np.maximum(0, end - 1)]
    beaten = data.fav.eq(1).to_numpy()[last] & data.win.eq(0).to_numpy()[last]
    joint = pd.factorize(pd.MultiIndex.from_frame(data[["horse", "venue", "distance"]]))[0]
    _, joint_end, joint_start, wins, _ = observations(data, joint, valid_trip)
    qualifies = valid_trip & (end > start) & beaten & (wins[joint_end] > wins[joint_start])
    data = data.assign(qualifies=qualifies)
    results = {"integrity": meta["integrity"], "periods": {}}
    for name, start_date, end_date in (("2024", "2024-01-01", "2025-01-01"),
                                       ("2025_to_2026_october", "2025-01-01", "2026-11-01")):
        part = data.loc[data.date.ge(start_date) & data.date.lt(end_date)].reset_index(drop=True)
        ix, size = race_indices(part)
        market = part.market.to_numpy()
        bsp = part.bsp.to_numpy()
        eligible = (
            (np.add.reduceat(1 / part.quote.to_numpy(), ix) >= 1)
            & (np.add.reduceat((np.isfinite(bsp) & (bsp > 1)).astype(int), ix) == size)
        )
        picks = ranks(market, ix, size, part.qualifies.to_numpy() & np.repeat(eligible, size))
        matched = part.race.isin(part.iloc[picks].race).to_numpy()
        base = ranks(market, ix, size, matched)
        if not np.array_equal(part.iloc[base].race.to_numpy(), part.iloc[picks].race.to_numpy()):
            raise ValueError("Matched race mismatch")
        pnl = profit(bsp, part.win.to_numpy().astype(bool))
        settled = part.assign(profit=pnl)
        results["periods"][name] = {
            "eligible_races": int(eligible.sum()),
            "qualifying_runners": int((part.qualifies.to_numpy() & np.repeat(eligible, size)).sum()),
            "rule": ret(settled.iloc[picks]), "matched_favourite": ret(settled.iloc[base]),
            "market_expected_wins": float(market[picks].sum()),
            "paired_roi_95pct_by_day": paired_interval(part.date.to_numpy()[picks], pnl[picks] - pnl[base]),
        }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("db", type=Path)
    print(json.dumps(run(parser.parse_args().db), indent=2, allow_nan=False))
