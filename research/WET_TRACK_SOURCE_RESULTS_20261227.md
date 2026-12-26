# Wet track source gate checkpoint — 27 Dec 2026
Run [52026064308](https://github.com/Spankman/Monty-Racing/actions/runs/52026064308) job 160861228104 SUCCESS; head ca83e59db1524fb58d2693b02366c652d9c28dab; source factor-research pin 83546a83097050875050c567d032b1d6cbd8efac. Prereg af20be75b0f14fa7caf38cebdafdf32866b8297b. 238/238 raw report hashes match, all 2020 across 147 dates; 205 numeric turf headers (100 Soft5+ across 88 dates, 42 Soft6+), 1,780 sparse commented race keys, 238 update clock candidates, 30 timed rating candidates, 1 explicit pre-racing rating marker; zero source-published timestamps and zero certified preoff races. 2021, 2022, 2023 absent. Krok going 0% 2020–23 per original manifest. No fit, no V6 comparison or V7 activation, not a negative model result.
Alternative official RQ pages verified during discovery: Mackay 27 Apr 2023 https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/mkay/20230427/stewards-report explicitly states rating changed Soft5 to Good4 at 11am before racing. Warwick 28 Dec 2023 https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/warw/20231228/stewards-report records two timed upgrades. Doomben 30 Dec 2023 https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/doom/20231230/stewards-report records a change after race 4. Retrospective official statements are candidates to recover rating at a known time, not independent proof of publication/off-time; no final condition used as preoff input. Existing 2022–23 official sectionals manifest 369 pinned files, 226 dates, possible race-level going and time metadata, must inspect root attributes and CSV headings only; no outcomes. Compare with independently timed official track changes if clock semantics established. Cannot use post-race rating as target preoff.
Next one bounded metadata audit on existing sectionals pin aae370ded1e15d5339a3c33b6d5fcb2b9fd947fd, not a rerun of stewards collector. No new purchases or provider calls, no sealed data. If no verifiable clock/rating, record blocked and do not run fit.
Aggregate evidence:
```json
{
  "attribution": "Source: Racing Queensland / Queensland Racing Integrity Commission, State of Queensland.",
  "note": "Retrospective markers are not certified preoff; no market or outcomes opened.",
  "status": "SOURCE_GATE_ONLY",
  "yearly": {
    "2020": {
      "candidate_explicit_pre_racing_rating": 1,
      "candidate_timed_rating": 30,
      "candidate_update_clock": 238,
      "certified_preoff_races": 0,
      "commented_race_keys": 1780,
      "distinct_dates": 147,
      "hash_verified": 238,
      "historical_header_firm": 1,
      "historical_header_good": 104,
      "historical_header_heavy": 18,
      "historical_header_soft": 82,
      "numeric_turf_header": 205,
      "reports": 238,
      "soft5_plus_dates": 88,
      "soft5_plus_header": 100,
      "soft6_plus_header": 42
    },
    "2021": {
      "certified_preoff_races": 0,
      "distinct_dates": 0,
      "reports": 0,
      "soft5_plus_dates": 0
    },
    "2022": {
      "certified_preoff_races": 0,
      "distinct_dates": 0,
      "reports": 0,
      "soft5_plus_dates": 0
    },
    "2023": {
      "certified_preoff_races": 0,
      "distinct_dates": 0,
      "reports": 0,
      "soft5_plus_dates": 0
    }
  }
}
```
