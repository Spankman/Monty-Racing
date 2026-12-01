"""Build an owner-private exchange research database from pinned publisher files."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from zipfile import ZipFile

import pandas as pd

AU = {"ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA"}
COLUMNS = [
    "LOCAL_MEETING_DATE", "SCHEDULED_RACE_TIME", "ACTUAL_OFF_TIME", "TRACK", "STATE_CODE",
    "RACE_NO", "WIN_MARKET_ID", "PLACE_MARKET_ID", "RACING_TYPE", "DISTANCE", "RACE_TYPE",
    "SELECTION_ID", "TAB_NUMBER", "SELECTION_NAME", "WIN_RESULT", "WIN_BSP", "PLACE_RESULT",
    "PLACE_BSP", "BEST_AVAIL_BACK_AT_SCHEDULED_OFF", "BEST_AVAIL_LAY_AT_SCHEDULED_OFF",
    "WIN_PREPLAY_LAST_PRICE_TAKEN", "WIN_PREPLAY_MIN_PRICE_TAKEN", "WIN_PREPLAY_MAX_PRICE_TAKEN",
    "WIN_INPLAY_MIN_PRICE_TAKEN", "WIN_INPLAY_MAX_PRICE_TAKEN",
]
KEY = ["WIN_MARKET_ID", "SELECTION_ID"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def publisher_files(directory):
    seen = set()
    for path in sorted(directory.glob("ANZ_Thoroughbreds_*")):
        raw_hash = digest(path)
        if path.suffix == ".zip":
            with ZipFile(path) as archive:
                for filename in sorted(archive.namelist()):
                    match = re.fullmatch(r"ANZ_Thoroughbreds_(\d{4}_\d{2})\.csv", filename)
                    if not match:
                        continue
                    month = match[1]
                    if month in seen:
                        raise ValueError(f"Duplicate monthly partition: {month}")
                    seen.add(month)
                    with archive.open(filename) as stream:
                        yield month, path.name, raw_hash, pd.read_csv(
                            stream, usecols=COLUMNS, dtype={key: str for key in KEY}, low_memory=False)
        elif path.suffix == ".csv":
            month = path.stem.removeprefix("ANZ_Thoroughbreds_")
            if month in seen:
                raise ValueError(f"Duplicate monthly partition: {month}")
            seen.add(month)
            yield month, path.name, raw_hash, pd.read_csv(
                path, usecols=COLUMNS, dtype={key: str for key in KEY}, low_memory=False)


def normalize(frame):
    raw_dates = frame.LOCAL_MEETING_DATE.astype("string")
    iso = raw_dates.str.match(r"^\d{4}-", na=False)
    day = pd.to_datetime(raw_dates.where(iso), errors="coerce", format="mixed")
    day = day.fillna(pd.to_datetime(raw_dates.where(~iso), errors="coerce",
                                   format="mixed", dayfirst=True)).dt.strftime("%Y-%m-%d")
    out = frame.assign(date=day, country=frame.STATE_CODE.map(
        lambda state: "AU" if state in AU else "NZ" if state == "NZ" else None))
    return out.loc[out.RACING_TYPE.eq("Thoroughbred") & out.country.notna()].copy()


def build(directory, database):
    if database.exists():
        raise FileExistsError(database)
    summary = {"sources": {}, "months": {}, "country_totals": {}}
    counters = {"AU": Counter(), "NZ": Counter()}
    with sqlite3.connect(database) as connection:
        for month, datafile, source_hash, raw in publisher_files(directory):
            summary["sources"][datafile] = source_hash
            frame = normalize(raw)
            valid = (frame.date.str.startswith(month.replace("_", "-"), na=False)
                     & frame[KEY].notna().all(axis=1))
            invalid_markets = set(frame.loc[~valid, "WIN_MARKET_ID"].dropna())
            raw_rows = len(frame)
            frame = frame.loc[valid & ~frame.WIN_MARKET_ID.isin(invalid_markets)]
            unique = frame.drop_duplicates()
            duplicates = unique.loc[unique.duplicated(KEY, keep=False), "WIN_MARKET_ID"].unique()
            unwanted = unique.loc[unique.groupby("WIN_MARKET_ID").country.transform("nunique").ne(1),
                                 "WIN_MARKET_ID"].unique()
            cleaned = unique.loc[~unique.WIN_MARKET_ID.isin(set(duplicates) | set(unwanted))].copy()
            month_report = dict(raw_au_nz_runners=raw_rows,
                                bad_key_or_partition_rows=raw_rows - len(frame),
                                repeated_exact_rows=len(frame) - len(unique),
                                conflicting_markets=len(set(duplicates) | set(unwanted)))
            for name, data in cleaned.groupby("country"):
                rows = data.groupby("WIN_MARKET_ID")
                market_summary = rows.size().rename("runner_rows").to_frame()
                score = (data.WIN_RESULT.eq("WINNER").groupby(data.WIN_MARKET_ID).sum().eq(1))
                data["valid_scheduled_back"] = data.BEST_AVAIL_BACK_AT_SCHEDULED_OFF.gt(1)
                all_quotes = data.valid_scheduled_back.groupby(data.WIN_MARKET_ID).all()
                smallest = rows.BEST_AVAIL_BACK_AT_SCHEDULED_OFF.transform("min")
                favourites = data.BEST_AVAIL_BACK_AT_SCHEDULED_OFF.eq(smallest)
                unique_fav = favourites.groupby(data.WIN_MARKET_ID).sum().eq(1)
                number = pd.to_numeric(data.TAB_NUMBER, errors="coerce")
                named = data.SELECTION_NAME.notna() & data.SELECTION_NAME.astype(str).str.strip().ne("")
                market_summary["unique_winner"] = score
                market_summary["all_scheduled_back"] = all_quotes
                market_summary["unique_scheduled_favourite"] = all_quotes & unique_fav
                admitted_favs = market_summary.index[market_summary.unique_scheduled_favourite]
                data["scheduled_off_favourite"] = favourites.where(data.WIN_MARKET_ID.isin(admitted_favs))
                data["source_month"] = month
                data["source_file"] = datafile
                data.to_sql("exchange_runner", connection, if_exists="append", index=False)
                market_summary.assign(country=name, month=month).to_sql(
                    "exchange_market", connection, if_exists="append", index=True, index_label="market_id")
                result = dict(
                    races=len(rows), runners=len(data), unique_winner_races=int(score.sum()),
                    all_observed_scheduled_back_races=int(all_quotes.sum()),
                    unique_scheduled_favourite_races=int((all_quotes & unique_fav).sum()),
                    missing_runner_names=int((~named).sum()), invalid_saddlecloth_rows=int((~number.gt(0)).sum()),
                    missing_bsp_rows=int((~data.WIN_BSP.gt(1)).sum()),
                )
                counters[name].update(result)
                month_report[name] = result
            summary["months"][month] = month_report
        # A repeated market across publisher months fails validation on the unique index,
        # rather than silently retaining a later revision.
        connection.execute("CREATE UNIQUE INDEX market_key ON exchange_market(market_id)")
        connection.execute("CREATE UNIQUE INDEX runner_key ON exchange_runner(WIN_MARKET_ID, SELECTION_ID)")
        connection.execute("CREATE INDEX local_meeting ON exchange_runner(country, date, TRACK, RACE_NO)")
    summary["country_totals"] = {k: dict(v) for k, v in counters.items()}
    summary["months_present"] = len(summary["months"])
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("publisher_dir", type=Path)
    p.add_argument("private_database", type=Path)
    a = p.parse_args()
    print(json.dumps(build(a.publisher_dir, a.private_database), indent=2, allow_nan=False))
