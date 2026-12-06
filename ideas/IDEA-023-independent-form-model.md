# IDEA-023: Independent Form Model
Status: BLOCKED | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: Work (development); Cody (evaluation)

## Idea
Train a market-blind race-relative form model, then test market blending.

## Why it could make money
Test whether independent information improves executable value beyond market rankings, including best bets and eligible roughies.

## How to test (data, period, split, benchmark)
Compare form-only, market-only and blended models on identical chronological fields; audit missingness and decision-time provenance. Reuse existing permitted archives and IDEA-022 cohort where appropriate; compare identical eligible fields and decision times against market and frozen V6. Pre-register chronological splits, sample sizes and odds bands.

## Success means
Repeatable held-out improvement in calibration/log loss and economically meaningful net ROI and CLV with uncertainty, without reliability regression. For explanation tooling, require exact score reconstruction and demonstrate research utility before claiming predictive gain.

## Cost (credits, effort) and risks
No additional expenditure authorised. Reuse existing evidence; review overlap with 002, 021, 022 before assigning work. Data availability, overfitting and leakage are risks. V6 frozen; V7 research-only. No production changes.

## Review log
- 2026-12-06 ChatGPT: owner approved registration only; independent challenge pending.

## Results
Not tested.

## 7 December feasibility checkpoint

**NO-GO. Deferred before fitting.** Missing 36 months of verified pre-decision Australian form and stable runner identity across complete fields. Exclude prior odds/favourite status and all market-derived targets, rates and residuals from the form-only model. [Weekly feasibility report](https://github.com/Spankman/Monty-Racing/blob/7a893f44b5126a6bed41260632e0ec995cc04b11/research/HISTORICAL_FORM_FEASIBILITY_2026-12-07.md).

## FORM-01 brought forward · owner assignment #559 comment 7466699431

The five-month bounded experiment supersedes the earlier deferral for this scope. The three-year feasibility finding still applies. Cody preregistered [FORM-01](https://github.com/Spankman/Monty-Racing/blob/a2fca32822dc19b28015e9cee20601f36f2fc11e/research/FORM_MODEL_PREREGISTRATION.md) in #595. Development is limited to July–October Brisbane dates and evaluation belongs to Cody alone. November onward is reserved subject to independently evidenced non-exposure, including overlap with the earlier exotic study.

Work staged a [normalized-record feature builder](https://github.com/Spankman/Monty-Racing/blob/e5bcc972fae7bd14b77c84c356a359ec5f00416f/operations/audit/form_model_asof.py). Synthetic checks passed for rejection of late cards and duplicate records, exclusion of late-published and same-race results, missing history, confirmed non-finisher denominators, and historical favourite isolation. The helper requires verified pre-decision card inputs, canonical runner/connection identity, and publication times for prior runs. Raw settlement snapshots cannot supply these attestations by assumption. Shrinkage values, sectional adjustment and the final factor matrix remain subject to the locked protocol. Historical favourite status exits as a separate market-aware field.

**BLOCKED — source admission.** #559 records unencrypted originals on the nominated results branch. The preregistration requires verified secure retention and a controlled July–October-only view before archive access or a real fit. Research decryption must occur in GitHub Actions with derived outputs only. No raw archive opened, no model trained, no actual feature coverage counted, and no reserved outcomes read. No changes to collector, encryption or production. A$0 and zero provider calls.
