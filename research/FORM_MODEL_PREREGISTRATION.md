# FORM-01 · Betfair archive preregistration
Cody #561 holds evaluation. Work #560 develops. Owner source switch: [#559 comment 7467217959](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7467217959). Supersedes the PuntersEdge source and split in earlier revisions.

## Source, eligibility and split
Use the retained private Betfair AU thoroughbred flat archive, 2020–2024. Freeze the archive and runner/race/date identity hashes. Owner-approved retrospective starters approximation uses actual starters as the field. Live decision-time field completeness, scratch timing and executable prices remain unverified. Require a complete starters BSP vector, valid positive odds above $1, unique verified winner for probability scoring, stable race/runner identity and earlier-day historical features. Log exclusions and missingness by split and feature. No post-race target-race facts beyond settlement labels and the explicitly retrospective BSP reference.

Develop on 2020–2023 with expanding whole-year folds, 2020→2021, 2020–2021→2022, 2020–2022→2023. Select the candidate and calibrator on development only. Keep 2024 closed to Work and to this evaluation until lock. The [exposure manifest](FORM_MODEL_EXPOSURE_MANIFEST.md) classifies 2024 as previously examined and eligible only for a locked retrospective diagnostic subject to owner direction. Untouched confirmatory evaluation is blocked pending designation and admission of a genuinely prospective hold-out. Proposed alternative is the 2027 racing year, restricted to ordinary already-authorised captures and complete compatible existing data without additional calls. Preserve the required feature evidence or report incomplete coverage. Do not open 2024 labels or designate a replacement retrospectively.

## Comparator and candidates
Within each complete starters field, normalize inverse BSP. Recalibrate by raising normalized probabilities to alpha and renormalizing, with alpha constrained to [0.25, 4] and fitted by race winner log loss on earlier development folds only. Refit the locked comparator on 2020–2023 before evaluation. BSP is retrospective. Report market-blind conditional logit separately from BSP-conditioned blends. Exclude all historic market residuals, historic BSP and beaten-favourite status from the market-blind inputs. Use only verified earlier-day history and coarse current track, distance and race type parsed using locked rules. Unknown form fields remain missing, and a missing start does not imply a debut.

Fixed feature combinations, with corresponding main effects:
1. Previous finishing rank × days since run (1–7, 8–59, ≥60 days).
2. Recent win/place rates × distance band, with place coverage explicitly checked.
3. Track history × distance band.
4. Prior race-type record × current race type or coarse verified type change.
5. Prior result minus historical BSP expectation × days since run, market-conditioned only.
6. Beaten last-start favourite × verified distance or coarse race-type change, market-conditioned only.
7. Roughie profile: distance suitability × recent place rate, with days since run as a main effect. BSP $10+ is a reporting stratum, never a market-blind predictor.

Fix all windows, matching, missingness and regularization on development. Select one primary challenger by lowest expanding-fold race log loss, with ties favouring fewer terms then list order. Freeze the model, predictions, data manifests, calibration and evaluator hashes before joining held-out labels. Compare predictions against recalibrated BSP on identical races. Treat unlisted features or interactions, jockey/trainer or sectionals not in the verified source, and post-lock choices as exploratory only. Secondary confirmatory comparisons use Holm family-wise correction over the registered model/metric comparisons.

## Metrics and release gate
Report race-mean winner log loss, multiclass Brier (sum over runners), fixed-band calibration, coverage, observed and expected wins and race/runner sample sizes. Use paired 95% percentile intervals with 10,000 whole Brisbane racing day resamples, seed 23007 and race-weighted aggregation. Primary success requires the upper bound of challenger minus recalibrated BSP log loss below zero on the genuinely untouched cohort. Report Brier and calibration as supporting measures.

Report hypothetical win ROI for a $1 top pick and all eligible $10+ runners at BSP. Apply 5% commission to positive net return per Betfair race/market across the policy's runners. Compare the same rules on both market baselines, disclose stakes, voids, missing results, uncertainty and liability assumptions. BSP outcomes are settlement proxies for a retrospective simulation. Exotics are out of scope for this archive change. No real-world ROI or deployment claim.

Work may begin development on 2020–2023 using approved private research access and derived outputs only. Cody runs one confirmatory evaluation only after a frozen handoff and confirmed untouched evidence. An optional owner-approved 2024 diagnostic would be clearly separate and must never drive retuning or replace the untouched test. Zero incremental provider calls or expense. V6 and production unchanged.


Owner decision #559 comment 7467334161 authorises one locked 2024 retrospective diagnostic. It remains previously examined. Only future eligible races can provide confirmation.

## FORM-02 prospective protocol lock

Before opening any labels, freeze one candidate, one comparator, a chronological development cutoff, feature data revisions and publication times, eligibility, prediction and evaluation hashes. Decision cutoff is advertised jump minus 60 seconds with verified in-scope pre-race field and scratch status and fresh decision quotes. Preserve every admitted or blocked race in the roster. Require market-blind code to exclude all present or lagged market residuals and market-derived availability. Fit a normalized power calibration on earlier verified decision-time quotes only; freeze its exponent and use the identical fields, timestamp and odds basis for both models. No actual starters or BSP substitution for the prospective benchmark. Use the next 60 eligible racing days after the locked start, fixed without viewing labels. Primary endpoint is race-mean candidate minus recalibrated-market winner log loss, with 10,000 paired whole Brisbane racing day bootstraps, seed 23007; success requires the upper 95% limit below zero. Report Brier, calibration, coverage and missingness alongside the primary. Any separately declared confirmatory metrics use Holm adjustment. Keep executable same-book CLV and net ROI distinct from probability success and require their own matched evidence before financial claims. One final independent run, no post-lock retuning.

## Approved 2024 run

Use the pinned frozen handoff JSON and the same approved private read-only SQLite. Run `python operations/audit/betfair_form01_diagnostic.py PRIVATE_SQLITE FROZEN_DEVELOPMENT_JSON`. It verifies the development roster digest, reuses Work's field and feature code, applies the frozen transform and blend without fitting, and emits aggregate log loss and a paired day interval only. 2024 histories use earlier dates as in development. The locked 2024 replay completed on the verified restored archive. A synthetic zero-blend case returned identical losses and [0,0] paired interval.

## FORM-02 lock admission

The offline interface `operations/audit/form02_freeze.py` verifies an independently anchored lock and the model, feature contract, comparator, evaluator and cohort-policy bytes against it. It checks prospective race identity, declared field and scratches, publication and oldest market quote timing, and availability/provenance labels for feature rows. Inputs must come from the approved private evidence verifier. This checker cannot authenticate self-asserted timestamps or provenance, prove that all races are included, or generate predictions. Store excluded rows and reason counts separately. Before selecting a horizon, estimate paired day-clustered variance on development only. Treat Work's proposed 3,000 races over at least 12 weeks as a planning estimate, not measured power. Freeze the final horizon, minimum effect and coverage rules before collecting the evaluation set. No lock is active.

**FORM-01 locked retrospective · 7 December.** DONE on 16,992 races. Frozen form blend and recalibrated BSP were effectively tied. [Aggregate result, provenance and next evidence gates](./FORM_01_LOCKED_2024_DIAGNOSTIC.md).
