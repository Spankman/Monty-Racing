"""Descriptive IDEA-022 archive baseline. No fitted signal or betting strategy."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from historical_predictive_replay import load


def interval_by_day(values, dates):
    series = pd.Series(np.asarray(values, dtype=float))
    mean = float(series.mean())
    day = (series - mean).groupby(np.asarray(dates)).sum()
    if len(day) < 2:
        return None
    se = float(np.sqrt((day ** 2).sum() * len(day) / (len(day) - 1)) / len(series))
    return [mean - 1.96 * se, mean + 1.96 * se]


def summarize(frame):
    residual = frame.win - frame.market
    return {
        "races": len(frame),
        "wins": int(frame.win.sum()),
        "win_rate": float(frame.win.mean()),
        "win_rate_95pct_day": interval_by_day(frame.win, frame.date),
        "expected_wins": float(frame.market.sum()),
        "observed_minus_expected_rate": float(residual.mean()),
        "residual_95pct_day": interval_by_day(residual, frame.date),
        "net_bsp_roi_5pct_proxy": float(frame.bsp_return.mean()),
    }


def report(path):
    d, meta = load(path)
    flat = ~d["class"].str.strip().str.lower().isin(["hrd", "stpl", "hurdle", "steeplechase"])
    d = d.loc[flat].copy()
    g = d.groupby("race")
    good_bsp = d.bsp.gt(1) & np.isfinite(d.bsp)
    valid_books = g.inv.transform("sum").ge(1) & good_bsp.groupby(d.race).transform("all")
    valid_ids = d.horse.notna() & ~d.duplicated(["race", "horse"], keep=False)
    valid_ids = valid_ids.groupby(d.race).transform("all")
    clear = d.fav.notna()
    admitted = valid_books & valid_ids & clear
    f = d.loc[admitted & d.fav.eq(1)].copy()
    if f.race.duplicated().any() or len(f) != d.loc[admitted, "race"].nunique():
        raise ValueError("Expected one unique favourite per admitted race")
    f["bsp_return"] = np.where(f.win.eq(1), (f.bsp - 1) * .95, -1.0)
    f["odds_band"] = pd.cut(f.quote, [1, 2, 4, 10, 20, 50, np.inf], right=False,
                             labels=["1–<2", "2–<4", "4–<10", "10–<20", "20–<50", "50+"])
    f["size_band"] = pd.cut(f.field_size, [2, 8, 12, 100], right=False,
                             labels=["2–7", "8–11", "12+"])
    f["distance_band"] = pd.cut(f.distance.where(f.distance.gt(0)),
                                 [0, 1200, 1600, 2000, np.inf], right=False,
                                 labels=["<1200m", "1200–1599m", "1600–1999m", "2000m+"])
    race_type = f["class"].fillna("").str.strip().str.lower()
    f["race_type"] = np.select(
        [race_type.eq("mdn"), race_type.eq("hcap"), race_type.str.match(r"^cl[1-6]$"),
         race_type.isin(["grp1", "grp2", "grp3", "listed"]), race_type.eq("")],
        ["Maiden", "Handicap", "Class 1–6", "Group/Listed", "Unknown"], "Other")
    f["year"] = f.date.str[:4]
    winners = d.loc[admitted & d.win.eq(1)].copy()
    assert len(winners) == len(f)
    outsider_winners = int((winners.fav.eq(0) & winners.quote.ge(10)).sum())
    cohort = {
        "flat_after_loader": d.race.nunique(),
        "excluded_bad_books_or_missing_bsp": d.loc[~valid_books, "race"].nunique(),
        "excluded_nonunique_favourite": d.loc[valid_books & valid_ids & ~clear, "race"].nunique(),
        "excluded_invalid_identity_after_book": d.loc[valid_books & ~valid_ids, "race"].nunique(),
        "missing_distance": int(f.distance_band.isna().sum()),
        "period": [f.date.min(), f.date.max()],
        "nonfavourite_winners": int(len(f) - f.win.sum()),
        "nonfavourite_winners_at_10_plus_scheduled_quote": outsider_winners,
    }
    assert cohort["flat_after_loader"] == len(f) + sum(v for k, v in cohort.items() if k.startswith("excluded_"))
    return {
        "archive_loader_inventory": meta,
        "admission": {k: int(v) if isinstance(v, np.integer) else v for k, v in cohort.items()},
        "overall": summarize(f),
        "strata": {key: {str(label): summarize(group) for label, group in f.groupby(key, observed=True)}
                   for key in ["odds_band", "size_band", "distance_band", "race_type", "year"]},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    print(json.dumps(report(parser.parse_args().database), indent=2, allow_nan=False))
