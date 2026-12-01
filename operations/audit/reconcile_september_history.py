"""Read-only September reconciliation. Inputs are the original PE and Betfair files."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SOURCES = (
    "c07364381341bf7d1f1c6f29fd40fd0b984d87d95507b1ad75c336e575a7ee60",
    "0f617ead2a413a0b706b8070af299c7dfc2d9bd8ae46bc5955280a2f96f035f1",
)
ZONES = {"ACT": "Australia/Sydney", "NSW": "Australia/Sydney", "NT": "Australia/Darwin",
         "QLD": "Australia/Brisbane", "SA": "Australia/Adelaide", "TAS": "Australia/Hobart",
         "VIC": "Australia/Melbourne", "WA": "Australia/Perth"}


def normalized(series):
    return (series.astype("string").str.lower().str.replace(r"\s*\([a-z]{2,3}\)$", "", regex=True)
            .str.replace(r"[^a-z0-9]", "", regex=True))


def inputs(archive, exchange):
    for path, digest in zip((archive, exchange), SOURCES):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected source digest: {path.name}")
    p = pd.read_csv(archive)
    b = pd.read_csv(exchange, dtype={"WIN_MARKET_ID": str, "SELECTION_ID": str}, low_memory=False)
    p = p.loc[p.country.eq("AU") & p.category.eq("horse")].copy()
    b = b.loc[b.STATE_CODE.isin(ZONES) & b.RACING_TYPE.eq("Thoroughbred")].copy()
    keys = ["race_id", "runner_key"]
    relevant = ["runner_number", "horse_ref", "meeting_date_aet", "finish_position"]
    b_before = len(b)
    b = b.drop_duplicates()
    b_exact_duplicates = b_before - len(b)
    duplicate_markets = b.loc[b.duplicated(["WIN_MARKET_ID", "SELECTION_ID"], keep=False), "WIN_MARKET_ID"].unique()
    b = b.loc[~b.WIN_MARKET_ID.isin(duplicate_markets)].copy()
    if p.duplicated(keys + ["bookmaker_key"]).any():
        raise ValueError("Duplicate PuntersEdge runner/source")
    conflicts = p.groupby(keys)[relevant].nunique().gt(1).any(axis=1)
    bad_races = conflicts.loc[conflicts].index.get_level_values("race_id").unique()
    p = p.loc[~p.race_id.isin(bad_races)].copy()
    p["venue_key"] = normalized(p.venue)
    p["horse_key"] = p.horse_ref.str.removeprefix("pe:")
    p["book_pair"] = (p.open_is_baseline & p.open_win_price.gt(1) & p.close_win_price.gt(1)
                     & p.close_secs_to_jump.between(60, 300) & p.open_secs_to_jump.gt(p.close_secs_to_jump))
    b["venue_key"] = normalized(b.TRACK)
    b["horse_key"] = normalized(b.SELECTION_NAME)
    return p, b, len(bad_races), b_exact_duplicates, len(duplicate_markets)


def audit(archive, exchange, private_history=None):
    p, b, quarantined, duplicates, ambiguous = inputs(archive, exchange)
    counts = Counter()
    history_rows = []
    time_gaps = []
    fixtures = {}
    fields = p.groupby("race_id").runner_key.nunique()
    complete = p.groupby(["race_id", "bookmaker_key"]).book_pair.sum()
    candidate = set(complete[complete.eq(complete.index.get_level_values("race_id").map(fields))].index
                    .get_level_values("race_id"))
    b_slots = {key: rows for key, rows in b.groupby(["LOCAL_MEETING_DATE", "venue_key", "RACE_NO"])}
    p_slots = p.groupby(["meeting_date_aet", "venue_key", "race_number"])
    for slot, books in p_slots:
        if books.race_id.nunique() != 1:
            counts["duplicate_or_ambiguous_provider_slots"] += 1
            continue
        exchange_rows = b_slots.get(slot)
        if exchange_rows is None:
            counts["absent_exact_venue_date_race"] += 1
            continue
        if exchange_rows.WIN_MARKET_ID.nunique() != 1 or exchange_rows.STATE_CODE.nunique() != 1:
            counts["ambiguous_exchange_slots"] += 1
            continue
        runners = books.groupby("runner_key", as_index=False).first()
        bf = exchange_rows.set_index("TAB_NUMBER")
        if (runners.runner_number.duplicated().any() or not bf.index.is_unique
                or runners.horse_key.isna().any() or bf.horse_key.isna().any()
                or set(runners.runner_number) != set(bf.index)
                or any(bf.at[row.runner_number, "horse_key"] != row.horse_key for row in runners.itertuples())):
            counts["field_or_runner_mismatch"] += 1
            continue
        counts["exact_field_joins"] += 1
        pe_winner = set(runners.loc[runners.finish_position.eq(1), "runner_number"])
        bf_winner = set(bf.index[bf.WIN_RESULT.eq("WINNER")])
        if len(pe_winner) != 1 or pe_winner != bf_winner:
            counts["missing_tied_or_conflicting_winners"] += 1
            continue
        start = pd.Timestamp(runners.start_time.iloc[0])
        try:
            scheduled = pd.Timestamp(f"{slot[0]} {bf.SCHEDULED_RACE_TIME.iloc[0]}").tz_localize(
                ZONES[bf.STATE_CODE.iloc[0]])
        except (ValueError, TypeError, KeyError):
            counts["unverified_exchange_schedule"] += 1
            continue
        gap = abs((start - scheduled).total_seconds())
        time_gaps.append(gap)
        if gap > 300:
            counts["scheduled_start_difference_over_5m"] += 1
            continue
        counts["matched_fields_winners_and_schedule"] += 1
        counts["matched_pre_freeze_market_candidates"] += int(runners.race_id.iloc[0] in candidate)
        offered = bf.BEST_AVAIL_BACK_AT_SCHEDULED_OFF
        favourite = set()
        if offered.notna().all() and np.isfinite(offered).all() and offered.gt(1).all():
            favourite = set(bf.index[offered.eq(offered.min())])
        counts["complete_exchange_quote_with_unique_favourite"] += int(len(favourite) == 1)
        for row in runners.itertuples():
            history_rows.append(dict(horse=row.horse_key, date=slot[0], race_id=row.race_id,
                market_id=bf.WIN_MARKET_ID.iloc[0], selection=bf.at[row.runner_number, "SELECTION_ID"],
                venue=slot[1], number=int(row.runner_number), finish=row.finish_position,
                distance=bf.at[row.runner_number, 'DISTANCE'],
                winner=row.runner_number in pe_winner,
                favourite=row.runner_number in favourite if len(favourite) == 1 else None))
        if slot[:2] == ("2026-09-30", "doomben") and slot[2] in (1, 2):
            numbered = runners.dropna(subset=["finish_position"]).sort_values("finish_position").runner_number
            fixtures[str(slot[2])] = dict(field_size=len(runners), top_four=numbered.head(4).tolist(),
                full_order=len(numbered) == len(runners),
                matching_tabtouch_top_four=numbered.head(4).tolist() == {1:[1,6,8,4],2:[3,6,1,5]}[slot[2]])

    history = pd.DataFrame(history_rows).sort_values(["date", "race_id", "horse"])
    # Audit candidate prior-day input support only. Same-day results are held back.
    start_history = defaultdict(list)
    features = Counter()
    historical_inputs = []
    for day, rows in history.groupby("date"):
        for row in rows.itertuples():
            prior = start_history[(row.horse, row.selection)]
            features["has_prior_matched_day"] += int(bool(prior))
            features["has_last_three_matched"] += int(len(prior) >= 3)
            features["has_last_five_matched"] += int(len(prior) >= 5)
            previous = prior[-1:] if prior and (len(prior) == 1 or prior[-1].date != prior[-2].date) else []
            last_fav = previous[0].favourite if previous else None
            beaten = last_fav and not previous[0].winner if last_fav is not None else None
            if last_fav is not None:
                features["last_start_favourite_known"] += 1
                features["beaten_last_start_favourite"] += int(beaten)
            distance_change = float(row.distance - previous[0].distance) if (previous
                               and pd.notna(row.distance) and pd.notna(previous[0].distance)) else None
            features["previous_distance_known"] += int(distance_change is not None)
            historical_inputs.append(dict(
                race_id=row.race_id, market_id=row.market_id, selection_id=row.selection,
                date=day, matched_prior_starts=len(prior),
                matched_prior_wins=sum(old.winner for old in prior),
                prior_runs_at_venue=sum(old.venue == row.venue for old in prior),
                last_three_wins=sum(old.winner for old in prior[-3:]) if len(prior) >= 3 else None,
                last_five_wins=sum(old.winner for old in prior[-5:]) if len(prior) >= 5 else None,
                prior_day_favourite=last_fav, prior_day_beaten_favourite=beaten,
                distance_change_metres=distance_change,
            ))
        for row in rows.itertuples():
            start_history[(row.horse, row.selection)].append(row)
    if private_history:
        pd.DataFrame(historical_inputs).to_csv(private_history, index=False)
    return {
        "excluded_cross_book_identity_races": quarantined,
        "betfair_exact_duplicate_rows_removed": duplicates,
        "betfair_duplicate_selection_markets_quarantined": ambiguous,
        "betfair_au_thoroughbred_runners": len(b),
        "betfair_au_thoroughbred_win_markets": int(b.WIN_MARKET_ID.nunique()),
        "matched_rows": len(history), "reconciliation_counts": dict(counts),
        "candidate_prior_day_features": dict(features),
        "matched_races_on_22_to_29_september": int(
            history.loc[history.date.between("2026-09-22", "2026-09-29"), "race_id"].nunique()
        ),
        "maximum_schedule_gap_before_quarantine_seconds": max(time_gaps) if time_gaps else None,
        "doomben_settlement_fixtures": fixtures,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("puntersedge_csv", type=Path)
    parser.add_argument("betfair_csv", type=Path)
    parser.add_argument("--private-history", type=Path, help="Optional personal-use prior-day research CSV")
    args = parser.parse_args()
    print(json.dumps(audit(args.puntersedge_csv, args.betfair_csv, args.private_history), indent=2, allow_nan=False))
