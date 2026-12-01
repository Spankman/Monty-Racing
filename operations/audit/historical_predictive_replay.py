"""Offline AU exchange research. See the adjacent locked design before use."""
import argparse
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd
from scipy.optimize import minimize

BLOCKS = {
    "form": ["prior_starts_log", "prior_win_rate", "year_starts_log", "year_win_rate",
             "last_win", "last3_rate", "last5_rate"],
    "market_history": ["last_expected", "prior_market_residual", "last_favourite",
                       "last_beaten_favourite", "consecutive_beaten_favourites"],
    "recency_distance": ["days_log", "distance_change_km", "up_200m", "down_200m"],
    "suitability": ["venue_prior_count_log", "venue_residual", "trip_prior_count_log", "trip_residual"],
}
COLS = [col for cols in BLOCKS.values() for col in cols]
BANDS = ["1–1.99", "2–3.99", "4–9.99", "10–19.99", "20–49.99", "50+"]
BOUNDARIES = [1, 2, 4, 10, 20, 50, np.inf]


def load(private_db):
    with sqlite3.connect(f"file:{private_db.resolve()}?mode=ro", uri=True) as connection:
        meta = {
            "integrity": connection.execute("PRAGMA integrity_check").fetchone()[0],
            "source_counts": connection.execute(
                "SELECT country, count(DISTINCT WIN_MARKET_ID), count(*) FROM exchange_runner GROUP BY country"
            ).fetchall(),
        }
        d = pd.read_sql_query("""
            SELECT date, WIN_MARKET_ID AS race, SELECTION_ID AS horse, SELECTION_NAME AS name,
                   TRACK AS venue, STATE_CODE AS state, DISTANCE AS distance, RACE_TYPE AS class,
                   SCHEDULED_RACE_TIME AS scheduled, ACTUAL_OFF_TIME AS off,
                   BEST_AVAIL_BACK_AT_SCHEDULED_OFF AS quote, WIN_BSP AS bsp, WIN_RESULT AS result
            FROM exchange_runner WHERE country = 'AU'
        """, connection)
    d["win"] = d.result.eq("WINNER").astype(float)
    d["clock"] = pd.to_timedelta(d.scheduled, errors="coerce").dt.total_seconds()
    actual = pd.to_timedelta(d.off, errors="coerce").dt.total_seconds()
    d["clock_ok"] = d.clock.lt(actual)
    d["quote_ok"] = d.quote.gt(1) & np.isfinite(d.quote)
    d["label_ok"] = d.result.isin(["WINNER", "LOSER"])
    d["bsp_ok"] = d.bsp.gt(1) & np.isfinite(d.bsp)
    groups = d.groupby("race")
    races = groups.agg(size=("horse", "size"), winners=("win", "sum"), dates=("date", "nunique"),
                      venues=("venue", "nunique"), clocks=("clock_ok", "all"),
                      quotes=("quote_ok", "all"), labels=("label_ok", "all"), all_bsp=("bsp_ok", "all"))
    eligible = ((races.winners == 1) & (races.dates == 1) & (races.venues == 1)
                & (races["size"] >= 2) & races.clocks & races.quotes & races.labels)
    meta.update(
        raw_au_races=len(races), clean_au_races=int(eligible.sum()),
        overlapping_exclusions={
            "not_one_winner": int(races.winners.ne(1).sum()),
            "clock_missing_not_strictly_before_off": int((~races.clocks).sum()),
            "incomplete_scheduled_field_quotes": int((~races.quotes).sum()),
            "inconsistent_slot": int(((races.dates != 1) | (races.venues != 1) | (races["size"] < 2)).sum()),
            "unrecognised_label": int((~races.labels).sum()),
        },
        known_settlement_limits="Raw database does not independently identify declared scratchings, dead heats, abandoned races or payouts.",
    )
    d = d.loc[d.race.isin(eligible[eligible].index)].copy().sort_values(
        ["date", "clock", "race", "horse"]
    ).reset_index(drop=True)
    d["field_size"] = d.race.map(races["size"])
    d["inv"] = 1 / d.quote
    d["market"] = d.inv / d.groupby("race").inv.transform("sum")
    top = d.inv.eq(d.groupby("race").inv.transform("max"))
    d["fav"] = top.astype(float).where(top.groupby(d.race).transform("sum").eq(1))
    d["day"] = (pd.to_datetime(d.date) - pd.Timestamp("1970-01-01")).dt.days
    return d, meta


