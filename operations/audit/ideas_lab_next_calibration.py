"""Assignment #560: retrospective calibration on an already inspected cohort."""
import argparse
from pathlib import Path
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd

from ideas_lab_chronological_diagnostics import prepare, fit, interval, bets, paired_roi, ranks, race_indices, lengths_sum, predict

MARKET = "market_probability"
QUOTE = "BEST_AVAIL_BACK_AT_SCHEDULED_OFF"
BINS = [0, 2, 4, 10, 20, np.inf]
BLEND_SHARES = (0., .25, .5, .75, 1.)
TEMPS = (.75, 1., 1.25)


def main(archive, model, register):
    data = prepare(archive, model)
    register = pd.read_csv(register)
    active = register.loc[register.v6_active, "feature"].tolist()
    assert len(active) == 43
    with ZipFile(archive) as z, z.open("monty_v6/results/development_features.csv.gz") as f:
        cols = ["date", "market_id", "runner", *active]
        cov = pd.read_csv(f, compression="gzip", usecols=cols, dtype={"market_id": str})
    cov = cov.loc[cov.date.between("2025-06-01", "2025-06-15")].copy()
    cov["coverage"] = np.isfinite(cov[active]).sum(axis=1)
    data = data.merge(cov[["date", "market_id", "runner", "coverage"]],
                      left_on=["date", "race", "SELECTION_NAME"],
                      right_on=["date", "market_id", "runner"], how="left", validate="one_to_one")
    assert data.coverage.notna().all()
    cuts = [data.date.lt("2025-06-06"), data.date.between("2025-06-06", "2025-06-08"),
            data.date.ge("2025-06-09")]
    train, val, test = [data.loc[mask].reset_index(drop=True) for mask in cuts]
    exponent = fit(train, [MARKET])[0]
    y = test.y.to_numpy()
    starts, sizes = race_indices(test)
    vs, vn = race_indices(val)
    dated = test.date.to_numpy()[starts]
    def forecast(d, ix, ns, share, correction):
        market = np.log(d[MARKET].to_numpy())
        v6 = np.log(d.V6.to_numpy())
        score = exponent * market + share * (v6 - market) + correction * market
        return predict(score, np.zeros((len(d), 1)), np.zeros(1), ix, ns)
    candidates = []
    for share in BLEND_SHARES:
        for temp in TEMPS:
            correction = exponent * (temp - 1)
            prob = forecast(val, vs, vn, share, correction)
            loss = float(-np.dot(val.y, np.log(prob)) / len(vs))
            candidates.append((loss, share, temp))
    validation_loss, share, temp = min(candidates)
    probs = {"market": test[MARKET].to_numpy(), "frozen_V6": test.V6.to_numpy(),
             "calibrated_market": forecast(test, starts, sizes, 0., 0.),
             "validation_selected_shrinkage": forecast(test, starts, sizes, share, exponent * (temp - 1))}
    books = lengths_sum(1 / test[QUOTE].to_numpy(), starts)
    n_runners = np.repeat(sizes, sizes)
    market_class = test.class_text.fillna("").str.upper()
    class_bin = np.where(market_class.str.contains(r"\b(?:MDN|MAIDEN)\b"), "maiden",
                         np.where(market_class.str.contains(r"\b(?:BM\s*\d+|BENCHMARK)"), "benchmark",
                                  np.where(market_class.eq(""), "unknown", "other")))
    by = {"odds": pd.cut(test[QUOTE], BINS, right=False).astype(str),
          "field_size": pd.cut(n_runners, [0, 8, 12, np.inf]).astype(str),
          "archived_class_text": class_bin, "available_active_columns": pd.cut(test.coverage, [-1,25,35,43]).astype(str),
          "overround": np.where(np.repeat(books, sizes) >= 1, "at_least_100pct", "underround")}
    out = {"split_races": [int(d.race.nunique()) for d in (train,val,test)], "test_runners": len(test),
           "test_days": len(set(dated)), "market_exponent": exponent, "selected_share": share,
           "selected_market_temperature_multiplier": temp, "validation_log_loss": validation_loss,
           "track_tier": "unavailable: no independently verified dated venue tier crosswalk",
           "form_only": "unavailable in this cohort: V6 embeds market, log ratio is a correction, not a form probability",
           "metrics": {}, "slices": {}, "provisional_quota_proxy": {}}
    market_loss = -lengths_sum(y * np.log(probs["calibrated_market"]), starts)
    for key, p in probs.items():
        diff = -lengths_sum(y * np.log(p), starts) - market_loss
        top = ranks(p, starts, sizes, np.ones(len(p),dtype=bool))
        out["metrics"][key] = {"log_loss": float(diff.mean()+market_loss.mean()),
                               "race_brier": float(lengths_sum((p-y)**2,starts).mean()),
                               "log_loss_delta_ci": interval(dated,diff,np.ones(len(starts))),
                               **bets(test,p,top)}
    for dimension, labels in by.items():
        out["slices"][dimension] = {}
        for key in ("market","frozen_V6","validation_selected_shrinkage"):
            p = probs[key]
            frame = pd.DataFrame({"band":labels,"race":test.race,"expected":p,"wins":y,"sq":(p-y)**2})
            out["slices"][dimension][key] = frame.groupby("band").agg(
                runners=("wins","size"),races=("race","nunique"),expected=("expected","sum"),
                wins=("wins","sum"),mean_brier=("sq","mean")).to_dict("index")
    # 001: whole-race gate and a first-pass quota diagnostic, never production qualification.
    q = test[QUOTE].to_numpy()
    out["value_and_quota"] = {}
    for key in ("frozen_V6","validation_selected_shrinkage"):
        p = probs[key]
        eligible = np.repeat(books >= 1., sizes)
        ev = p * (1 + .95*(q-1))-1
        chosen = ranks(ev, starts, sizes, eligible & (ev >= .05))
        same = np.isin(test.race.to_numpy(), test.race.to_numpy()[chosen])
        comparator = ranks(probs["market"],starts,sizes,same)
        if len(chosen):
            out["value_and_quota"][key] = {"ev":bets(test,p,chosen),
                                           "market_same_races":bets(test,probs["market"],comparator),
                                           "paired":paired_roi(test,chosen,comparator)}
        else:
            out["value_and_quota"][key] = {"ev":{"bets":0}}
        top = ranks(p,starts,sizes,eligible)
        order = test.iloc[top][["date","race"]].assign(row=top, score=p[top]).sort_values(
            ["date","score","race"],ascending=[True,False,True])
        top_daily = order.groupby("date").head(3).row.to_numpy()
        out["provisional_quota_proxy"][key] = {"threshold_pass":int((ev[top_daily]>=.05).sum()),
                                               "outcome":bets(test,p,top_daily)}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("archive","model","register"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    print(json.dumps(main(args.archive,args.model,args.register), indent=2, allow_nan=False))
