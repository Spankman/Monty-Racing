# Same Race Multi finishing-position study · 13 December 2026

Research only, owner directive and coordination #260 / #560. Zero provider expenditure. No betting, prices, payouts or model changes. Numbers denote ranked legs, so 2/3 means the first pick must finish top two and the second top three.

## Coverage and interpretation

Seven retained Racing Australia results snapshots (30 November and 1–6 December) matched their SHA-256 references in the private scorecards. All 77 distinct linked receipts used in this pass also matched their recorded hashes. The join recovered 507 entries before timing/revision filtering. For the primary subset, 277 entries had a terminal issue comment referencing the exact original receipt before advertised jump; 228 lacked that publication witness, two were after the scheduled jump and four known revisions were excluded. 273 first records remained across streams, before matching or cross-sharing exclusions. First means earliest publication proved among recovered records. It cannot establish that a missing earlier slip never existed. The broader capture-time sensitivity is separately reported in the JSON and uses no confirmed late publication. It does not independently prove publication.

The scorecard inventory extends through 12 December. Seven other dates lacked a retained verifiable finishing-order snapshot in the checked location. The published 12 December Sweet Spot rows exist, but no complete authoritative settled fields were verified for the subset. Additional earlier engine slips and earlier chat publications were not recovered with date, order and publication proof. The Racing Australia Saturday source search did not locate a complete official order archive usable in this pass. Use official result archives, private encrypted lawful sources, and independently dated conversation/ticket receipts to extend the roster without making paid captures. Date coverage remains incomplete. Selection records before 30 November, race-class coverage for scored combinations, and the prior Saturday retrospective are unverified.

## Archived baseline reconciliation

The supplied benchmarks reproduce as archive arithmetic over overlay daily and individual published labels, with `HIT_NO_DIVIDEND` counted as a hit for positional reconciliation, rather than copying the payout-settled total. V6 Q 12/65, T 19/56, FF 2/5, aggregate 33/126. V7 Q 14/65, T 21/54, FF 2/5, aggregate 37/124. This independently reconciles the archived counters, while only the matched seven-day subset has finishing-order evidence here. Baseline diagnostic and market-favourite comparator rows do not inflate the owner-facing primary sample.

## Calculation

1. At private archive ref `monty-operational-private-results`, read `scorecards/<day>.json`, `scorecard-inputs/<day>.json` and `runs/<day>/<run>/receipt.json`. Verify exact SHA-256 bytes against the dated scorecard. Exclude market-favourite counterfactuals. Match daily best and roughie rows by engine, scope, race, ordered runner numbers and the recorded receipt tracking block. Individual rows come from original single-race publications linked by the archived scorecard receipt checks.
2. Match to official final results by Brisbane date, normalized meeting name and race number. Use the actual listed finishing positions and documented non-finishers, never infer an order from an exotic outcome. The matcher excludes ambiguous/missing runner order, scratched legs, abandoned races and dead heats (or indistinguishable incomplete orders). Count documented non-finishers as losses at all tested positions. Use the union of finishers and documented non-finishers as actual starters. Exclude any combination when its broadest leg includes every starter.
3. Match the terminal GitHub comment to the exact run and receipt URL and require the timestamp before scheduled jump. Hold a separate capture-time sensitivity for sources lacking this proof. Deduplicate the first by engine, source, selection kind and race. Consolidate identical horse sets early across engines/scopes, keeping the earliest witnessed order. Keep baseline overlay diagnostics separate. Per-engine and daily/individual slices are individually deduplicated; their counts can overlap. For each SRM, recalculate the traditional benchmark on exactly its eligible fields and ordered horses.
4. Normalized private JSON schema for `srm_position_audit.py`: an array of records with `day`, `race` (opaque unique race ID), `model`, `source`, `kind`, `numbers` in original order, `qualification`, `field`, `positions`, `why` (null or exclusion reason), `t` (capture time in epoch ms), `publication` (verified terminal time in epoch ms or null), `jump` (epoch ms), and `class_name` (null when unverified). Run the script only on this verified join. It emits aggregate metrics. The report repository holds no row-level data.
5. Use 95% Wilson intervals for descriptive strike, and 4,000 seeded paired Brisbane-day block bootstrap draws for improvement where there are at least three relevant days. The latter is fragile with this few days. Losing sequences follow scheduled jump time and stable race identity, skipping exclusions. Breakdown and reason counts appear in the aggregate JSON.

