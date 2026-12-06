"""Screen pre-held September exact joins for TAB decision price completeness."""
import json
import pandas as pd

source = pd.read_csv("historical-form-audit/au-racing-closing-lines-2026-09.csv.gz",
                     usecols=["race_id","category","country","runner_number","bookmaker_key",
                              "close_win_price","close_secs_to_jump"])
history = pd.read_csv("historical-expansion/monty-september-prior-day-history.csv",
                      usecols=["race_id","date","market_id","selection_id"],
                      dtype={"market_id": str, "selection_id": str})
exchange = pd.read_csv("historical-expansion/ANZ_Thoroughbreds_2026_09.csv",
                       usecols=["WIN_MARKET_ID","SELECTION_ID","TAB_NUMBER","WIN_RESULT"],
                       dtype={"WIN_MARKET_ID": str,"SELECTION_ID": str}).drop_duplicates()
history = history.merge(exchange, left_on=["market_id","selection_id"],
                        right_on=["WIN_MARKET_ID","SELECTION_ID"], how="left", validate="one_to_one")
assert history.TAB_NUMBER.notna().all()
book = source.loc[source.category.eq("horse") & source.country.eq("AU") &
                  source.bookmaker_key.eq("tab")].copy()
matched_races = history.race_id.nunique()
duplicate_ids = book.duplicated(["race_id","runner_number"], keep=False)
ambiguous = set(book.loc[duplicate_ids, "race_id"])
book = book.loc[~book.race_id.isin(ambiguous)]
join = history.merge(book, left_on=["race_id","TAB_NUMBER"], right_on=["race_id","runner_number"],
                     how="left", validate="one_to_one")
join["in_window"] = join.close_secs_to_jump.between(60,300) & join.close_win_price.gt(1)
summary = join.groupby("race_id").agg(
    day=("date","first"), runners=("TAB_NUMBER","size"), eligible=("in_window","all"),
    clock_count=("close_secs_to_jump","nunique"), winner=("WIN_RESULT",lambda x:(x=="WINNER").sum()))
mask = summary.eligible & summary.winner.eq(1)
print(json.dumps({"matched_races":int(matched_races),
                  "races_with_complete_tab_runner_quotes_between_60_300_seconds":int(mask.sum()),
                  "same_second_all_runners":int((mask & summary.clock_count.eq(1)).sum()),
                  "by_chronological_period":summary.loc[mask].groupby(
                      pd.cut(pd.to_datetime(summary.loc[mask,"day"]).dt.day, [0,14,21,30])
                  , observed=False).size().rename(index=str).to_dict()}, indent=2, default=str))
