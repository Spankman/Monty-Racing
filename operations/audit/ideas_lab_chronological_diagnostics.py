"""Diagnostic June 2025 replay of frozen predictions. Previously examined dates."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from dominance_replay import replay
from historical_predictive_replay import lengths_sum, predict, race_indices, ranks

MARKET = "market_probability"
QUOTE = "BEST_AVAIL_BACK_AT_SCHEDULED_OFF"
LOCKED_THRESHOLD = 0.05


def prepare(archive, model):
    data = replay(archive, model)
    return data.drop(columns="race").sort_values(["date", "WIN_MARKET_ID", "SELECTION_ID"]).rename(
        columns={"WIN_MARKET_ID": "race"}).reset_index(drop=True)


def fit(data, columns):
    starts, sizes = race_indices(data)
    design = np.log(data[columns].to_numpy())
    y = data.y.to_numpy()
    def objective(coef):
        p = predict(np.zeros(len(data)), design, coef, starts, sizes)
        loss = -y @ np.log(p) / len(starts)
        return loss, design.T @ (p - y) / len(starts)
    result = minimize(objective, np.ones(len(columns)), jac=True,
                      bounds=[(0, 4)] * len(columns), method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    return result.x


def interval(date, numerator, denominator):
    sums = pd.DataFrame({"date": date, "num": numerator, "den": denominator}).groupby("date").sum()
    draws = np.random.default_rng(20261206).integers(0, len(sums), (10000, len(sums)))
    samples = sums.to_numpy()[draws].sum(axis=1)
    valid = samples[:, 1] > 0
    if not valid.any():
        return None
    return np.quantile(samples[valid, 0] / samples[valid, 1], [.025, .975]).tolist()


def bets(data, prob, selection):
    if not len(selection):
        return {"bets": 0}
    picks = data.iloc[selection]
    win = picks.y.to_numpy()
    profit = np.where(win, .95 * (picks.WIN_BSP.to_numpy() - 1), -1)
    valid = picks[QUOTE].gt(1) & picks.WIN_BSP.gt(1)
    clv = np.log(picks.loc[valid, QUOTE] / picks.loc[valid, "WIN_BSP"])
    return {"bets": len(win), "wins": int(win.sum()), "net_units_bsp_proxy": float(profit.sum()),
            "roi_bsp_proxy": float(profit.mean()),
            "roi_ci95_descriptive": interval(picks.date.to_numpy(), profit, np.ones(len(win))),
            "selected_mean_probability": float(prob[selection].mean()), "strike": float(win.mean()),
            "clv_proxy_n": len(clv), "clv_proxy_mean_log_quote_over_bsp": float(clv.mean())}


def paired_roi(data, left, right):
    a, b = data.iloc[left], data.iloc[right]
    if not np.array_equal(a.race.to_numpy(), b.race.to_numpy()):
        raise ValueError("Unmatched stakes")
    unit_return = lambda x: np.where(x.y.eq(1), .95 * (x.WIN_BSP - 1), -1)
    difference = unit_return(a) - unit_return(b)
    return {"delta": float(difference.mean()),
            "ci95_descriptive": interval(a.date.to_numpy(), difference, np.ones(len(a)))}


def evaluate(which, archive, model):
    data = prepare(archive, model)
    train = data.loc[data.date.lt("2025-06-09")]
    test = data.loc[data.date.ge("2025-06-09")].reset_index(drop=True)
    starts, sizes = race_indices(test)
    y = test.y.to_numpy()
    scores = {"market": test[MARKET].to_numpy(), "V6": test.V6.to_numpy()}
    result = {"training_races": int(train.race.nunique()), "test_races": len(starts),
              "test_runners": len(test), "test_days": int(test.date.nunique())}
    if which == "002":
        for name, cols in [("calibrated_market", [MARKET]), ("blend", ["V6", MARKET])]:
            coef = fit(train, cols)
            result[name + "_coefficients"] = coef.tolist()
            scores[name] = predict(np.zeros(len(test)), np.log(test[cols].to_numpy()),
                                   coef, starts, sizes)
        market_loss = -lengths_sum(y * np.log(scores["calibrated_market"]), starts)
        for name, p in scores.items():
            loss = -lengths_sum(y * np.log(p), starts)
            result[name] = {"log_loss": float(loss.mean()),
                            "race_brier": float(lengths_sum((p - y) ** 2, starts).mean()),
                            "loss_delta_vs_calibrated_market": float((loss - market_loss).mean()),
                            "loss_delta_ci95_descriptive": interval(
                                test.date.to_numpy()[starts], loss - market_loss, np.ones(len(starts))),
                            **bets(test, p, ranks(p, starts, sizes, np.ones(len(test), dtype=bool)))}
        return result
    if which == "006":
        field = np.repeat(sizes, sizes)
        for label, mask in [("up_to_8", field <= 8), ("9_to_12", (field >= 9) & (field <= 12)),
                            ("13_or_more", field >= 13)]:
            leaders = {k: ranks(prob, starts, sizes, mask) for k, prob in scores.items()}
            result[label] = {k: bets(test, scores[k], picks) for k, picks in leaders.items()}
            result[label]["V6_vs_market"] = paired_roi(test, leaders["V6"], leaders["market"])
        return result
    quote = test[QUOTE].to_numpy()
    book = lengths_sum(1 / quote, starts)
    valid = np.isfinite(quote) & (quote > 1) & np.repeat(book >= 1, sizes)
    ev = scores["V6"] * (1 + .95 * (quote - 1)) - 1
    chosen = ranks(ev, starts, sizes, valid & (ev >= LOCKED_THRESHOLD))
    mask = valid & test.race.isin(test.iloc[chosen].race).to_numpy()
    result.update(eligible_races=int(np.sum(book >= 1)), compared_races=len(chosen),
                  v6_ev=bets(test, scores["V6"], chosen))
    for name, p in scores.items():
        baseline = ranks(p, starts, sizes, mask)
        result[name + "_same_races"] = bets(test, p, baseline)
        result[name + "_paired_vs_ev"] = paired_roi(test, chosen, baseline)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("idea", choices=("002", "001", "006"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("v7_model", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.idea, args.archive, args.v7_model), indent=2, allow_nan=False))