## Consolidated

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 2/2 | 33 | 4 | 29 | 12.1% | 0.0 pp | 0 | 20 | 4.8% to 27.3% | 0.0% to 0.0% | — |
| 3/3 | 33 | 13 | 20 | 39.4% | +27.3 pp | 9 | 4 | 24.7% to 56.3% | 10.7% to 42.4% | — |
| 4/4 | 33 | 18 | 15 | 54.5% | +42.4 pp | 14 | 2 | 38.0% to 70.2% | 19.5% to 60.0% | — |
| 2/3 | 33 | 12 | 21 | 36.4% | +24.2 pp | 8 | 4 | 22.2% to 53.4% | 6.9% to 36.4% | — |
| 2/4 | 33 | 15 | 18 | 45.5% | +33.3 pp | 11 | 4 | 29.8% to 62.0% | 10.5% to 48.0% | — |
| 3/3/3 | 26 | 11 | 15 | 42.3% | 0.0 pp | 0 | 6 | 25.5% to 61.1% | 0.0% to 0.0% | dead_heat_or_incomplete_order 1 |
| 4/4/4 | 25 | 16 | 9 | 64.0% | +20.0 pp | 5 | 3 | 44.5% to 79.8% | 9.5% to 35.3% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 5/5/5 | 23 | 17 | 6 | 73.9% | +30.4 pp | 7 | 3 | 53.5% to 87.5% | 13.6% to 63.6% | automatic_qualifier 3, dead_heat_or_incomplete_order 1 |
| 2/3/4 | 25 | 10 | 15 | 40.0% | -4.0 pp | -1 | 5 | 23.4% to 59.3% | -17.2% to 13.3% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 3/4/4 | 25 | 15 | 10 | 60.0% | +16.0 pp | 4 | 5 | 40.7% to 76.6% | 4.3% to 33.3% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 4/4/4/4 | 3 | 1 | 2 | 33.3% | 0.0 pp | 0 | 1 | 6.1% to 79.2% | — | — |
| 5/5/5/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 6/6/6/6 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 2/3/4/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |

## V6

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 2/2 | 30 | 3 | 27 | 10.0% | 0.0 pp | 0 | 21 | 3.5% to 25.6% | 0.0% to 0.0% | — |
| 3/3 | 30 | 11 | 19 | 36.7% | +26.7 pp | 8 | 6 | 21.9% to 54.5% | 12.0% to 40.9% | — |
| 4/4 | 30 | 16 | 14 | 53.3% | +43.3 pp | 13 | 3 | 36.1% to 69.8% | 21.4% to 65.0% | — |
| 2/3 | 30 | 10 | 20 | 33.3% | +23.3 pp | 7 | 6 | 19.2% to 51.2% | 8.0% to 33.3% | — |
| 2/4 | 30 | 13 | 17 | 43.3% | +33.3 pp | 10 | 4 | 27.4% to 60.8% | 12.0% to 46.7% | — |
| 3/3/3 | 23 | 9 | 14 | 39.1% | 0.0 pp | 0 | 7 | 22.2% to 59.2% | 0.0% to 0.0% | dead_heat_or_incomplete_order 1 |
| 4/4/4 | 22 | 14 | 8 | 63.6% | +22.7 pp | 5 | 3 | 43.0% to 80.3% | 12.5% to 37.5% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 5/5/5 | 20 | 15 | 5 | 75.0% | +35.0 pp | 7 | 2 | 53.1% to 88.8% | 15.8% to 69.2% | automatic_qualifier 3, dead_heat_or_incomplete_order 1 |
| 2/3/4 | 22 | 8 | 14 | 36.4% | -4.5 pp | -1 | 5 | 19.7% to 57.0% | -16.7% to 14.3% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 3/4/4 | 22 | 13 | 9 | 59.1% | +18.2 pp | 4 | 5 | 38.7% to 76.7% | 5.0% to 35.7% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 4/4/4/4 | 3 | 1 | 2 | 33.3% | 0.0 pp | 0 | 1 | 6.1% to 79.2% | — | — |
| 5/5/5/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 6/6/6/6 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 2/3/4/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |

