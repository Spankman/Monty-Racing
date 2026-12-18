# Morning A–E pilot • 18 December 2026

[Prespecified comparisons](ASTRA_FIVE_WAY.md) · [Offline code](astra_pilot.py)

**Keep production unchanged.** Only one settled day supports a whole-field comparison. On that day no expert rows entered the morning capture. The current price factor reduced probability accuracy without adding winners. This pilot cannot tell whether that pattern persists.

## Reproduction

| December | V6 leaders matched | Sweet Spots matched | Roughies matched | Tip rows before deduplication |
|---|---:|---:|---:|---:|
|16|40/40|9/9|5/5|132|
|17|44/44|3/3|3/3|0|
|18|73/73|3/3|3/3|0|

Matches are identity sets from the original D board, not ordered or byte-level reproduction. Forecast and candidate pool hashes matched all three receipts. Counts refer to scored fields in the pools, including early forecasts, not independently verified fresh markets. The first morning preceded the combined top-three rule, $30 exception and open-race multiplier. Use the earlier combined format and raw roughie scores then. Hold the archived V7 pool fixed. Of 26 published rows, 8 were V7 and 3 roughies were relaxed. No earlier protected races were assumed in pilot replays. Official D matched without needing relaxed Sweet Spot fills.

## Leader changes across the same 157 fields

| Change | 16th | 17th | 18th | Total |
|---|---:|---:|---:|---:|
| A market to B frozen V6 | 3 | 5 | 1 | 9 |
| B to C with tips | 8 | 0 | 0 | 8 |
| C to D with all in-band runners | 2 | 1 | 0 | 3 |
| C to E with in-band favourites only | 0 | 0 | 0 | 0 |

The 16th had 45 active matched tip observations after deduplication and race matching, including three NZ suffix differences. One off-field observation contributed nothing. The other two retained morning pools explicitly recorded zero rows. This does not establish that no public tips existed. C to D introduced 2, 1 and 1 new combined Sweet Spot identities respectively, and 0, 0 and 1 new combined roughies. These count additions, not necessarily one-for-one replacements. A has no meaningful roughie ranking.

## Results • 17 December

Final AU results, matching venue, number, start and complete active number/name set after country suffix normalisation. Seven changed start times and four other roster differences excluded from 44. Lower loss and Brier are better.

| Arm | Winners / 33 | Log loss | Multiclass Brier |
|---|---:|---:|---:|
| A |16|1.66079|0.73806|
| B |14|1.69356|0.74512|
| C |14|1.69356|0.74512|
| D |14|1.71588|0.75274|
| E |14|1.69356|0.74512|

A to B gained zero winners and lost two. All other adjacent comparisons gained and lost zero. Secondary post hoc check admitting delays up to an hour with identical active fields added four races. A won 19/37, all other arms 17/37. Seven changed rosters remained excluded. No comparable full-ticket ROI or day-level interval. The 16th has a scorecard only, before full result retention. The 18th was in progress. Do not use this pilot to change model weights.

## Reproduction notes

Use python -m research.astra_pilot in an isolated checkout with private data outside version control. Files under data/ use prefixes 0, 1, 2 in date order immediately followed by forecast.json, receipt.json, candidate-pool.json and day-board.json from the pinned original runs. Use 1res.json for the 17th results-history file and tips.json as an array of [UTC archive commit time, feed rows] pairs from expert-research covering the previous and current Brisbane dates through each capture. No private inputs are included. The local run used the pre-start selectable function extracted from monty_operations.py and the imported selector modules from the project. This is a fixed pilot, not a scheduled job. Only annualised or long-run claims supported by independent future evidence should be considered.
