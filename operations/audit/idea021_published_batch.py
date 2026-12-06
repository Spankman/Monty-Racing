"""Offline IDEA-021 public rule proxies. Fixed definitions, no fitting."""
import argparse
import json
import sqlite3
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from historical_predictive_replay import load, observations, race_indices, ranks

TRACKS = {"ASCOT", "CAULFIELD", "DOOMBEN", "EAGLE FARM", "FLEMINGTON", "GOLD COAST",
          "MOONEE VALLEY", "MORPHETTVILLE", "RANDWICK", "ROSEHILL"}


def normal(series):
    return series.astype("string").str.lower().str.replace(r"[^a-z0-9]", "", regex=True)


def enrich(data, db, checkpoint):
    with sqlite3.connect(f"file:{db.resolve()}?mode=ro", uri=True) as connection:
        place = pd.read_sql_query("""
            SELECT CAST(WIN_MARKET_ID AS TEXT) race_key, SELECTION_ID horse,
                   RACE_NO number, PLACE_MARKET_ID place_id, PLACE_RESULT place_result
            FROM exchange_runner WHERE country = 'AU'
        """, connection)
    data["race_key"] = data.race.astype(str)
    place = place.loc[~place.duplicated(["race_key", "horse"], keep=False)]
    data = data.merge(place, on=["race_key", "horse"], how="left", sort=False, validate="one_to_one")
    ix, size = race_indices(data)
    place_win = data.place_result.eq("WINNER").to_numpy()
    place_valid = data.place_result.isin(["WINNER", "LOSER"]).to_numpy() & data.place_id.notna().to_numpy()
    place_valid &= ~data.win.eq(1).to_numpy() | place_win
    place_pop = data.groupby("race").place_id.transform("nunique").eq(1).to_numpy()[ix]
    supported = ((np.add.reduceat(place_win, ix) == 3)
                 & (np.add.reduceat(place_valid, ix) == size) & (size >= 5) & place_pop)
    known_place = np.repeat(supported, size)
    with ZipFile(checkpoint) as archive, archive.open("monty_v6/sources/github_racing_data.csv") as source:
        ext = pd.read_csv(source, usecols=["Date", "Track", "Race Number", "Horse", "Finish Position"])
    ext = ext.rename(columns={"Date": "date", "Race Number": "number"})
    ext["venue_key"], ext["horse_key"] = normal(ext.Track), normal(ext.Horse)
    ext["position"] = pd.to_numeric(ext["Finish Position"], errors="coerce")
    data["venue_key"], data["horse_key"] = normal(data.venue), normal(data.name)
    keys = ["date", "number", "venue_key", "horse_key"]
    mapped = ext.dropna(subset=keys + ["position"]).groupby(keys).position.agg(["min", "max"])
    mapped = mapped.loc[mapped["min"].eq(mapped["max"]), ["min"]].rename(columns={"min": "position"})
    candidate = data[keys].join(mapped, on=keys).position
    size_rows = np.repeat(size, size)
    valid = candidate.ge(1) & candidate.le(size_rows) & candidate.mod(1).eq(0)
    valid &= candidate.eq(1).eq(data.win.eq(1))
    valid &= ~known_place | candidate.le(3).eq(place_win)
    valid &= ~data.duplicated(keys, keep=False)
    # A runner position source is usable only when its race also matches a unique winner.
    confirmed = np.add.reduceat((valid & candidate.eq(1)).to_numpy(), ix) == 1
    exact = candidate.where(valid & np.repeat(confirmed, size)).to_numpy()
    top3 = np.where(known_place, place_win.astype(float), np.nan)
    top3 = np.where(np.isfinite(exact), exact <= 3, top3)
    top3 = np.where(data.win.eq(1), 1, top3)
    exact = np.where(data.win.eq(1), 1, exact)
    return data, exact, top3, int(supported.sum()), int(np.sum(valid & np.repeat(confirmed, size)))


