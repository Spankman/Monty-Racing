# Krok in-running text verdict — 27 Dec 2026
Run [52058722983](https://github.com/Spankman/Monty-Racing/actions/runs/52058722983), job 160966509988 SUCCESS; synthetic tests passed. Prereg 3968706a9fbe1982c40cc7c1d2415f2c85dfc25f, code 5b7a529080659eaf80c4384f9c1711125ecdc725, workflow 52ddbbcfb3073ee0f6f4b32f2f6dd8ccedc7552b. Prior eb99d447 preserved. 730 CMS, 24 BF monthly, 283 RQ ZIPs; only 2022–23.
**Actual schema key:** in_running.in_run, string; 41,611/51,493 observations. All are parsable short integer sequences, not explicit distance-labelled positions. 2022 length 1:1,251, length 2:29,590, length 3:10,770. 2023 length 1:2,160, length 2:34,872, length 3:12,798, length 4:399, length 5:447, length 6:817. Sequence length varies; cannot assume index-to-distance mapping. Numeric splits independent unlabeled timings, not interpreted as positions.
National exact roster 7,398/3,324 races in 2022/23 (354 dates each). Best candidate coverage (across fixed sequence indices, not selected models) 239/407 candidate fields (71/75 dates), 186/372 complete fields, prior informative max 59/407 fields, locked >=70% prior runner max 0/1 fields. All below primary 500/60 gate. 2022 zero independently overlapping reference fields for all candidates; 2023 one partial reference field/three runners only, multiple sequences agree. No verified 400m or 800m mapping. No predictive fit, no outcome metrics, no V7 admission.
**Verdict DATA INSUFFICIENT / NO ADMISSION, not proof pace ineffective.** Do not repeat exhaustive Krok parsing. If resuming, obtain authoritative Krok in_run sequence semantics or independently matched source identity references; test broader partial individual history using verified point labels only if materially more coverage and independently preregistered. Existing QLD prior-position signal unchanged, no live slip changes. Prospective retained timing/position captures might offer an alternative. A$0, no production changes/no merge/no sealed data.

Aggregate output:
```json
[
  {
    "candidates": {
      "text_first_1:400": {
        "candidate_dates": 71,
        "candidate_fields": 238,
        "complete_dates": 39,
        "complete_fields": 185,
        "known_runners": 1849,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 59,
        "prior_runners": 76,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_first_1:800": {
        "candidate_dates": 71,
        "candidate_fields": 238,
        "complete_dates": 39,
        "complete_fields": 185,
        "known_runners": 1849,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 59,
        "prior_runners": 76,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_first_2:400": {
        "candidate_dates": 71,
        "candidate_fields": 237,
        "complete_dates": 39,
        "complete_fields": 184,
        "known_runners": 1840,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 58,
        "prior_runners": 75,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_first_2:800": {
        "candidate_dates": 71,
        "candidate_fields": 237,
        "complete_dates": 39,
        "complete_fields": 184,
        "known_runners": 1840,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 58,
        "prior_runners": 75,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_first_3:400": {
        "candidate_dates": 36,
        "candidate_fields": 79,
        "complete_dates": 32,
        "complete_fields": 74,
        "known_runners": 687,
        "locked_dates": 0,
        "prior_dates": 16,
        "prior_informative_fields": 24,
        "prior_runners": 34,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_first_3:800": {
        "candidate_dates": 36,
        "candidate_fields": 79,
        "complete_dates": 32,
        "complete_fields": 74,
        "known_runners": 687,
        "locked_dates": 0,
        "prior_dates": 16,
        "prior_informative_fields": 24,
        "prior_runners": 34,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_last_1:400": {
        "candidate_dates": 71,
        "candidate_fields": 239,
        "complete_dates": 39,
        "complete_fields": 186,
        "known_runners": 1858,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 59,
        "prior_runners": 76,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_last_1:800": {
        "candidate_dates": 71,
        "candidate_fields": 239,
        "complete_dates": 39,
        "complete_fields": 186,
        "known_runners": 1858,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 59,
        "prior_runners": 76,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_last_2:400": {
        "candidate_dates": 71,
        "candidate_fields": 236,
        "complete_dates": 39,
        "complete_fields": 183,
        "known_runners": 1831,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 58,
        "prior_runners": 75,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_last_2:800": {
        "candidate_dates": 71,
        "candidate_fields": 236,
        "complete_dates": 39,
        "complete_fields": 183,
        "known_runners": 1831,
        "locked_dates": 0,
        "prior_dates": 38,
        "prior_informative_fields": 58,
        "prior_runners": 75,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_last_3:400": {
        "candidate_dates": 36,
        "candidate_fields": 79,
        "complete_dates": 32,
        "complete_fields": 74,
        "known_runners": 687,
        "locked_dates": 0,
        "prior_dates": 16,
        "prior_informative_fields": 24,
        "prior_runners": 34,
        "reference_complete_dates": 0,
        "reference_dates": 0
      },
      "text_last_3:800": {
        "candidate_dates": 36,
        "candidate_fields": 79,
        "complete_dates": 32,
        "complete_fields": 74,
        "known_runners": 687,
        "locked_dates": 0,
        "prior_dates": 16,
        "prior_informative_fields": 24,
        "prior_runners": 34,
        "reference_complete_dates": 0,
        "reference_dates": 0
      }
    },
    "counts": {
      "RQ_reference_400": 15,
      "RQ_reference_800": 15,
      "admitted": 14198,
      "au_roster_all_inrunning": 186,
      "au_roster_any_inrunning": 5292,
      "exact_au_roster": 7398,
      "incomplete_prices": 6,
      "invalid_xml": 1,
      "krok_match_below_80pct": 463,
      "market_pct_outside_100_125": 1251,
      "no_krok_race": 1157,
      "not_one_winner": 66,
      "verified_zip": 32
    },
    "dates": {
      "au_inrunning": 330,
      "exact_au": 354
    },
    "states": {
      "ACT": 101,
      "NSW": 2333,
      "NT": 283,
      "QLD": 1838,
      "SA": 119,
      "TAS": 272,
      "VIC": 1243,
      "WA": 1209
    },
    "status": "PACE_TEXT_COVERAGE",
    "year": 2022
  },
  {
    "candidates": {
      "text_first_1:400": {
        "candidate_dates": 75,
        "candidate_fields": 407,
        "complete_dates": 69,
        "complete_fields": 372,
        "known_runners": 3852,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 153,
        "prior_informative_fields": 405,
        "prior_runners": 677,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_first_1:800": {
        "candidate_dates": 75,
        "candidate_fields": 407,
        "complete_dates": 69,
        "complete_fields": 372,
        "known_runners": 3852,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 153,
        "prior_informative_fields": 405,
        "prior_runners": 677,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_first_2:400": {
        "candidate_dates": 75,
        "candidate_fields": 405,
        "complete_dates": 69,
        "complete_fields": 365,
        "known_runners": 3833,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 152,
        "prior_informative_fields": 406,
        "prior_runners": 674,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_first_2:800": {
        "candidate_dates": 75,
        "candidate_fields": 405,
        "complete_dates": 69,
        "complete_fields": 365,
        "known_runners": 3833,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 152,
        "prior_informative_fields": 406,
        "prior_runners": 674,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_first_3:400": {
        "candidate_dates": 66,
        "candidate_fields": 171,
        "complete_dates": 65,
        "complete_fields": 162,
        "known_runners": 1752,
        "locked_dates": 0,
        "prior_dates": 108,
        "prior_informative_fields": 177,
        "prior_runners": 284,
        "reference_agree_runners": 1,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_first_3:800": {
        "candidate_dates": 66,
        "candidate_fields": 171,
        "complete_dates": 65,
        "complete_fields": 162,
        "known_runners": 1752,
        "locked_dates": 0,
        "prior_dates": 108,
        "prior_informative_fields": 177,
        "prior_runners": 284,
        "reference_agree_runners": 1,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_last_1:400": {
        "candidate_dates": 75,
        "candidate_fields": 401,
        "complete_dates": 69,
        "complete_fields": 366,
        "known_runners": 3792,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 153,
        "prior_informative_fields": 407,
        "prior_runners": 675,
        "reference_agree_runners": 1,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_last_1:800": {
        "candidate_dates": 75,
        "candidate_fields": 401,
        "complete_dates": 69,
        "complete_fields": 366,
        "known_runners": 3792,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 153,
        "prior_informative_fields": 407,
        "prior_runners": 675,
        "reference_agree_runners": 1,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_last_2:400": {
        "candidate_dates": 75,
        "candidate_fields": 406,
        "complete_dates": 69,
        "complete_fields": 366,
        "known_runners": 3842,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 152,
        "prior_informative_fields": 404,
        "prior_runners": 672,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_last_2:800": {
        "candidate_dates": 75,
        "candidate_fields": 406,
        "complete_dates": 69,
        "complete_fields": 366,
        "known_runners": 3842,
        "locked_dates": 1,
        "locked_fields": 1,
        "prior_dates": 152,
        "prior_informative_fields": 404,
        "prior_runners": 672,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_last_3:400": {
        "candidate_dates": 66,
        "candidate_fields": 171,
        "complete_dates": 65,
        "complete_fields": 162,
        "known_runners": 1752,
        "locked_dates": 0,
        "prior_dates": 108,
        "prior_informative_fields": 177,
        "prior_runners": 284,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      },
      "text_last_3:800": {
        "candidate_dates": 66,
        "candidate_fields": 171,
        "complete_dates": 65,
        "complete_fields": 162,
        "known_runners": 1752,
        "locked_dates": 0,
        "prior_dates": 108,
        "prior_informative_fields": 177,
        "prior_runners": 284,
        "reference_agree_runners": 3,
        "reference_complete_dates": 0,
        "reference_dates": 1,
        "reference_fields": 1,
        "reference_runners": 3
      }
    },
    "counts": {
      "RQ_reference_400": 129,
      "RQ_reference_800": 126,
      "admitted": 14285,
      "au_roster_all_inrunning": 372,
      "au_roster_any_inrunning": 1863,
      "exact_au_roster": 3324,
      "incomplete_prices": 2,
      "invalid_xml": 3,
      "krok_match_below_80pct": 731,
      "market_pct_outside_100_125": 607,
      "no_krok_race": 1839,
      "not_one_winner": 52,
      "verified_zip": 251
    },
    "dates": {
      "au_inrunning": 318,
      "exact_au": 354
    },
    "states": {
      "ACT": 17,
      "NSW": 448,
      "NT": 205,
      "QLD": 358,
      "SA": 167,
      "TAS": 70,
      "VIC": 1448,
      "WA": 611
    },
    "status": "PACE_TEXT_COVERAGE",
    "year": 2023
  },
  {
    "native": {
      "2022": {
        "inrunning": 41611,
        "numeric_sectional400": 29214,
        "numeric_sectional800": 29214
      },
      "2023": {
        "inrunning": 51493,
        "numeric_sectional400": 42913,
        "numeric_sectional800": 42913
      }
    },
    "no_fit": true,
    "scope": "2022-2023 only",
    "shapes": {
      "2022": {
        "schema_key:in_run": 41611,
        "sequence_len_1": 1251,
        "sequence_len_2": 29590,
        "sequence_len_3": 10770,
        "string_records": 41611
      },
      "2023": {
        "schema_key:in_run": 51493,
        "sequence_len_1": 2160,
        "sequence_len_2": 34872,
        "sequence_len_3": 12798,
        "sequence_len_4": 399,
        "sequence_len_5": 447,
        "sequence_len_6": 817,
        "string_records": 51493
      }
    },
    "status": "PACE_TEXT_SEMANTICS"
  }
]
```