## V7

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 2/2 | 29 | 4 | 25 | 13.8% | 0.0 pp | 0 | 17 | 5.5% to 30.6% | 0.0% to 0.0% | — |
| 3/3 | 29 | 13 | 16 | 44.8% | +31.0 pp | 9 | 3 | 28.4% to 62.5% | 12.5% to 46.7% | — |
| 4/4 | 29 | 18 | 11 | 62.1% | +48.3 pp | 14 | 2 | 44.0% to 77.3% | 22.2% to 65.0% | — |
| 2/3 | 29 | 12 | 17 | 41.4% | +27.6 pp | 8 | 3 | 25.5% to 59.3% | 8.0% to 41.0% | — |
| 2/4 | 29 | 15 | 14 | 51.7% | +37.9 pp | 11 | 3 | 34.4% to 68.6% | 12.0% to 53.1% | — |
| 3/3/3 | 24 | 11 | 13 | 45.8% | 0.0 pp | 0 | 6 | 27.9% to 64.9% | 0.0% to 0.0% | dead_heat_or_incomplete_order 1 |
| 4/4/4 | 23 | 16 | 7 | 69.6% | +21.7 pp | 5 | 3 | 49.1% to 84.4% | 9.5% to 36.4% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 5/5/5 | 21 | 17 | 4 | 81.0% | +33.3 pp | 7 | 1 | 60.0% to 92.3% | 15.0% to 63.6% | automatic_qualifier 3, dead_heat_or_incomplete_order 1 |
| 2/3/4 | 23 | 10 | 13 | 43.5% | -4.3 pp | -1 | 5 | 25.6% to 63.2% | -17.4% to 13.3% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 3/4/4 | 23 | 15 | 8 | 65.2% | +17.4 pp | 4 | 5 | 44.9% to 81.2% | 4.3% to 33.3% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 4/4/4/4 | 3 | 1 | 2 | 33.3% | 0.0 pp | 0 | 1 | 6.1% to 79.2% | — | — |
| 5/5/5/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 6/6/6/6 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 2/3/4/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |

## Daily

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 2/2 | 19 | 3 | 16 | 15.8% | 0.0 pp | 0 | 11 | 5.5% to 37.6% | 0.0% to 0.0% | — |
| 3/3 | 19 | 7 | 12 | 36.8% | +21.1 pp | 4 | 7 | 19.1% to 59.0% | 4.3% to 42.9% | — |
| 4/4 | 19 | 10 | 9 | 52.6% | +36.8 pp | 7 | 3 | 31.7% to 72.7% | 16.7% to 47.8% | — |
| 2/3 | 19 | 7 | 12 | 36.8% | +21.1 pp | 4 | 7 | 19.1% to 59.0% | 4.3% to 42.9% | — |
| 2/4 | 19 | 8 | 11 | 42.1% | +26.3 pp | 5 | 7 | 23.1% to 63.7% | 11.1% to 42.9% | — |
| 3/3/3 | 12 | 6 | 6 | 50.0% | 0.0 pp | 0 | 2 | 25.4% to 74.6% | 0.0% to 0.0% | — |
| 4/4/4 | 12 | 9 | 3 | 75.0% | +25.0 pp | 3 | 1 | 46.8% to 91.1% | 7.7% to 50.0% | — |
| 5/5/5 | 11 | 9 | 2 | 81.8% | +27.3 pp | 3 | 1 | 52.3% to 94.9% | 7.7% to 57.1% | automatic_qualifier 1 |
| 2/3/4 | 12 | 5 | 7 | 41.7% | -8.3 pp | -1 | 2 | 19.3% to 68.0% | -27.3% to 0.0% | — |
| 3/4/4 | 12 | 8 | 4 | 66.7% | +16.7 pp | 2 | 2 | 39.1% to 86.2% | 0.0% to 38.5% | — |
| 4/4/4/4 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 5/5/5/5 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 6/6/6/6 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 2/3/4/5 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |

## Individual

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 2/2 | 14 | 1 | 13 | 7.1% | 0.0 pp | 0 | 11 | 1.3% to 31.5% | 0.0% to 0.0% | — |
| 3/3 | 14 | 6 | 8 | 42.9% | +35.7 pp | 5 | 3 | 21.4% to 67.4% | 9.1% to 80.0% | — |
| 4/4 | 14 | 8 | 6 | 57.1% | +50.0 pp | 7 | 2 | 32.6% to 78.6% | 18.2% to 100.0% | — |
| 2/3 | 14 | 5 | 9 | 35.7% | +28.6 pp | 4 | 3 | 16.3% to 61.2% | 0.0% to 50.0% | — |
| 2/4 | 14 | 7 | 7 | 50.0% | +42.9 pp | 6 | 2 | 26.8% to 73.2% | 9.1% to 80.0% | — |
| 3/3/3 | 14 | 5 | 9 | 35.7% | 0.0 pp | 0 | 5 | 16.3% to 61.2% | 0.0% to 0.0% | dead_heat_or_incomplete_order 1 |
| 4/4/4 | 13 | 7 | 6 | 53.8% | +15.4 pp | 2 | 3 | 29.1% to 76.8% | 0.0% to 42.9% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 5/5/5 | 12 | 8 | 4 | 66.7% | +33.3 pp | 4 | 3 | 39.1% to 86.2% | 12.5% to 75.0% | automatic_qualifier 2, dead_heat_or_incomplete_order 1 |
| 2/3/4 | 13 | 5 | 8 | 38.5% | 0.0 pp | 0 | 5 | 17.7% to 64.5% | -12.0% to 42.9% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 3/4/4 | 13 | 7 | 6 | 53.8% | +15.4 pp | 2 | 3 | 29.1% to 76.8% | 0.0% to 42.9% | automatic_qualifier 1, dead_heat_or_incomplete_order 1 |
| 4/4/4/4 | 3 | 1 | 2 | 33.3% | 0.0 pp | 0 | 1 | 6.1% to 79.2% | — | — |
| 5/5/5/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 6/6/6/6 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |
| 2/3/4/5 | 2 | 0 | 2 | 0.0% | 0.0 pp | 0 | 2 | 0.0% to 65.8% | — | automatic_qualifier 1 |

## Baseline diagnostics

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 2/2 | 16 | 2 | 14 | 12.5% | 0.0 pp | 0 | 11 | 3.5% to 36.0% | 0.0% to 0.0% | — |
| 3/3 | 16 | 5 | 11 | 31.3% | +18.8 pp | 3 | 7 | 14.2% to 55.6% | 0.0% to 42.9% | — |
| 4/4 | 16 | 8 | 8 | 50.0% | +37.5 pp | 6 | 3 | 28.0% to 72.0% | 14.3% to 50.0% | — |
| 2/3 | 16 | 5 | 11 | 31.3% | +18.8 pp | 3 | 7 | 14.2% to 55.6% | 0.0% to 42.9% | — |
| 2/4 | 16 | 6 | 10 | 37.5% | +25.0 pp | 4 | 7 | 18.5% to 61.4% | 9.1% to 42.9% | — |
| 3/3/3 | 9 | 4 | 5 | 44.4% | 0.0 pp | 0 | 2 | 18.9% to 73.3% | 0.0% to 0.0% | — |
| 4/4/4 | 9 | 7 | 2 | 77.8% | +33.3 pp | 3 | 1 | 45.3% to 93.7% | 16.7% to 75.0% | — |
| 5/5/5 | 7 | 6 | 1 | 85.7% | +42.9 pp | 3 | 1 | 48.7% to 97.4% | 20.0% to 100.0% | automatic_qualifier 2 |
| 2/3/4 | 9 | 4 | 5 | 44.4% | 0.0 pp | 0 | 2 | 18.9% to 73.3% | 0.0% to 0.0% | — |
| 3/4/4 | 9 | 6 | 3 | 66.7% | +22.2 pp | 2 | 2 | 35.4% to 87.9% | 0.0% to 60.0% | — |
| 4/4/4/4 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 5/5/5/5 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 6/6/6/6 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 2/3/4/5 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |

