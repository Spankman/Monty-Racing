# A1/A2 coverage checkpoint • 20 December 2026

Branch research/astra-predictive-20261218. [Pre-outcome registration](PREREG_ASTRA_20261220.md), [ledger before code](https://github.com/Spankman/Monty-Racing/commit/36e2a1932a02639d0843348ab041fde11756c557) and [tested code](https://github.com/Spankman/Monty-Racing/commit/af35a4995bc9a1b3948956e21b0475697adfaccd). No outcome access or evaluation. No runner dispatch. No production change.

## Available aggregate evidence

Reused [development matching audit](https://github.com/Spankman/Monty-Racing/blob/f442a005c9cc9c5aa1fd352e588a36ab7474f25a/research/matching_dev.py) and [retained aggregate file](https://github.com/Spankman/Monty-Racing/blob/research/trainer-intent-20261216/research/MATCHING_DEV_20261216.json) from [49734717735](https://github.com/Spankman/Monty-Racing/actions/runs/49734717735). Rank availability is from the [separate Krok source audit](FORM_BLEND_PREREG_20261215.md).

|Year|Fields|Full field links|Starters|Linked starters|Krok rank missing, approximate|
|---|---:|---:|---:|---:|---:|
|2020|16,904|11,866|167,875|146,992|52%|
|2021|16,971|12,166|163,894|143,671|52%|
|2022|17,141|7,747|164,548|144,137|34%|
|Total|51,016|31,779|496,317|434,800|Different population|

61,517 unmatched starters. 19,237 fields lacked full matching under that procedure. Runner linkage was 87.61%, full fields 62.29%. In 2022 full-field linkage fell to 45.20% despite improved rank fill. These denominators reflect daily name, saddlecloth, venue and roster checks. They do not verify longitudinal horse IDs or four consecutive starts. Missing unplaced ranks can favour good recent performers, but the bias cannot be measured by multiplying aggregate rates.

Unmeasured for each of A, B4 and B2 are exact missing prior ranks, insufficient starts, chronology failures, conflicting records, eligible fields and Brisbane dates, including class and field-size breakdowns. No imputation. No pass for the 500-race and 60-date gate. These are minimums after final price and result matching as well.

## Reproduction and gates

Run python -m unittest research.test_astra_indices research.test_astra_coverage research.test_astra_gate from the repo root. 36 synthetic tests passed with PYTHONHASHSEED 17 and 991. No provider, archive decryption or production dependencies. Forecast arms and control inputs are implemented. Conditional regression, outcome metrics, calibration and uncertainty estimates remain deferred until verified matching. No estimate of morning returns.

The new [coverage entry](astra_gate.py) supersedes the old synthetic audit for real use. Supply coverage(manifest, approved, reader) with a separately authenticated digest allowlist for immutable outcome-free asof/YYYY.json bytes. The reader must resolve only exact pinned paths, without directory traversal or reading adjacent raw partitions. No live adapter or trusted digest set was available. Preflight all names before reads. No 2023 or later. Require certified AU thoroughbred roster, scratches, exact verified IDs and completeness of prior starts including missing ranks. One snapshot per target field with prior race rows only. Use [synthetic schema examples](test_astra_gate.py). No target result, BSP, payout or in-play fields. All timestamps must be offset-aware. Use Brisbane dates. Counts use first failure per runner, invalid rosters separate. Duplicate target IDs fail the batch. Individual historical copies must agree within a snapshot. Preserve earlier as-of evidence when a later snapshot differs.

B4 needs independent exact three-place settlement, full active roster, known place timestamp and exactly three positives. Prior inferred slots or ordinary place markets with changed terms do not qualify. B2 is a separate coverage diagnostic. Only consider an outcome study if short history dominates B4 exclusions. No changes to A1, A2 or the six-start prototype.

Next safe action is to verify a signed or independently pinned development-only as-of export, including source timestamp and place-term provenance, then confirm dedicated non-operational capacity before scheduling an aggregate coverage-only job. No raw rows in public outputs. No new spending.
