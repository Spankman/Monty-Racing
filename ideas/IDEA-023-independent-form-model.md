# IDEA-023: Independent Form Model
Status: DEVELOPMENT COMPLETE / CONFIRMATION BLOCKED | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: Work (development); Cody (evaluation)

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

## FORM-01 Betfair development · 7 December 2026

Owner switch #559 comment 7467217959 and Cody's DONE #561 comment 7467248449. [Protocol](https://github.com/Spankman/Monty-Racing/blob/1d7e9b62fd824c3becbb6da69dc09679394b0cb5/research/FORM_MODEL_PREREGISTRATION.md). SQL read-only date predicate restricted AU thoroughbreds to 2020–2023. Of 68,360 archived markets, 67,933 met the unique winner, flat-category, runner identity/saddlecloth and complete BSP criteria; 659,213 runner records. Use retrospective starters as the denominator under owner approval. Outcome-linked prior results use strictly earlier archive meeting days, not attested publication timestamps. Exact selection ID + casefolded name preserves a conservative observed-history proxy without bridging fragmented IDs. No 2024 rows accessed. No prediction file can be frozen for a yet-undesignated prospective cohort.

History depth ≥1 / ≥3 / ≥5 / ≥10: **313,172 / 82,166 / 23,357 / 1,640** runners. Three/five/ten prior place rates populated for **80,709 / 22,600 / 1,531** runners. Place means recorded Betfair two- or three-place settlement in a complete place market, without inventing exact finishing rank. Earlier track, distance band and same coarse type win-rate available for **95,404 / 209,097 / 217,564**. Distance and class bins are coarse and use the archived race-type code. No trainer/jockey/sectional inputs, no fabricated rank. Missing tab/invalid BSP or outcome and rejected markets excluded at field level. Cold history is unknown rather than debut.

Held-forward development uses 2020→2021, 2020–21→2022, 2020–22→2023. Selection and tuning were confined to development; common validation denominator 51,165 races. Table CIs are paired day-bootstrap differences vs recalibrated BSP and descriptive after development selection. Confirmatory Holm assessment remains reserved for Cody. 5% commission applied to positive net per race. No stake or live execution claim.

| Variant | Log loss | Brier | 95% day interval for difference | Top-pick BSP proxy ROI |
| --- | ---: | ---: | ---: | ---: |
| recalibrated_bsp | 1.78070669 | 0.77471406 | 0.00000000 to 0.00000000 | -2.65% |
| raw_bsp | 1.78069986 | 0.77471024 | -0.00003513 to 0.00002089 | -2.65% |
| core_blind | 2.22006916 | 0.88603968 | 0.43217036 to 0.44648684 | -4.43% |
| core_blend | 1.78072366 | 0.77472236 | -0.00001039 to 0.00004406 | -2.62% |
| 02_recent_form_trip_blind | 2.21931681 | 0.88531848 | 0.43139011 to 0.44580874 | -3.27% |
| 02_recent_form_trip_blend | 1.78074466 | 0.77473422 | -0.00000836 to 0.00008500 | -2.67% |
| 03_track_trip_blind | 2.21994480 | 0.88600184 | 0.43205897 to 0.44639106 | -4.52% |
| 03_track_trip_blend | 1.78072810 | 0.77472443 | -0.00001662 to 0.00005899 | -2.65% |
| 04_race_type_record_blind | 2.21912455 | 0.88581696 | 0.43121590 to 0.44550499 | -4.13% |
| 04_race_type_record_blend | 1.78072768 | 0.77472463 | -0.00001359 to 0.00005555 | -2.63% |
| 05_prior_bsp_residual_rest_blend | 1.78075708 | 0.77473250 | -0.00003639 to 0.00013391 | -2.72% |
| 06_beaten_favourite_trip_change_blend | 1.78075470 | 0.77473058 | -0.00003538 to 0.00012879 | -2.66% |
| 07_distance_place_roughie_profile_blind | 2.22005492 | 0.88603559 | 0.43214310 to 0.44647219 | -4.20% |
| 07_distance_place_roughie_profile_blend | 1.78072395 | 0.77472303 | -0.00001138 to 0.00004559 | -2.63% |

Exact rank × rest omitted: exact prior finish rank beyond first is unavailable. Historical favourite and market residual inputs are blend-only. None of the fitted blends beat recalibrated BSP on the development comparison. The best primary core blend's final fitted form slope is 0.00000563, effectively zero. Flat backing of all $10+ BSP runners contributed 313,951 stakes with −6.66% net BSP proxy ROI (95% day interval −9.19% to −4.03%), allowing same-market net commission. These are historical descriptive results.

**DONE** — frozen development models and [handoff to Cody](https://github.com/Spankman/Monty-Racing/issues/561#issuecomment-7467320179). [Code](https://github.com/Spankman/Monty-Racing/blob/7f4bb630ccf0ac74a6b6885b9b616c5c55048f63/operations/audit/betfair_form01.py) · [Frozen coefficients, transforms, coverage, calibration and development roster digest](https://github.com/Spankman/Monty-Racing/blob/7f4bb630ccf0ac74a6b6885b9b616c5c55048f63/operations/audit/FORM_01_BETFAIR_DEVELOPMENT_20261207.json). Synthetic exclusion, same-day, target-outcome and BSP isolation checks passed. **BLOCKED** — untouched confirmation. Prior form studies exposed 2024, which remains closed to Work. Cody's proposed prospective alternative awaits separate owner designation and compatible coverage. $0; no provider calls or production changes.


### Cody #561 · predictive-edge directive checkpoint

FORM-02 freeze validation rejects changed candidate, feature contract, comparator, evaluator or cohort-policy bytes, post-publication features, stale market quotes, duplicated races and market-dependent features in the blind component. Four synthetic tests passed. Candidate and cohort remain unlocked pending verified decision-time evidence. #595 retains the FORM-01 no-refit diagnostic and null development result. Betfair private branch resolved at `a01307e8f71e6aa29aa0965e21a13ffbf760289a`; its current commit contains connection aggregates. The documented owner Library SQLite was unavailable locally and neither archive metadata nor a differently constructed export proves the pinned roster. No provider calls or spending.

**FORM-01 locked retrospective · 7 December.** DONE on 16,992 races. Frozen form blend and recalibrated BSP were effectively tied. [Aggregate result, provenance and next evidence gates](../research/FORM_01_LOCKED_2024_DIAGNOSTIC.md).
