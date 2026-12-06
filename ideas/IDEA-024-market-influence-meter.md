# IDEA-024: Market Influence Meter
Status: PROPOSED | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: unassigned

## Idea
Quantify market dependence using controlled market-feature ablations and rank/probability changes.

## Why it could make money
Test whether independent information improves executable value beyond market rankings, including best bets and eligible roughies.

## How to test (data, period, split, benchmark)
Compare full and market-free models with identical splits; distinguish attribution from causal effect. Reuse existing permitted archives and IDEA-022 cohort where appropriate; compare identical eligible fields and decision times against market and frozen V6. Pre-register chronological splits, sample sizes and odds bands.

## Success means
Repeatable held-out improvement in calibration/log loss and economically meaningful net ROI and CLV with uncertainty, without reliability regression. For explanation tooling, require exact score reconstruction and demonstrate research utility before claiming predictive gain.

## Cost (credits, effort) and risks
No additional expenditure authorised. Reuse existing evidence; review overlap with 002, 023 before assigning work. Data availability, overfitting and leakage are risks. V6 frozen; V7 research-only. No production changes.

## Review log
- 2026-12-06 ChatGPT: owner approved registration only; independent challenge pending.

## Results
Not tested.


### 7 December · Cody frozen benchmark verification

[Shared IDEA-024/026 report](../operations/audit/V6_MARKET_VALIDATION_20261207.md) verifies frozen saved aggregates, documents residual dependencies and provides offline paired replay tooling. Two synthetic tests passed. Original paired validation rows unavailable; no empirical CI, calibrated return or Ruffy variability claim. No provider spend or change to #564.