def build(data, exact, top3):
    ix, size = race_indices(data)
    days, wins, quotes = (data[c].to_numpy() for c in ("day", "win", "quote"))
    names = data.name.astype("string").str.casefold().str.strip().fillna("")
    identity = (names.ne("") & names.groupby(data.horse).transform("nunique").eq(1)
                & ~data.duplicated(["horse", "date"], keep=False)).to_numpy()
    horse = pd.factorize(data.horse)[0]
    ordered, end, start, cumulative_wins, _ = observations(data, horse, identity)
    starts = end - start
    previous = [ordered[np.maximum(0, end - lag)] for lag in range(1, 5)]
    last = previous[0]
    has_last = identity & (starts >= 1)
    since = days - days[last]
    season = data.date.str[:4].astype(int).to_numpy() - (data.date.str[5:7].astype(int).to_numpy() < 8)
    has_season = [identity & (starts > lag) & (season == season[index])
                  for lag, index in enumerate(previous)]
    venue = data.venue.astype("string").str.upper().fillna("").to_numpy()
    distance = data.distance.to_numpy()
    known_trip = np.isfinite(distance) & (distance > 0)

    def past_context(context, valid):
        key = pd.factorize(pd.MultiIndex.from_arrays([data.horse, *context]))[0]
        _, right, left, successes, _ = observations(data, key, identity & valid)
        return successes[right] - successes[left], right - left

    venue_wins, venue_starts = past_context([venue], venue != "")
    distance_wins, _ = past_context([distance], known_trip)
    joint_wins, _ = past_context([venue, distance], (venue != "") & known_trip)
    past_total_wins = cumulative_wins[end] - cumulative_wins[start]
    favourite = data.fav.to_numpy()
    strictly_clear_top_three_price = (
        data.groupby("race").quote.rank(method="max", ascending=True).le(3).to_numpy()
    )
    def past_total(values):
        cs = np.r_[0, np.cumsum(values[ordered])]
        return cs[end] - cs[start]

    masks = {}
    policies = {}
    def rule(name, flags, choice="first"):
        masks[name] = flags
        policies[name] = choice

    rule("Stewart_same_track_last_winner", has_last & (wins[last] == 1)
         & (venue == venue[last]) & np.isin(venue, list(TRACKS)), "all")
    rule("Stewart_Flemington_80pct_placed", has_last & (starts > 0) & (top3[last] == 0)
         & (past_total(np.isfinite(top3)) == starts) & (past_total(top3 == 1) >= .8 * starts), "all")
    rule("Free_PDF_1_quick_return_previous_market_top3", has_last & (since <= 14)
         & (top3[last] == 0) & strictly_clear_top_three_price[last], "all")
    rule("Free_PDF_3_all_observed_wins_at_course", identity & (venue_wins > 0)
         & (venue_wins == past_total_wins), "all")
    half_favourite = (has_last & (past_total(np.isfinite(favourite)) == starts)
                      & (past_total(favourite == 1) >= .5 * starts))
    rule("Free_PDF_5_favourite_half_observed_starts", half_favourite, "all")
    race_class = data["class"].str.casefold().to_numpy()
    rule("Web_promising_horse", has_last & (wins[last] == 1) & (since <= 15) & (starts <= 10), "all")
    rule("Web_75pct_observed_win_rate", has_last & (wins[last] == 1)
         & (past_total_wins >= 3) & (past_total_wins >= .75 * starts), "all")
    rule("Web_50pct_win_rate_after_Group_1", has_last & (race_class[last] == "grp1")
         & (past_total_wins >= .5 * starts), "all")
    rule("Web_all_wins_here_returns_from_elsewhere", has_last & (venue_wins > 0)
         & (venue_wins == past_total_wins) & (venue != venue[last]), "all")
    rule("Web_last_winner_unbeaten_here", has_last & (wins[last] == 1)
         & (venue_wins > 0) & (venue_wins == venue_starts), "all")
    rule("Web_seven_day_second", has_last & (since <= 7) & (exact[last] == 2), "all")
    rule("Web_last_start_favourite_plus_half_observed_starts",
         half_favourite & (favourite[last] == 1), "all")
    group_observed = identity & (race_class == "grp1")
    _, group_end, group_start, _, _ = observations(data, pd.factorize(
        pd.MultiIndex.from_arrays([data.horse, season]))[0], group_observed)
    rule("Web_Class_Horse_Group_1_this_season", has_last & (since <= 15)
         & (group_end > group_start), "all")
    rule("Web_two_places", identity & (starts >= 2) & (since <= 14) & (wins[last] == 0)
         & (wins[previous[1]] == 0) & (top3[last] == 1) & (top3[previous[1]] == 1), "all")
    beaten = has_last & (favourite[last] == 1) & (wins[last] == 0)
    rule("Free_PDF_6_beaten_favourite_course_and_distance", beaten & known_trip
         & (joint_wins > 0))
    recent = np.maximum.reduceat(np.where(beaten & has_season[0], days[last], -1), ix)
    rule("Web_most_recent_beaten_favourite", beaten & has_season[0]
         & (days[last] == np.repeat(recent, size)))
    double = has_season[1] & (wins[last] == 1) & (wins[previous[1]] == 1)
    recent = np.maximum.reduceat(np.where(double, days[last], -1), ix)
    rule("Web_two_consecutive_wins", double & (days[last] == np.repeat(recent, size)))
    sole = has_season[0] & (wins[last] == 1)
    full_last = np.add.reduceat(has_last, ix) == size
    rule("Scribd_44_Dream_sole_last_start_winner_component",
         sole & np.repeat((np.add.reduceat(sole, ix) == 1) & full_last, size))
    outsider = data["class"].str.casefold().eq("hcap").to_numpy()
    outsider &= np.repeat((size >= 4) & (size <= 8), size)
    longest = np.maximum.reduceat(quotes, ix)
    rule("Scribd_39_Winning_Outsider_flat_stakes", outsider & (quotes == np.repeat(longest, size)))

    def bounds(points, count, same_season):
        table = np.array([0, *points, 0, 0], dtype=float)
        lower, upper = np.zeros(len(data)), np.zeros(len(data))
        for lag, index in enumerate(previous[:count]):
            observed = has_season[lag] if same_season else identity & (starts > lag)
            finish = exact[index]
            paid = top3[index]
            value = table[np.clip(np.nan_to_num(finish, nan=0).astype(int), 0, len(table) - 1)]
            # A three-place market tells us whether the horse was in the first three.
            lo = np.where(np.isfinite(finish), value, np.where(paid == 1, table[3], 0))
            hi = np.where(np.isfinite(finish), value,
                          np.where(paid == 1, table[2], np.where(paid == 0, table[4], table[2])))
            lower += np.where(observed, lo, 0) * (count - lag if points == [3, 2, 1, 0] else 1)
            upper += np.where(observed, hi, 0) * (count - lag if points == [3, 2, 1, 0] else 1)
        return lower, upper

    def certain_leader(lower, upper):
        # Admit a runner only when it beats every other runner's best possible
        # score. Unresolved rating ties are left unselected.
        best = np.maximum.reduceat(lower, ix)
        possible = upper >= np.repeat(best, size)
        return np.repeat(full_last, size) & possible & (lower == np.repeat(best, size)) & (lower > 0) & np.repeat(
            np.add.reduceat(possible, ix) == 1, size)

    fine_low, fine_high = bounds([5, 3, 2, 1], 2, True)
    c_and_d = np.select([joint_wins > 0, (venue_wins > 0) & (distance_wins > 0),
                         distance_wins > 0, venue_wins > 0], [3, 3, 2, 1], 0)
    fine_low += c_and_d
    fine_high += c_and_d
    fine = certain_leader(fine_low, fine_high)
    rule("Scribd_13_Fine_Form_clear_leader", fine)
    rule("Scribd_13_Fine_Form_maximum_score_variant", fine & (fine_low == 13))
    ctl, ctu = bounds([3, 2, 1, 0], 3, False)
    rule("Scribd_9_Curtis_clear_leader", certain_leader(ctl, ctu) & (starts >= 3))
    clear65, max65 = bounds([20, 15, 10, 5], 4, True)
    rule("Web_65plus_Australian_clear_leader_transfer",
         certain_leader(clear65, max65) & has_season[3] & (clear65 >= 65))
    last_three = np.stack(previous[:3])
    finishes = exact[last_three]
    proven_second = (finishes == 2).any(axis=0)
    possible_second = (np.isnan(finishes) & (top3[last_three] != 0)).any(axis=0)
    prior_win_count = wins[last_three].sum(axis=0)
    enough_history = identity & (starts >= 3)
    definite = enough_history & ((prior_win_count == 3) | ((prior_win_count > 0) & proven_second))
    possible = (enough_history & ((prior_win_count == 3)
                | ((prior_win_count > 0) & (proven_second | possible_second)))) | ~enough_history
    exact_pair = (np.add.reduceat(definite, ix) == 2) & (np.add.reduceat(possible, ix) == 2)
    rule("Scribd_43_Amazing_Secret_confirmed_pair_flat_stakes",
         definite & np.repeat(exact_pair, size), "all")
    return masks, policies


