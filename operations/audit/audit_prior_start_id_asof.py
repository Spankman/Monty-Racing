"""Audit prior-start conflicts using earlier Australian exchange rows only."""
import argparse
import json
from pathlib import Path
import sqlite3

import pandas as pd


def audit(path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = pd.read_sql_query("""
            SELECT date, SELECTION_ID AS horse_id, SELECTION_NAME AS name,
                   DISTANCE AS distance, RACE_TYPE AS race_type
            FROM exchange_runner WHERE country = 'AU'
        """, db)
    rows["name"] = (rows.name.astype("string").str.casefold().str.strip()
                    .str.replace(r"\s*\([a-z]{2,3}\)$", "", regex=True)
                    .str.replace(r"[^a-z0-9]", "", regex=True))
    valid = rows.horse_id.notna() & rows.name.notna() & rows.name.ne("")
    observed = rows.loc[valid].copy()
    observed["day"] = pd.to_datetime(observed.date, format="%Y-%m-%d")
    named_day = (observed.groupby(["name", "day"], as_index=False)
                 .agg(name_rows=("horse_id", "size"), name_id=("horse_id", "first")))
    id_day = (observed.groupby(["horse_id", "day"], as_index=False)
              .agg(id_rows=("name", "size"), id_name=("name", "first"),
                   id_distance=("distance", "first")))
    for table, key, values in (
        (named_day, "name", ["day", "name_rows", "name_id"]),
        (id_day, "horse_id", ["day", "id_rows", "id_name", "id_distance"]),
    ):
        table.sort_values([key, "day"], inplace=True)
        table[["prior_" + column for column in values]] = table.groupby(key)[values].shift()
    joined = observed.merge(named_day, on=["name", "day"], validate="many_to_one")
    joined = joined.rename(columns={"prior_day": "prior_name_day"})
    joined = joined.merge(id_day, on=["horse_id", "day"], validate="many_to_one")
    prior_name_unique = joined.prior_name_rows.eq(1)
    prior_id_unique = joined.prior_id_rows.eq(1)
    unambiguous_today = joined.name_rows.eq(1) & joined.id_rows.eq(1)
    id_and_name_agree = (unambiguous_today & prior_name_unique & prior_id_unique
                         & joined.prior_name_day.eq(joined.prior_day)
                         & joined.prior_name_id.eq(joined.horse_id)
                         & joined.prior_id_name.eq(joined.name))
    other_id = unambiguous_today & prior_name_unique & joined.prior_name_id.ne(joined.horse_id)
    intervening = (unambiguous_today & prior_id_unique & other_id
                   & joined.prior_name_day.gt(joined.prior_day))
    distance = id_and_name_agree & joined.distance.gt(0) & joined.prior_id_distance.gt(0)
    assert joined.prior_day.dropna().lt(joined.loc[joined.prior_day.notna(), "day"]).all()
    assert joined.prior_name_day.dropna().lt(joined.loc[joined.prior_name_day.notna(), "day"]).all()
    return {
        "au_rows": len(rows),
        "valid_identity_rows": len(joined),
        "current_name_or_id_day_non_unique_rows": int((~unambiguous_today).sum()),
        "earlier_same_id_rows": int(joined.prior_day.notna().sum()),
        "earlier_same_name_rows": int(joined.prior_name_day.notna().sum()),
        "unique_latest_same_name_has_different_id": int(other_id.sum()),
        "unique_latest_same_name_different_id_no_prior_same_id": int(
            (other_id & joined.prior_day.isna()).sum()),
        "prior_same_id_predates_different_id_same_name": int(intervening.sum()),
        "same_id_and_same_name_agree_on_unique_prior_day": int(id_and_name_agree.sum()),
        "agreed_unique_prior_day_with_positive_distances": int(distance.sum()),
        "explicit_benchmark_label_rows": int(rows.race_type.str.contains(
            r"\b(?:bm|benchmark)\s*\d{2,3}\b", case=False, na=False).sum()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(audit(parser.parse_args().archive), indent=2))