def observations(d, identity, admitted, window=None):
    # A composite numeric key allows a binary search for a strict prior-day boundary
    # and resets cumulative counts at each exchange identity / context.
    unit = 100000
    key = identity.astype(np.int64) * unit + d.day.to_numpy()
    idx = np.flatnonzero(admitted)
    idx = idx[np.argsort(key[idx], kind="stable")]
    ordered = key[idx]
    end = np.searchsorted(ordered, key, side="left")
    start = np.searchsorted(ordered, identity.astype(np.int64) * unit, side="left")
    if window is not None:
        start = np.maximum(start, np.searchsorted(ordered, key - window, side="left"))
    wins = np.r_[0.0, np.cumsum(d.win.to_numpy()[idx])]
    residual = np.r_[0.0, np.cumsum((d.win - d.market).to_numpy()[idx])]
    return idx, end, start, wins, residual


def history(d):
    name = d.name.astype("string").str.casefold().str.strip()
    same = name.groupby(d.horse).transform("nunique").eq(1) & name.notna() & name.ne("")
    admissible = (same & ~d.duplicated(["horse", "date"], keep=False)).to_numpy()
    horse = pd.factorize(d.horse)[0]
    idx, end, start, wins, residual = observations(d, horse, admissible)
    count = end - start
    prior = admissible & (count > 0)
    last = idx[np.maximum(0, end - 1)]
    previous = idx[np.maximum(0, end - 2)]
    year_start = np.maximum(start, np.searchsorted(horse[idx] * 100000 + d.day.to_numpy()[idx],
                                                    horse * 100000 + d.day.to_numpy() - 365))
    year_count = end - year_start
    gap_distance = d.distance.to_numpy() - d.distance.to_numpy()[last]
    fav = d.fav.to_numpy()
    win = d.win.to_numpy()
    out = {}
    def set_observed(name, value, available):
        out[name] = np.where(available, value, np.nan)

    set_observed("prior_starts_log", np.log1p(count), prior)
    set_observed("prior_win_rate", (wins[end] - wins[start]) / np.maximum(count, 1), prior)
    set_observed("year_starts_log", np.log1p(year_count), prior)
    set_observed("year_win_rate", (wins[end] - wins[year_start]) / np.maximum(year_count, 1),
                 admissible & (year_count > 0))
    set_observed("last_win", win[last], prior)
    for n in (3, 5):
        set_observed(f"last{n}_rate", (wins[end] - wins[np.maximum(0, end - n)]) / n,
                     admissible & (count >= n))
    set_observed("last_expected", d.market.to_numpy()[last], prior)
    set_observed("prior_market_residual", (residual[end] - residual[start]) / np.maximum(count, 1), prior)
    set_observed("last_favourite", fav[last], prior)
    beaten = (fav == 1) & (win == 0)
    set_observed("last_beaten_favourite", beaten[last], prior & np.isfinite(fav[last]))
    set_observed("consecutive_beaten_favourites", beaten[last] & beaten[previous],
                 admissible & (count >= 2) & np.isfinite(fav[last]) & np.isfinite(fav[previous]))
    set_observed("days_log", np.log1p(np.maximum(0, d.day.to_numpy() - d.day.to_numpy()[last])), prior)
    valid_distance = prior & (d.distance.to_numpy() > 0) & (d.distance.to_numpy()[last] > 0)
    set_observed("distance_change_km", gap_distance / 1000, valid_distance)
    set_observed("up_200m", gap_distance >= 200, valid_distance)
    set_observed("down_200m", gap_distance <= -200, valid_distance)
    for label, context in (("venue", d.venue), ("trip", d.distance // 200)):
        key = pd.factorize(pd.MultiIndex.from_arrays([d.horse, context]))[0]
        _, end, start, _, res = observations(d, key, admissible & context.notna().to_numpy())
        n = end - start
        valid = admissible & context.notna().to_numpy() & (n > 0)
        set_observed(label + "_prior_count_log", np.log1p(n), valid)
        set_observed(label + "_residual", (res[end] - res[start]) / np.maximum(n, 1), valid)
    return pd.DataFrame(out, columns=COLS), {
        "quarantined_longitudinal_rows": int((~admissible).sum()),
        "no_prior_eligible_observation_rows": int((~prior).sum()),
        "starts_3plus": int((admissible & (count >= 3)).sum()),
        "starts_5plus": int((admissible & (count >= 5)).sum()),
    }


def race_indices(d):
    race = d.race.to_numpy()
    starts = np.r_[0, 1 + np.flatnonzero(race[1:] != race[:-1])]
    sizes = np.diff(np.r_[starts, len(d)])
    if len(starts) != d.race.nunique():
        raise ValueError("Race groups are not contiguous")
    return starts, sizes


def lengths_sum(values, starts):
    return np.add.reduceat(values, starts)


def predict(offset, x, coef, starts, sizes):
    logits = offset + x @ coef
    e = np.exp(logits - np.repeat(np.maximum.reduceat(logits, starts), sizes))
    return e / np.repeat(lengths_sum(e, starts), sizes)


def train(x, y, offset, starts, sizes):
    penalty = .0005
    count = len(starts)
    def loss(coef):
        prob = predict(offset, x, coef, starts, sizes)
        objective = -y @ np.log(np.maximum(prob, 1e-15)) / count + .5 * penalty * (coef @ coef)
        return objective, ((prob - y) @ x) / count + penalty * coef
    fit = minimize(loss, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 130, "ftol": 1e-10, "gtol": 1e-6})
    if not fit.success:
        raise RuntimeError(f"Model fit did not converge: {fit.message}")
    return fit.x


def profit(quote, wins):
    return np.where(wins, .95 * (quote - 1), -1)


def ret(rows):
    if not len(rows):
        return {"n": 0}
    daily = rows.groupby("date", sort=False).profit.sum()
    equity = np.r_[0, daily.cumsum().to_numpy()]
    since_win = rows.win.cumsum()
    losing = (1 - rows.win).groupby(since_win).sum()
    return dict(n=len(rows), wins=int(rows.win.sum()), strike=float(rows.win.mean()),
                net_units=float(rows.profit.sum()), roi=float(rows.profit.mean()),
                max_drawdown_daily_settlement=float((np.maximum.accumulate(equity) - equity).max()),
                longest_losing_sequence=int(losing.max()))


def ranks(p, starts, sizes, selection):
    score = np.where(selection, p, -np.inf)
    best = np.repeat(np.maximum.reduceat(score, starts), sizes)
    out = selection & (score == best)
    # Tie break by existing order, fixed by date/clock/race/exchange selection ID.
    chosen = np.flatnonzero(out)
    which = np.searchsorted(starts, chosen, side="right")
    return chosen[np.r_[True, np.diff(which) != 0]] if len(chosen) else chosen


def metrics(d, p, starts, sizes, bankroll=False):
    y = d.win.to_numpy()
    loss = -lengths_sum(y * np.log(np.maximum(p, 1e-15)), starts)
    top = ranks(p, starts, sizes, np.ones(len(d), dtype=bool))
    outcome = dict(races=len(starts), log_loss=float(loss.mean()),
                   race_brier=float(lengths_sum((p - y) ** 2, starts).mean()),
                   leader_strike=float(y[top].mean()), leader_expected=float(p[top].mean()))
    if bankroll:
        quote = d.quote.to_numpy()
        ev = p * (1 + .95 * (quote - 1)) - 1
        long = ranks(ev, starts, sizes, (quote >= 10) & (ev > 0))
        rows = d[["date", "quote", "win"]].copy()
        rows["profit"] = profit(quote, y.astype(bool))
        outcome.update(one_top_per_race=ret(rows.iloc[top]), positive_ev_roughie=ret(rows.iloc[long]))
        outcome["leader_by_year"] = {yr: ret(group) for yr, group in rows.iloc[top].groupby(rows.date.str[:4])}
        outcome["roughie_by_year"] = {yr: ret(group) for yr, group in rows.iloc[long].groupby(rows.date.str[:4])}
    return outcome, loss


def benchmark(d, starts, sizes):
    idx = ranks(d.market.to_numpy(), starts, sizes, np.ones(len(d), dtype=bool))
    selected = d.iloc[idx].copy()
    selected["profit"] = profit(selected.quote.to_numpy(), selected.win.to_numpy().astype(bool))
    selected["month"] = selected.date.str.slice(5, 7)
    selected["year"] = selected.date.str.slice(0, 4)
    selected["odds_band"] = pd.cut(selected.quote, BOUNDARIES, labels=BANDS, right=False)
    selected["distance_band"] = pd.cut(selected.distance, [0, 1201, 1601, 2001, np.inf], right=False)
    selected["field_band"] = pd.cut(selected.field_size, [2, 8, 12, np.inf], right=False)
    source_class = selected["class"].astype("string").fillna("").str.upper().str.strip()
    selected["class_group"] = np.select(
        [source_class.str.contains(r"MDN|MAIDEN"), source_class.str.contains(r"BM|BENCHMARK"),
         source_class.str.contains(r"LISTED|GROUP|^G[123]$"), source_class.str.contains(r"^CL|CLASS")],
        ["maiden", "benchmark", "stakes", "class"], default="other_or_unknown"
    )
    return {
        key: {str(value): dict(ret(rows), expected_wins=float(rows.market.sum()))
              for value, rows in selected.groupby(key, observed=True) if len(rows) >= 30}
        for key in ("odds_band", "state", "venue", "year", "month", "distance_band",
                    "field_band", "class_group")
    }


def observed_ranks(d, starts, sizes):
    p = d.market.to_numpy()
    ranked = d[["date", "race", "quote", "win", "bsp"]].copy()
    ranked["p"] = p
    ranked["profit"] = profit(ranked.quote.to_numpy(), ranked.win.to_numpy().astype(bool))
    ranked["band"] = pd.cut(ranked.quote, BOUNDARIES, labels=BANDS, right=False)
    # Average ranks keep tied market prices tied; half-ranks are a separate diagnostic.
    ranked["rank"] = ranked.groupby("race").quote.rank(method="min")
    out = {}
    for dim in ("band", "rank"):
        out[dim] = {str(k): dict(ret(rows), expected_wins=float(rows.p.sum()))
                    for k, rows in ranked.groupby(dim, observed=True) if len(rows) >= 30}
    bsp = ranked.loc[ranked.groupby("race").bsp.transform(lambda x: (x.gt(1) & np.isfinite(x)).all())].copy()
    bsp["profit"] = profit(bsp.bsp.to_numpy(), bsp.win.to_numpy().astype(bool))
    bsp["p"] = (1 / bsp.bsp) / (1 / bsp.bsp).groupby(bsp.race).transform("sum")
    bsp["band"] = pd.cut(bsp.bsp, BOUNDARIES, labels=BANDS, right=False)
    out["bsp_band"] = {str(k): dict(ret(rows), expected_wins=float(rows.p.sum()))
                       for k, rows in bsp.groupby("band", observed=True) if len(rows) >= 30}
    return out


def uncertainty(date, difference, budget):
    week = (pd.to_datetime(date) - pd.Timestamp("1970-01-01")).days // 7
    frame = pd.DataFrame(dict(week=week, delta=difference)).groupby("week").delta.agg(["sum", "count"])
    vals = frame.to_numpy()
    draws = np.random.default_rng(20261201).integers(len(vals), size=(10000, len(vals)))
    sums = vals[draws].sum(axis=1)
    alpha = .05 / (2 * budget)
    return np.quantile(sums[:, 0] / sums[:, 1], [alpha, 1 - alpha]).tolist()


def run(db):
    d, audit = load(db)
    h, identity = history(d)
    training = d.date.lt("2024-01-01").to_numpy()
    validation = d.date.between("2024-01-01", "2024-12-31").to_numpy()
    test = d.date.ge("2025-01-01").to_numpy()
    results = dict(database=audit, history=identity, feature_coverage={
        name: {"observed": int(h[name].notna().sum()),
               "missing_pct": float(h[name].isna().mean() * 100)} for name in COLS})
    mean = h.loc[training].mean()
    sd = h.loc[training].std().replace(0, 1)
    x = np.column_stack((((h - mean) / sd).fillna(0).clip(-12, 12), h.isna())).astype(np.float64)
    tests = {}
    for name, flag in (("2024_checkpoint", validation), ("2025_to_oct2026_replay", test)):
        part = d.loc[flag].copy().reset_index(drop=True)
        starts, sizes = race_indices(part)
        scores, losses = metrics(part, part.market.to_numpy(), starts, sizes, bankroll=True)
        tests[name] = (part, starts, sizes, scores, losses, flag)

    train_rows = d.loc[training]
    start_train, size_train = race_indices(train_rows)
    results["training_races"] = len(start_train)
    results["evaluation"] = {name: {"market": values[3]} for name, values in tests.items()}
    specs = {"form_only": ("form",), "market_all": tuple(BLOCKS)}
    specs.update({f"market_plus_{k}": (k,) for k in BLOCKS})
    specs.update({f"market_without_{k}": tuple(x for x in BLOCKS if x != k) for k in BLOCKS})
    results["coefficients"] = {}
    for name, blocks in specs.items():
        sel = [i for block in blocks for col in BLOCKS[block] for i in (COLS.index(col), len(COLS) + COLS.index(col))]
        features = [list(COLS + [f"{c}_missing" for c in COLS])[i] for i in sel]
        tx = x[training][:, sel]
        offset = np.zeros(len(tx)) if name == "form_only" else np.log(train_rows.market.to_numpy())
        coef = train(tx, train_rows.win.to_numpy(), offset, start_train, size_train)
        results["coefficients"][name] = dict(zip(features, coef.tolist()))
        for period, (part, starts, sizes, baseline, losses, flag) in tests.items():
            offset = np.zeros(len(part)) if name == "form_only" else np.log(part.market.to_numpy())
            prob = predict(offset, x[flag][:, sel], coef, starts, sizes)
            out, loss = metrics(part, prob, starts, sizes, bankroll=name in ("form_only", "market_all"))
            diff = loss - losses
            out["paired_log_loss_delta"] = float(diff.mean())
            out["familywise_95pct_interval"] = uncertainty(part.date.iloc[starts].to_numpy(), diff, 20)
            results["evaluation"][period][name] = out
    part, starts, sizes = tests["2025_to_oct2026_replay"][:3]
    results["market_favourite_breakdown_replay"] = benchmark(part, starts, sizes)
    results["all_runner_market_benchmarks_replay"] = observed_ranks(part, starts, sizes)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("database", type=Path)
    print(json.dumps(run(p.parse_args().database), indent=2, allow_nan=False))
