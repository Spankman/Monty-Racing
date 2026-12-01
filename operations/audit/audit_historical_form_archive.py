"""Audit owner-held archives; no HTTP acquisition or model changes."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

PREFIX = "monty_v6/"
EXPECTED_ARCHIVE = "77bdbd3812bbc2f7e763e206dbf285ca140d3a307b72a61b0c33a176ea32cc1a"


def key(values):
    return values.astype("string").str.lower().str.replace(r"[^a-z0-9]", "", regex=True)


def audit(archive, register_path):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != EXPECTED_ARCHIVE:
        raise ValueError("Unexpected retained archive")
    register = pd.read_csv(register_path)
    if len(register) != 55 or register.feature.nunique() != 55:
        raise ValueError("Unexpected feature register")
    with ZipFile(archive) as source:
        labels = pd.read_csv(source.open(PREFIX + "results/development_features.csv.gz"), compression="gzip",
                             dtype={"market_id": str})
        fields = pd.read_csv(source.open(PREFIX + "results/joined_development_runners.csv.gz"), compression="gzip",
                             dtype={"WIN_MARKET_ID": str, "SELECTION_ID": str})
        results = pd.read_csv(source.open(PREFIX + "sources/github_racing_data.csv"),
                              usecols=["Date", "Track", "Race Number", "Horse", "Finish Position"])
        tab = json.load(source.open(PREFIX + "sources/tab_old_detail.json"))

    left = labels[["date", "market_id", "runner", "outcome_y"]]
    right = fields[["date", "WIN_MARKET_ID", "SELECTION_NAME", "y"]]
    right.columns = left.columns
    if not left.equals(right) or not set(register.feature).issubset(labels.columns):
        raise ValueError("Archive features and field not aligned")
    au = fields.STATE_CODE.isin(["ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA"])
    fields = fields.loc[au].copy()
    labels = labels.loc[au]
    frame = labels[register.feature]
    summary = {
        "australian_runners": len(fields),
        "australian_races": int(fields.WIN_MARKET_ID.nunique()),
        "range": [fields.date.min(), fields.date.max()],
        "features": {
            name: {"populated": int(frame[name].notna().sum()),
                   "missing_pct": float(frame[name].isna().mean() * 100)}
            for name in register.feature
        },
        "retained_prior_starts": {
            "three_or_more": int(frame.observed_starts_log.ge(1.3862943611198904).sum()),
            "five_or_more": int(frame.observed_starts_log.ge(1.7917594692280547).sum()),
            "zero": int(frame.observed_starts_log.eq(0).sum()),
        },
    }
    fields["track_match"] = key(fields.TRACK)
    fields["horse_match"] = key(fields.SELECTION_NAME)
    fields["race_match"] = pd.to_numeric(fields.RACE_NO, errors="coerce")
    cols = ["date", "track_match", "race_match", "horse_match"]
    results = results.rename(columns={"Date": "date"})
    results["track_match"] = key(results.Track)
    results["horse_match"] = key(results.Horse)
    results["race_match"] = pd.to_numeric(results["Race Number"], errors="coerce")
    results["finish"] = pd.to_numeric(results["Finish Position"], errors="coerce")
    positions = results.dropna(subset=cols).groupby(cols, as_index=False).finish.agg(["min", "max", "count"])
    source_conflicts = int((positions["min"] != positions["max"]).where(positions["count"].gt(0), False).sum())
    positions["finish"] = positions["min"].where(positions["min"].eq(positions["max"]))
    valid_id = (~fields.duplicated(cols, keep=False)
                & fields.horse_match.notna() & fields.horse_match.ne(""))
    joined = fields.loc[valid_id].merge(positions[cols + ["finish"]], on=cols, how="left",
                                       validate="one_to_one")
    groups = joined.groupby("WIN_MARKET_ID")
    finished = groups.finish.agg(["size", "count", "nunique", "min", "max"])
    expected = fields.groupby("WIN_MARKET_ID").size()
    winners = joined.assign(position_winner=joined.finish.eq(1))
    agrees = winners.groupby("WIN_MARKET_ID").apply(
        lambda race: race.position_winner.eq(race.y.eq(1)).all(), include_groups=False
    )
    clean = (finished["size"].eq(expected) & finished["size"].eq(finished["count"])
             & finished["size"].eq(finished["nunique"]) & finished["min"].eq(1)
             & finished["max"].eq(finished["size"]) & agrees)
    by_month = joined.loc[joined.WIN_MARKET_ID.isin(clean[clean].index)].groupby(
        joined.date.str.slice(0, 7)).WIN_MARKET_ID.nunique()
    summary["finish_order_audit"] = dict(
        source_rows=len(results), conflicting_numeric_identity_keys=source_conflicts,
        archive_ambiguous_runner_rows=int((~valid_id).sum()),
        matched_numeric_runner_positions=int(joined.finish.notna().sum()),
        complete_unambiguous_races=int(clean.sum()), by_month=by_month.to_dict(),
    )

    meeting = tab["meeting"]
    race = fields.loc[fields.date.eq(meeting["meetingDate"])
                      & fields.STATE_CODE.eq(meeting["location"])
                      & fields.track_match.eq(key(pd.Series([meeting["meetingName"]])).iloc[0])
                      & fields.race_match.eq(tab["raceNumber"])].copy()
    provider_numbers = {int(row["runnerNumber"]): row for row in tab["runners"]
                        if row.get("finishingPosition") is not None
                        and float(row["finishingPosition"]) > 0}
    matches = sum(
        number in provider_numbers and key(pd.Series([provider_numbers[number]["runnerName"]])).iloc[0] == horse
        for number, horse in zip(race.TAB_NUMBER, race.horse_match)
    )
    scratched = {int(row["runnerNumber"]) for row in tab["scratchings"]}
    active = {int(row["runnerNumber"]): row["runnerName"] for row in tab["runners"]
              if int(row["runnerNumber"]) not in scratched}
    active_matches = sum(number in active and key(pd.Series([active[number]])).iloc[0] == horse
                         for number, horse in zip(race.TAB_NUMBER, race.horse_match))
    pool_names = {"Quinella", "Trifecta", "FirstFour"}
    summary["retained_tab_settlement_sample"] = {
        "date": meeting["meetingDate"], "venue": meeting["meetingName"], "race": tab["raceNumber"],
        "win_markets_matched": int(race.WIN_MARKET_ID.nunique()), "archive_active_runners": len(race),
        "active_tab_number_and_name_matches": int(active_matches),
        "ordered_tab_number_and_name_matches": int(matches), "tab_finished_runners": len(provider_numbers),
        "top_four_published_groups": len(tab["results"]), "scratchings": len(tab["scratchings"]),
        "settled_pools": sorted(d["wageringProduct"] for d in tab["dividends"]
                                if d["wageringProduct"] in pool_names and d["poolStatusCode"] == "Paying"
                                and all(float(row["amount"]) > 0 for row in d["poolDividends"])),
    }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("register", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive, args.register), indent=2, allow_nan=False))
