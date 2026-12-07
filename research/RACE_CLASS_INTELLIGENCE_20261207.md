# Race Class Intelligence · Independent baseline, 7 December

## Historical evidence and data quality

Existing [IDEA-022 aggregates](https://github.com/Spankman/Monty-Racing/blob/b0fe3b22dffead3f605a768a8b629cda4b02fe01/operations/audit/IDEA_022_DESCRIPTIVE_20261206.json) reconcile to 106,354 admitted Australian flat races across 2020–October 2026. Each row below represents one unique scheduled-off favourite per race. Expected wins use normalized scheduled-off quotes. ROI is retrospective BSP with an assumed 5% commission. Intervals are descriptive day-clustered observed-minus-expected differences in percentage points, without cross-class confounding or multiplicity correction.

| Retained broad type | Races / selections | Wins | Expected wins | Strike | Residual 95% interval (pp) | BSP proxy ROI |
|---|---:|---:|---:|---:|---:|---:|
| Class 1–6 | 16,513 | 5,991 | 5860.0 | 36.28% | 0.07 to 1.52 | -1.54% |
| Group/Listed | 3,664 | 1,218 | 1210.2 | 33.24% | -1.28 to 1.71 | -4.81% |
| Handicap | 49,297 | 15,893 | 15580.1 | 32.24% | 0.23 to 1.04 | -2.04% |
| Maiden | 25,801 | 10,124 | 9986.3 | 39.24% | -0.05 to 1.11 | -2.33% |
| Other | 11,078 | 4,144 | 4136.3 | 37.41% | -0.78 to 0.92 | -3.55% |
| Unknown | 1 | 0 | 0.3 | 0.00% | — | -100.00% |

Among 115,584 flat races after loader review, the existing study excluded 7,566 for unusable books/BSP and 1,664 for non-unique favourites. One admitted group label is unknown. These labels cannot supply exact BM numbers, split CL1–6, or split Group/Listed. The Handicap bucket mixes conditions. Exact class coverage and historical class provenance remain unmeasured. AU and NZ stay separate. Do not infer class from prize or promote coarse categories to exact ones.

## Engine and research audit

| Frozen term | V6 standardized weight | V7 standardized weight | Ranking implication |
|---|---:|---:|---|
| Current benchmark | −1.2463e−18 | +9.8746e−19 | A complete common race value cancels in race-normalized linear scoring |
| Current benchmark missing | −3.7769e−19 | +5.1635e−18 | A common missing flag also cancels |
| Benchmark change | +0.00130153 | −0.00005478 | Horse-specific and capable of changing rank |
| Benchmark change missing | −0.00707810 | −0.00420736 | Horse-specific coverage can move scores |

V6 uses the market offset plus a frozen linear correction. V7 uses its linear correction and temperature. Subtracting runner logits removes a shared race term regardless of its coefficient. This applies to common field size and trip as direct terms too. Horse-specific values and interactions such as barrier fraction × trip can still differentiate runners. No explicit current-class × runner-signal terms were found in the frozen input names. Inconsistent within-race class values indicate a source issue, not desired ranking variation. [V6 artifact](../monty_v6/results/frozen_model.json) and [V7 pin](https://github.com/Spankman/Monty-Racing/blob/efc51abb1595ef1eb8417e2d4e0d591f6d3c9378/v7/artifacts/fold_3_model.json). V7 pin: `efc51abb1595ef1eb8417e2d4e0d591f6d3c9378`. The attached engine input CSV records every frozen input and available value/missingness weight. Weights alone do not measure predictive value.

- **Ruffies:** [IDEA-022 matched diagnostic](https://github.com/Spankman/Monty-Racing/blob/1e540dc45b173a250ffb7fe3e020a00373e0b32e/operations/audit/IDEA_022_ROUGHIE_20261207.json) retained all 661,766 qualifying runners, 25,710 wins vs 25,893.8 expected and −8.11% BSP proxy ROI. Its seven comparisons controlled coarse race type, among other variables. A sparse decreased CL1–6 label is a lead only; the report supplies no exact-class interaction estimate.
- **Factors:** IDEA-021 found no repeatable matched-market edge across 24 tested screens. Prior form, class/gear and other recorded patterns remain pooled or weak. Reconsider class relief × opposition strength first only where class actually is verified, then beaten favourite × class and recent form × class. Retain all eligible losing runners. [IDEA-021](../ideas/IDEA-021-form-based-betting-systems.md)
- **Best bets and exotics:** Existing favourite results are a market baseline, not Monty best-bet attribution. The existing $4 SP-ranked proxy check covered 4,129 races with Q/TF/FF ROI −4.9%/−16.7%/−43.6% pooled. There is no published joined class-by-leg/dividend cohort. Preserve the production ladder and report each bet family separately. [Existing aggregate](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7466662564)
- **Missing evidence:** No per-exact-class runner totals, place rates, independent held-out calibration/log loss, selection ROI or executable CLV established. No signal qualifies for a class-specific weight or index.

## Predictive intelligence matrix

[Exact-class matrix](race_class_predictive_matrix.csv) uses U (untested within exact class) and I (inconclusive existing descriptive stratum). It covers the requested 20 classes and factor families. Coarse pooled evidence cannot fill exact-class cells. Map finishing positions/margins/consistency to Recent form; track/trip/first-up/fitness to Suitability; rider/travel/trainer intent to Connections; barrier/weight/claims to Setup; speed maps/tempo/interference to Dynamics; bias and wet suitability to Going; all market signals to Prices. The engine CSV independently enumerates every V6/V7 input.

## Validation and next priorities

1. **Highest readiness:** independently reconcile date/race/jurisdiction and original explicit class from retained authority or permitted published form vintages. Store raw label, benchmark number, source, timestamp and parse status. Keep age/sex restrictions, distance, venue tier, going, weight conditions, opposition and prize as separate columns; never impute the primary class. Run the existing offline evidence hooks and summarise unknown/ambiguous groups first.
2. **Promising hypothesis only:** on common races compare recalibrated market, frozen V6/V7, pooled market-offset form, fixed interactions and ridge-shrunk interactions. Estimate the shared coefficient plus a class deviation, shrinking small classes toward pooled on earlier days only. Predeclare class relief, form and market-gap interactions, with race-level log loss global paired test and class contrasts, day-clustered intervals and Holm secondary adjustment. Control for odds band, field size, trip, jurisdiction and date. No independent per-class engines.
3. **Blocked on joins:** class-specific best-bet, roughie and exotic returns need authentic forecast receipts, class vintages, identity/full finish/dividend evidence and matched quotes. Quote/BSP proxies stay separate from executable net ROI. Reuse #564 and FORM-02 for the same held-out races. All previously inspected dates are exploratory.

Plan A reused existing broad type aggregates; Plan B examined documented Betfair/authority/form evidence and did not open licensed runner data; Plan C adds conservative explicit class mapping and the factor matrix; Plan D verifies frozen ranking behaviour and sets the interaction comparison. Next input needed is an approved existing source with exact pre-decision class and complete race joins. No owner purchase requested. Zero provider calls or spend; two synthetic mapper tests passed. No production, model or selection changes.
