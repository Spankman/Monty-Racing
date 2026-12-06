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

## FORM-01 encrypted source audit · 7 December 2026

Cody's independent exposure manifest and revised pre-registration are pinned at `e521eacfb958d17c31a0b34b2779a2e25a6402a0` (#595). Archive security cleared in #559 comment 7466933213. Read-only Actions runs 47716066126 and [47716209693](https://github.com/Spankman/Monty-Racing/actions/runs/47716209693) verified manifest ciphertext and recovered-data hashes using the owner recovery secrets. Only .cms entries dated July–October were read, with a second Brisbane date boundary on results. No plaintext or row-level outputs were posted. Scope: archive `be288c1d6e02cfce418fe2c1f85811fd73962634`; final audit workflow `ace7367fb08d4bb5c0c66bfa4e613cbca01aa7ef`.

| Coverage in the settled source | Observed |
| --- | ---: |
| Daily files, 9 July–31 October | 115 |
| In-range race-result records | 3,599 |
| Runner records | 42,179 |
| Race records without a runner list | 103 |
| Race records with distance / class / going fields | 3,583 / 1,683 / 3,476 |
| Runner records with barrier / weight / jockey / trainer field | 35,249 / 35,236 / 39,289 / 42,179 |
| Runner records with position / margin / runner last-600m field | 29,965 / 24,560 / 12,875 |
| Runner records with SP | 27,267 |
| Separate pre-decision card snapshots found in the settled source | 0 |

Name-key history proxy among 29,965 candidate result runners with a position: 17,312 had at least one earlier timestamped result, 3,460 at least three and 208 at least five. This uses provider horse references and prior result timestamps through the advertised off minus 60 seconds. It does not establish lifetime identity, independent scratch status, runner-field publication time or complete career histories. Counts above are field presence, not admitted feature coverage.

**DONE — development source audit. BLOCKED — model admission and fit.** The nominated archive is settlement evidence. It supplies no confirmed race fields and scratch status captured by the decision cutoff. Under #595, no race was admitted for fitting from these files alone. Need a permitted July–October pre-decision field/scratch snapshot join keyed by race and runner, with a complete SP vector and final unique winner for the shared modelling cohort. No factor fit, candidate freeze, handoff or performance estimate. Cody's November-onward outcomes stayed sealed. $0, zero paid provider calls, no production change.
