"""Audit PuntersEdge Australian racing closing-line sample, September 2026.3 (CC BY 4.0)."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

DIGEST = "c07364381341bf7d1f1c6f29fd40fd0b984d87d95507b1ad75c336e575a7ee60"


def audit(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Wrong September release checksum")
    data = pd.read_csv(source)
    horses = data.loc[data.country.eq("AU") & data.category.eq("horse")].copy()
    runner_key = ["race_id", "runner_key"]
    if horses.duplicated(runner_key + ["bookmaker_key"]).any():
        raise ValueError("Duplicate bookmaker runner identities")
    original_rows = len(horses)
    ids = ["runner_number", "horse_ref", "meeting_date_aet", "finish_position"]
    conflicts = horses.groupby(runner_key)[ids].nunique().gt(1)
    bad_races = conflicts.loc[conflicts.any(axis=1)].index.get_level_values("race_id").unique()
    horses = horses.loc[~horses.race_id.isin(bad_races)].copy()
    starters = horses.groupby(runner_key).agg(
        horse_ref=("horse_ref", "first"), date=("meeting_date_aet", "first"),
        finish=("finish_position", "first"), result_status=("result_status", "first"))
    ranks = starters.groupby("race_id").finish.agg(["size", "count", "nunique", "min", "max"])
    full = (ranks["count"].eq(ranks["size"]) & ranks["nunique"].eq(ranks["size"])
            & ranks["min"].eq(1) & ranks["max"].eq(ranks["size"]))
    official_winner = starters.finish.eq(1).groupby("race_id").sum().eq(1)
    close_ok = horses.close_win_price.gt(1) & horses.close_secs_to_jump.between(60, 300)
    pair_ok = (close_ok & horses.open_win_price.gt(1) & horses.open_is_baseline
               & horses.open_secs_to_jump.gt(horses.close_secs_to_jump))
    expected = horses.race_id.map(ranks["size"])
    complete_close = (close_ok.groupby([horses.race_id, horses.bookmaker_key]).transform("sum") == expected)
    complete_pair = (pair_ok.groupby([horses.race_id, horses.bookmaker_key]).transform("sum") == expected)
    horse_day = starters.dropna(subset=["horse_ref"]).groupby(["horse_ref", "date"]).size().rename("starts")
    previous = (horse_day.groupby("horse_ref").cumsum() - horse_day).rename("prior")
    starts = starters.join(previous, on=["horse_ref", "date"])
    return {
        "source_rows": len(data), "au_thoroughbred_book_runner_rows": original_rows,
        "conflicting_runner_keys_by_field": conflicts.sum().to_dict(),
        "quarantined_races": len(bad_races), "usable_book_runner_rows": len(horses),
        "race_ids": int(horses.race_id.nunique()), "observed_race_runners": len(starters),
        "date_range": [horses.meeting_date_aet.min(), horses.meeting_date_aet.max()],
        "distinct_name_based_horse_refs": int(starters.horse_ref.nunique()),
        "observed_runners_without_finishing_position": int(starters.finish.isna().sum()),
        "races_with_exactly_one_position_1": int(official_winner.sum()),
        "contiguous_finish_orders_among_observed_runners": int(full.sum()),
        "contiguous_finish_orders_on_or_after_14_september": int(
            full[starters.groupby("race_id").date.min().ge("2026-09-14")].sum()
        ),
        "book_runner_valid_baseline_pairs_before_t_minus_60": int(pair_ok.sum()),
        "races_with_observed_union_covered_by_a_single_pre_freeze_book": int(
            horses.loc[complete_close, "race_id"].nunique()
        ),
        "races_with_observed_union_covered_by_a_single_baseline_pair_book": int(
            horses.loc[complete_pair, "race_id"].nunique()
        ),
        "races_with_baseline_pair_and_unique_winner": int(
            horses.loc[complete_pair & horses.race_id.map(official_winner), "race_id"].nunique()
        ),
        "runners_with_three_prior_day_starts_in_release": int(starts.prior.ge(3).sum()),
        "runners_with_five_prior_day_starts_in_release": int(starts.prior.ge(5).sum()),
        "same_name_references_with_multiple_rows_on_same_day": int(horse_day.gt(1).sum()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    print(json.dumps(audit(parser.parse_args().source), indent=2, allow_nan=False))
