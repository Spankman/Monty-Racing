"""Measure archived identity and feature support without using future starts."""
import argparse
import json
from pathlib import Path
import sqlite3

import pandas as pd


def audit(db):
    with sqlite3.connect(f"file:{db.resolve()}?mode=ro", uri=True) as connection:
        data = pd.read_sql_query("""
            SELECT date, WIN_MARKET_ID AS race, SELECTION_ID AS id, SELECTION_NAME AS name,
                   DISTANCE AS trip, TRACK AS venue, RACE_TYPE AS class,
                   WIN_RESULT AS result, BEST_AVAIL_BACK_AT_SCHEDULED_OFF AS price
            FROM exchange_runner WHERE country='AU'
        """, connection)
    data["name"] = (data.name.astype("string").str.casefold().str.strip()
                   .str.replace(r"\s*\([a-z]{2,3}\)$", "", regex=True)
                   .str.replace(r"[^a-z0-9]", "", regex=True))
    variants = data.groupby("id").name.nunique()
    aliases = data.groupby("name").id.nunique()
    conflicts = (data.id.map(variants).ne(1) | data.name.map(aliases).ne(1)
                 | data.name.isna() | data.name.eq("")
                 | data.duplicated(["id", "date"], keep=False))
    data = data.assign(conflict=conflicts).sort_values(["id", "date", "race"]).reset_index(drop=True)
    # Taint a horse-day instead of falling back to a further-back start.
    # Leave Tuesday never able to see Tuesday results, including conflicted rows.
    data["usable"] = ~data.conflict & data.result.isin(["WINNER", "LOSER"])
    data["day"] = pd.to_datetime(data.date)
    clean = data.drop_duplicates(["id", "date"], keep="first").copy()
    g = clean.groupby("id", sort=False)
    def lag(series, periods=1):
        return series.groupby(clean.id, sort=False).shift(periods)

    previous = lag(clean.usable).eq(True)
    last3 = previous & lag(clean.usable, 2).eq(True) & lag(clean.usable, 3).eq(True)
    last5 = last3 & lag(clean.usable, 4).eq(True) & lag(clean.usable, 5).eq(True)
    trip = clean.trip.gt(0) & lag(clean.trip).gt(0) & previous
    return {
        "au_rows": len(data), "unique_exchange_ids": int(data.id.nunique()),
        "folded_name_keys_with_multiple_ids": int(aliases.gt(1).sum()),
        "exchange_ids_with_multiple_folded_names": int(variants.gt(1).sum()),
        "ambiguous_or_repeated_day_rows": int(conflicts.sum()),
        "three_previous_usable_rows": int((clean.usable & last3).sum()),
        "five_previous_usable_rows": int((clean.usable & last5).sum()),
        "one_previous_usable_row": int((clean.usable & previous).sum()),
        "distance_pair_rows": int((clean.usable & trip).sum()),
        "same_venue_previous_rows": int((clean.usable & previous & clean.venue.eq(lag(clean.venue))).sum()),
        "zero_observed_previous_is_not_debut": int((g.cumcount().eq(0) & clean.usable).sum()),
        "lookahead": "Strict earlier date; no same-day order assumed. Alias checks see the full archive; coverage audit only.",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    print(json.dumps(audit(p.parse_args().archive), indent=2))