## Individual horse performance — Best bet

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | 61 | 27 | 34 | 44.3% | 0.0 pp | 0 | 6 | 32.5% to 56.7% | 0.0% to 0.0% | dead_heat_or_incomplete_order 1 |
| 2 | 61 | 39 | 22 | 63.9% | +19.7 pp | 12 | 3 | 51.4% to 74.8% | 9.4% to 26.5% | dead_heat_or_incomplete_order 1 |
| 3 | 61 | 45 | 16 | 73.8% | +29.5 pp | 18 | 3 | 61.6% to 83.2% | 21.6% to 37.8% | dead_heat_or_incomplete_order 1 |
| 4 | 59 | 48 | 11 | 81.4% | +37.3 pp | 22 | 2 | 69.6% to 89.3% | 28.6% to 49.2% | automatic_qualifier 2, dead_heat_or_incomplete_order 1 |
| 5 | 56 | 49 | 7 | 87.5% | +42.9 pp | 24 | 1 | 76.4% to 93.8% | 32.3% to 52.5% | automatic_qualifier 5, dead_heat_or_incomplete_order 1 |

## Individual horse performance — Roughie

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | 50 | 3 | 47 | 6.0% | 0.0 pp | 0 | 17 | 2.1% to 16.2% | 0.0% to 0.0% | dead_heat_or_incomplete_order 2, not_final 4 |
| 2 | 50 | 6 | 44 | 12.0% | +6.0 pp | 3 | 16 | 5.6% to 23.8% | 0.0% to 13.7% | dead_heat_or_incomplete_order 2, not_final 4 |
| 3 | 50 | 11 | 39 | 22.0% | +16.0 pp | 8 | 10 | 12.8% to 35.2% | 7.0% to 22.8% | dead_heat_or_incomplete_order 2, not_final 4 |
| 4 | 49 | 17 | 32 | 34.7% | +28.6 pp | 14 | 5 | 22.9% to 48.7% | 19.6% to 37.0% | automatic_qualifier 1, dead_heat_or_incomplete_order 2, not_final 4 |
| 5 | 49 | 29 | 20 | 59.2% | +53.1 pp | 26 | 5 | 45.2% to 71.8% | 38.1% to 66.7% | automatic_qualifier 1, dead_heat_or_incomplete_order 2, not_final 4 |

## Individual horse performance — Sweet Spot

| Strategy | Tested | Won | Lost | Strike rate | Improvement | Added wins | Longest losing run | 95% strike CI | Paired day CI | Exclusions / unverified |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 2 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 3 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 4 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |
| 5 | 0 | 0 | 0 | — | — | 0 | 0 | — | — | — |

## Conclusion

On the consolidated published-and-verified subset, both top four won 18/33 compared with 4/33 quinellas (+42.4 pp). All three top five won 17/23 compared with 10/23 matched trifectas (+30.4 pp). The asymmetric 2/3/4 strategy won 10/25 against 11/25 matched trifectas, so widening some legs while narrowing another did not automatically help. The first-four alternatives had two eligible combinations and no hits. Extending permissible finishing ranks explains the higher strike rates, without establishing better prediction, betting value or bookmaker availability. The highest observed rate across the five primary tables was daily all-three-top-five (9/11); the small denominator matters. Four confirmed revisions were excluded from the primary roster. All four were single-horse revisions. Two were void after scratching; among the two eligible revisions, the win through top-five hit counts were 0, 0, 0, 0, 0 out of two. No exotic revisions were eligible for a separate rate.
