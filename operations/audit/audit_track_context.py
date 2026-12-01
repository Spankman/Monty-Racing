"""Audit permitted track context without adding race-day weather to predictors."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

import pandas as pd


def key(series):
    return series.astype("string").str.lower().str.replace(r"[^a-z0-9]", "", regex=True)


def audit(root, database):
    geometry = root / "datasets/track_geometry"
    all_tracks = pd.read_csv(geometry / "track_geometry.csv")
    all_tracks["key"] = key(all_tracks.track_id)
    tracks = all_tracks.loc[all_tracks.code.eq("TB") & ~all_tracks.key.duplicated(keep=False)].copy()
    sources = pd.read_csv(geometry / "track_geometry_sources.csv")
    allowed = sources.licence_family.str.startswith("ODC-BY", na=False) & sources.source_class.isin(
        ["club_or_body_direct", "published_report", "published_web"])
    safe_counts = {}
    for field in ("circumference_m", "turn_radius_m", "camber_pct", "home_straight_m",
                  "first_turn_m", "run_home_m", "surface"):
        known = sources.loc[allowed & sources.field.eq(field), "track_id"]
        safe_counts[field] = int((tracks[field].notna() & tracks.track_id.isin(known)).sum())
    path = root / "datasets/track_weather"
    weather = pd.concat([pd.read_csv(f) for f in sorted(path.glob("track_weather_*.csv"))], ignore_index=True)
    weather["key"] = key(weather.track_id)
    coords = tracks[["key", "latitude", "longitude"]]
    joined = weather.merge(coords, on="key", suffixes=("", "_reference"), validate="many_to_one")
    near = ((joined.latitude - joined.latitude_reference).abs().le(.05)
            & (joined.longitude - joined.longitude_reference).abs().le(.05))
    safe_weather = joined.loc[near & ~joined.duplicated(["date", "key"], keep=False)]
    with sqlite3.connect(database) as connection:
        races = pd.read_sql_query(
            "SELECT DISTINCT WIN_MARKET_ID AS market_id, date, TRACK FROM exchange_runner WHERE country='AU'",
            connection)
        ids = pd.read_sql_query("""
            WITH id_counts AS (
                SELECT SELECTION_ID, COUNT(DISTINCT lower(trim(SELECTION_NAME))) AS names,
                    COUNT(DISTINCT date) AS days
                FROM exchange_runner WHERE country='AU'
                GROUP BY SELECTION_ID
            )
            SELECT COUNT(*) AS distinct_exchange_ids, SUM(names > 1) AS ids_with_name_variants,
                SUM(names = 1 AND days >= 4) AS stable_name_ids_with_at_least_4_dates,
                SUM(names = 1 AND days >= 6) AS stable_name_ids_with_at_least_6_dates FROM id_counts
        """, connection).iloc[0].to_dict()
    races["key"] = key(races.TRACK)
    races["prior_date"] = (pd.to_datetime(races.date) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    prior_weather = races.merge(safe_weather[["date", "key"]].rename(columns={"date": "prior_date"}),
                                on=["prior_date", "key"], validate="many_to_one")
    return {
        "pinned_track_source": "448d5c94d538aaa5004b8f1e940db685ee4e6236",
        "track_source_hashes": {
            str(file.relative_to(root)): hashlib.sha256(file.read_bytes()).hexdigest()
            for file in sorted(root.rglob("*")) if file.is_file()
        },
        "source_thoroughbred_venues": int(all_tracks.code.eq("TB").sum()),
        "unambiguous_thoroughbred_track_keys": len(tracks),
        "geometry_values_with_confirmed_non_osm_provenance": safe_counts,
        "australian_exact_track_key_candidate_races": int(races.key.isin(tracks.key).sum()),
        "all_weather_rows": len(weather), "thoroughbred_candidate_prior_weather_venue_days": len(safe_weather),
        "thoroughbred_candidate_weather_keys": int(safe_weather.key.nunique()),
        "australian_races_with_prior_day_context": len(prior_weather),
        "weather_used_as_prerace_predictor": False,
        "exchange_internal_history_support": {k: int(v) for k, v in ids.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("track_root", type=Path)
    p.add_argument("private_database", type=Path)
    a = p.parse_args()
    print(json.dumps(audit(a.track_root, a.private_database), indent=2, allow_nan=False))