def race_profit(selected, quotes, win, index):
    staked = np.add.reduceat(selected, index)
    gross = np.add.reduceat(np.where(selected & win, quotes, 0), index) - staked
    return gross - .05 * np.maximum(0, gross)


def assess(data, masks, policies, lo, hi):
    part_mask = data.date.ge(lo) & data.date.lt(hi)
    part = data.loc[part_mask]
    ix, size = race_indices(part)
    market, quote, bsp = (part[c].to_numpy() for c in ("market", "quote", "bsp"))
    win = part.win.eq(1).to_numpy()
    eligible = ((np.add.reduceat(1 / quote, ix) >= 1)
                & (np.add.reduceat((np.isfinite(bsp) & (bsp > 1)).astype(int), ix) == size)
                & (np.add.reduceat(part["class"].str.casefold().isin(["hrd", "stpl"]).to_numpy(), ix) == 0))
    groups = np.repeat(np.arange(len(ix)), size)
    order = np.lexsort((np.arange(len(part)), -market, groups))
    market_rank = np.empty_like(order)
    market_rank[order] = np.arange(len(order)) - np.repeat(ix, size) + 1
    dates = part.date.to_numpy()[ix]
    result = {}
    for name, mask in masks.items():
        flags = mask[part_mask] & np.repeat(eligible, size)
        if policies[name] == "first":
            picks = ranks(market, ix, size, flags)
            selected = np.zeros(len(part), dtype=bool)
            selected[picks] = True
        else:
            selected = flags
        stakes = np.add.reduceat(selected, ix)
        match = stakes > 0
        total = int(stakes.sum())
        if not total:
            result[name] = {"stakes": 0}
            continue
        base = market_rank <= np.repeat(stakes, size)
        if not np.array_equal(stakes, np.add.reduceat(base, ix)):
            raise ValueError("Mismatched stakes")
        outcomes = race_profit(selected, bsp, win, ix)
        matched_outcomes = race_profit(base, bsp, win, ix)
        day = pd.DataFrame({"date": dates[match], "delta": (outcomes - matched_outcomes)[match],
                            "n": stakes[match]}).groupby("date").sum().to_numpy()
        rng = np.random.default_rng(210612)
        samples = day[rng.integers(0, len(day), (6000, len(day)))].sum(axis=1)
        boot = samples[:, 0] / samples[:, 1]
        q = .025 / len(masks)
        result[name] = {
            "races": int(match.sum()), "stakes": total,
            "wins": int((selected & win).sum()), "expected_wins_market": float(market[selected].sum()),
            "favourite_wins": int((base & win).sum()),
            "bsp_roi": float(outcomes.sum() / total), "market_bsp_roi": float(matched_outcomes.sum() / total),
            "quoted_roi_diagnostic": float(race_profit(selected, quote, win, ix).sum() / total),
            "market_quoted_roi_diagnostic": float(race_profit(base, quote, win, ix).sum() / total),
            "paired_bsp_roi_95pct_day": np.quantile(boot, [.025, .975]).tolist(),
            "paired_bsp_roi_95pct_family": np.quantile(boot, [q, 1-q]).tolist(),
        }
    return {"eligible_races": int(eligible.sum()), "systems": result}


def run(db, archive):
    data, meta = load(db)
    data, exact, top3, place_races, joined_rows = enrich(data, db, archive)
    masks, policies = build(data, exact, top3)
    return {"integrity": meta["integrity"], "exact_join_rows": joined_rows,
            "three_place_market_races": place_races,
            "periods": {label: assess(data, masks, policies, low, high) for label, low, high in
                        [("2024", "2024-01-01", "2025-01-01"),
                         ("2025_to_2026_october", "2025-01-01", "2026-11-01")]}}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("db", type=Path)
    p.add_argument("archive", type=Path)
    args = p.parse_args()
    print(json.dumps(run(args.db, args.archive), indent=2, allow_nan=False))
