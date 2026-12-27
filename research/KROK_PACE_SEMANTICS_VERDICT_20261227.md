# Krok native pace semantics verdict — 27 Dec 2026
Run [52057160468](https://github.com/Spankman/Monty-Racing/actions/runs/52057160468), job 160961524987 success, synthetic checks passed; exact push 2ffca57bf3ef797490d9deb9e8474011d807b621. Prereg 5324a5760f76e5f863083ee0904dc25804d70728; inventory e7af842ab451f5fb9a7bb7e0009c2b5555b2be00 and previous pace a230359 preserved. Pinned source 730 encrypted Krok results, 24 BF monthly files and 283 RQ ZIPs 2022–23 only. No outcome metrics fitted and no sealed data.
| Metric | 2022 | 2023 |
|---|---:|---:|
| Krok in-running record observations | 41,611 | 51,493 |
| exact national AU market/runner fields | 7,398 | 3,324 |
| exact AU field dates | 354 | 354 |
| exact AU fields with any runner inrunning | 5,292 | 1,863 |
| dates with any inrunning | 330 | 318 |
| exact AU fields with all runners inrunning | 186 | 372 |
| independent RQ 800m rank field | 15 | 126 |
| independent RQ 400m rank field | 15 | 129 |
| candidate complete rank fields from native parse | 0 | 0 |

Native 93,104 observations reconcile exactly. In-running objects always have one other-key string and a splits member (40,360/49,333 lists; 1,251/2,160 null), numeric unlabeled list elements 91,490/116,871 respectively. No explicit rank/distance pairing or full candidate rank permutation was extracted. The string field's key and format were masked by the schema whitelist; it has NOT been semantically resolved. Numeric sectional400/800 29,214/42,913 each; do not treat apparent elapsed times or unlabeled numeric list values as ranks. In-running coverage is not equivalent to settling-position coverage. No independent agreement possible. Full-populated fields alone fall below 500/60; partial-history gate not established. **DATA BLOCKED / NO V7 ADMISSION**, not evidence pace has no value. No position or win model fit. Next targeted source metadata check: establish meaning of single string key (safe schema-only keys and pattern counts, no raw values); obtain authoritative source field/distance semantics or independent cross-check, and only then assess whether prior individual histories meet 70% coverage. No repeat general inventory, no guessing ranks, no paid provider calls, no production changes, no merge. Wet remains blocked separately.

Aggregate output:
```json
[
  {
    "candidates": {},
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
    "status": "PACE_COVERAGE",
    "year": 2022
  },
  {
    "candidates": {},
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
    "status": "PACE_COVERAGE",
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
        "root.other_key:str": 41611,
        "root.splits.[]:number": 91490,
        "root.splits:list": 40360,
        "root.splits:null": 1251,
        "root:dict": 41611
      },
      "2023": {
        "root.other_key:str": 51493,
        "root.splits.[]:number": 116871,
        "root.splits:list": 49333,
        "root.splits:null": 2160,
        "root:dict": 51493
      }
    },
    "status": "NATIVE_SEMANTICS"
  }
]
```
