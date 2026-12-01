# Historical data expansion · 1 December 2026

## Publisher catalogue and source bytes

The public PuntersEdge catalogue and the separate publisher GitHub Releases index both list exactly one calendar month: **September 2026, revision 2026-09.3**, CC BY 4.0. The CSV/Parquet files are alternate encodings of that month. The older revision checksums are replacements, and the October market report is an aggregate article rather than a downloadable row archive. No additional free PuntersEdge month verified. Twelve and 24 consecutive months therefore remain unmet. Retained original unlocked CSV.gz checksum `c07364381341bf7d1f1c6f29fd40fd0b984d87d95507b1ad75c336e575a7ee60`; [catalogue](https://puntersedge.online/datasets.json), [mirror](https://github.com/Puntersedge-api/puntersedge-datasets/releases), [release attribution](https://puntersedge.online/datasets).

Reacquired the publisher's September Betfair AU/NZ thoroughbred CSV to support a **new cross-source reconciliation**, SHA-256 `0f617ead2a413a0b706b8070af299c7dfc2d9bd8ae46bc5955280a2f96f035f1`. Preserve the raw file privately for personal/internal use; no raw exchange rows in GitHub. The prior Monty archive restoration already matched 16 of 18 pinned Betfair months (22,499 AU races and 216,366 runners); no unnecessary repeat or reversal of its May/July quarantine. Betfair's published CSV index lists annual files from 2020 and each 2026 month through October. Exchange history cannot replace named-book fixed-win or authority histories. [Official Betfair index](https://betfair-datascientists.github.io/data/dataListing/) · [official terms](https://historicdata.betfair.com.au/) · [earlier Monty checksum result](https://github.com/Spankman/Monty-Racing/blob/84689048a374f2af824da77057623d20809f6baa/operations/audit/HISTORICAL_PERFORMANCE_2026-11-25.md).

## Validated September joins

| Stage | Races / runner records |
|---|---:|
| Clean PuntersEdge observed AU fields after prior saddlecloth quarantine | 1,280 / 12,398 |
| Betfair AU thoroughbreds after quarantining 3 markets with conflicting repeated selection keys | 1,275 / 12,292 |
| Exact observed field joins by date, folded venue, race number and full saddlecloth/name set | 1,164 races |
| Above plus winner agreement and scheduled times within five minutes | **906 / 8,600** |
| Above plus one single-book baseline/last-price field pair observed before final-minute freeze | **84 races**, down from 117 PE-only candidates |

No exact Betfair duplicate rows were removed; the three ambiguous markets were excluded as whole markets. Across 1,280 eligible PE slots: 21 had no exact exchange slot, 95 disagreed on the field, 1 had missing/tied/conflicting winners, 257 failed the schedule comparison, and 906 passed. Schedule disagreements include timezone, reschedule and source semantics possibilities; they are kept out, not silently corrected. A match across provider and exchange is not independent authority proof of the pre-race active field. A market's archived last-price observation in the 60–300 second band is not confirmation of an executable offer at a chosen decision time. Never use closing consensus or price fields if their underlying timestamps cross that decision.

## Historical feature coverage

Created a private 8,600-row chronological observation file keyed by PE race ID and exact exchange market/runner IDs. Prior starts are based on the name key **and** exchange selection ID, and only prior days contribute. Unmatched runs, name collisions, transfers and missing results remain gaps. The previous matched start is not necessarily the horse's true last start. Dates provide a conservative operational lag but do not prove result publication time.

| Field group | Before this join | After |
|---|---|---|
| Prior-day distance and observed start/win counters | No linked September history | 304 rows with earlier matched run and distance (3.53%). Counts are September matched subsequence only; zero means no matching prior run. |
| Prior-day favourite / beaten favourite | No linked September favourite evidence | 297 rows (3.45%) with the previous matched run's unique scheduled-off exchange favourite label known; 20 positive beaten-favourite cases. Includes explicit unknowns. |
| Last three and five confirmed matched starts | No joined histories | 0 usable of either; last-three/five values remain missing. |
| Career, trailing-year, trainer/jockey/pair, gear/gelding, class, track/going, sectional/interference, pedigree, jockey travel | Older archive measurements retained | No new 55-field-compatible verified inputs from September. Neither linked archive has the required history depth or time-vintage metadata. Venue recurrence is descriptive, not track/going suitability. |

Production baseline remains **13/43 verified live active inputs**. No training, dominance fit, win ROI or exotic ROI. The eight-day 22–29 September slice contains 252 joined races and no model evaluation in this work. Keep it out of candidate development if used for a later joint replay. September exchange dates were already examined in earlier Monty research, so that slice is not a pristine holdout. Obtain a genuinely later unexamined complete card/form cohort for final assessment. Use the 84 overlap markets first for authority validation and a market-only timestamp feasibility study; require matched history and observed field before V6/V7 comparisons.

## Exotic results and controls

Added two manually verified operator settlement fixtures, Doomben R1 and R2 on 30 September. PE and Betfair match the full numbered/name fields, with nine and six runners respectively. PE supplies a contiguous full order in each; operator-published quinella, trifecta and first-four winning combinations agree with its top four. Racing Queensland also publishes the official sectional record. These extend the retained Inverell 1 January 2025 join across another venue and period. Each checked race has three posted dividends, but no dead-heat, void or refund case was verified. A further TABtouch Kyneton example has dividends but no compatible September forecast join. Retain references and the reproducible match, without scraping the operator archive or republishing prices. [R1 settlement](https://www.tabtouch.com.au/racing/2026-09-30/br/1) · [R2 settlement](https://www.tabtouch.com.au/racing/2026-09-30/br/2) · [official sectionals](https://www.racingqueensland.com.au/RacingFile.ashx?path=/Sectional/20260930_Doomben_T.pdf) · [unmatched Kyneton](https://www.tabtouch.com.au/racing/2026-11-17/mr/8).

## Costed alternatives

- **A$0 incremental**: use the existing open PE month and the official free Betfair files to build a longer exchange-only baseline, with archived pins and prior quarantine preserved. Manual selected TABtouch/RQ checks incur no API charges and prove individual joins. Neither supplies a bulk independent timed fixed-win/form/exotics archive.
- **Standard, A$31.90 for one month incl GST in Australia**, published A$29 pre-GST. Documents last 90 days of closing lines and older race price-history by endpoint. No current plan change recommended for this work. Confirm metering and exact permitted retention before treating older per-race calls as bulk coverage.
- **Plus, A$53.90 for one month incl GST** at A$49 pre-GST, cheapest advertised current tier with the entire closing-line archive and race-market exotic dividends. The price archive starts 4 August 2026, still short of 12 months. Published markets call costs 2 credits per race, so 117 targeted races would be 234 credits before retries/resolution; 20 race-form calls would be 60 credits. Earlier archived price and exotic depth differ; provider states market exotics captured since 29 September and no coverage promise for every race. No plan purchase. No paid source identified that demonstrably supplies 12–24 months of all required fields/products under one licence. [Pricing and GST](https://puntersedge.online/api/pricing?plan=Standard) · [archive dates](https://puntersedge.online/developers/historical-racing-odds-api) · [exotic source timeline](https://puntersedge.online/devlog/2026-10-06).

Reproduce with `python operations/audit/reconcile_september_history.py PE_CSV_GZ BETFAIR_CSV`. The optional `--private-history` flag writes the owner-private prior-day observations. [Aggregates](SEPTEMBER_RECONCILIATION_20261201.json). Research-only, zero API credits or purchases. V6 frozen, V7 research-only, V8/V9 parked, production untouched.
