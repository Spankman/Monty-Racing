"""Exploratory rank-only extension of the frozen dominance replay."""
import argparse
import json
from pathlib import Path

import numpy as np

from dominance_replay import policies, replay


def select(data, version):
    ranked = data.sort_values([version, "SELECTION_ID"], ascending=[False, True])
    leaders = ranked.groupby("WIN_MARKET_ID").head(1).copy()
    leaders["p"] = leaders[version]
    squared_mass = data.assign(square=data[version] ** 2).groupby("WIN_MARKET_ID").square.sum()
    opposition_norm = np.sqrt((leaders.WIN_MARKET_ID.map(squared_mass) - leaders.p ** 2).clip(lower=0))
    leaders["opposition"] = leaders.p / (leaders.p + opposition_norm)
    leaders["agreement"] = np.sqrt(leaders.p * leaders.market_probability)
    leaders["proxy_return"] = np.where(leaders.y.eq(1), .95 * (leaders.WIN_BSP - 1), -1)
    return {
        f"{version}_{metric}": leaders.sort_values(
            ["date", metric, "WIN_MARKET_ID"], ascending=[True, False, True]
        ).groupby("date").head(3)
        for metric in ("opposition", "agreement")
    }


def evaluate(data):
    base = policies(data)
    alternatives = {**select(data, "V6"), **select(data, "V7")}
    cols = ["y", "proxy_return"]
    days = sorted(data.date.unique())
    resamples = np.random.default_rng(20261201).integers(0, len(days), size=(20000, len(days)))
    # Four alternatives, two controls each, two outcomes.
    tail = .05 / (4 * 2 * 2 * 2)
    out = {}
    for name, selected in alternatives.items():
        selected_day = selected.groupby("date")[cols].mean().reindex(days)
        if not selected.groupby("date").size().eq(3).all() or len(selected_day) != len(days):
            raise ValueError("Daily selections do not match the stake budget")
        checks = {}
        for control in (name[:2] + "_p", "market_probability_p"):
            reference = base[control]
            difference = (selected_day - reference.groupby("date")[cols].mean().reindex(days)).to_numpy()
            confidence = np.quantile(difference[resamples].mean(axis=1), [tail, 1 - tail], axis=0).T
            checks[control] = {
                "identical_race_and_runner_picks": len(set(selected.index) & set(reference.index)),
                "strike_and_proxy_roi_delta": difference.mean(axis=0).tolist(),
                "familywise_95pct_intervals": confidence.tolist(),
            }
        out[name] = {
            "picks": len(selected), "wins": int(selected.y.sum()),
            "strike_rate": float(selected.y.mean()), "proxy_roi": float(selected.proxy_return.mean()),
            "mean_unmodified_win_probability": float(selected.p.mean()),
            "leader_brier": float(((selected.y - selected.p) ** 2).mean()),
            "bsp_at_least_4_count": int(selected.WIN_BSP.ge(4).sum()),
            "comparisons": checks,
        }
    return dict(days=len(days), races=int(data.WIN_MARKET_ID.nunique()), alternatives=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("v7_model", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(replay(args.archive, args.v7_model)), indent=2, allow_nan=False))
