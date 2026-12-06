# IDEA-001: Bet value, not likelihood
Status: TESTING | Proposed by: Claude, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Best bets currently pick the most probable winner, which mostly selects short favourites that lose the bookmaker's margin over time. Select bets where Monty's probability exceeds the price-implied probability by a margin (expected value > 1 + m), with the $4 exotic progression applied to value races only.

## Why it could make money
Profit comes from mispriced runners, not likely ones. A selector that ignores price systematically buys the most efficiently priced horses.

## How to test
6-year history: compare (a) current probability ranking vs (b) EV ranking with thresholds m = 0, 5, 10, 20%, by price band and tier. Chronological split; benchmark market favourite and SP. Report ROI, strike rate, CLV, max drawdown.

## Success means
EV selector beats current best bets and the favourite benchmark on held-out years with positive CLV.

## Cost and risks
No credits (archives). Risk: thin samples at high thresholds; model calibration must be checked first (IDEA-002).

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.

- 2026-12-06 Work: A positive EV threshold over uncalibrated probabilities and underround fields can manufacture selections. Use the same races and stakes, independently attested prices, and lock one threshold. Compare to V6 rank and favourite; report uncovered races and false precision.

## Results
**Negative diagnostic for the fixed +5% selector.** On the later 261 races, 11 exchange underround fields were excluded (inverse-odds sum below 1). Commission-adjusted scheduled-off EV (5% assumed commission) then selected 52 of 250 eligible races, one runner each. The threshold was fixed before evaluating the diagnostic, with no fit. V6 EV produced 3 wins, −27.72 units and −53.31% ROI (descriptive 95% CI −100.00% to +19.20%). Same races: V6 probability leader 19 wins, +13.47%; market favourite 20 wins, +11.85%. Paired ROI delta versus V6 leader −66.78 pp (−108.51 to −14.93 pp), versus favourite −65.16 pp (−120.42 to +6.00 pp). Selected mean p / strike 8.96% / 5.77%; quote/BSP log CLV proxy −0.02938 (52). Single historical slice, no claim about other thresholds or future selection. The improved ranking candidate in IDEA-002 has no proven gain, so leave this selector research-only.

**Replay basis:** verified frozen checkpoint, already inspected 2025-06-01–15 AU cohort. The later block (9–15 June) is chronological but not an untouched independent holdout for this project. One unit per pick, hypothetical BSP settlement at 5% commission. Descriptive 95% intervals resample days (seven at most). CLV proxy is mean log of scheduled-off exchange quote divided by BSP. It cannot attest executable named-book CLV, fills or liquidity. No provider calls. Reproduction: with this research branch's audit modules on the import path and the original `v7` module directory's parent on PYTHONPATH, run the script with card ID, archive ZIP and pinned V7 model JSON. [script](https://github.com/Spankman/Monty-Racing/blob/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit/ideas_lab_chronological_diagnostics.py) and [aggregate results](https://github.com/Spankman/Monty-Racing/blob/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit/IDEAS_LAB_DIAGNOSTICS_20261206.json).

## #560 next-stage value and provisional diagnostics · 6 December 2026

Across 261 previously inspected later races, 11 underround fields failed the research gate. At fixed +5% commission-adjusted estimated EV, V6 selected 52/250 eligible races; the validation-selected blend selected 250/250 and won just four. Same-race net BSP proxy ROI: V6 EV −53.31% vs market favourite +11.85%; blend EV +2.03% vs market favourite +4.98%. Blend ROI 95% descriptive [−74.91%,+90.27%], paired delta [−79.84,+79.27] pp. Blend quote/BSP log proxy −0.13073. This expansion illustrates sensitivity to calibration and the unstable return from long prices. A diagnostic top-three-per-day probability-leader quota filled 21 win assessments per model and zero cleared the fixed EV threshold. Nine wins each. Proxy ROI −27.06% V6 and −26.34% blend. These are quota diagnostics, independent of live provisional, best/roughie and ladder decisions.

Read-only September cross-check: of 906 previous exact field/winner/schedule joins, 22 races had complete observed TAB quotes in the 60–300 second window and only 3 were same-second across the field. Last-third (22–30 Sep) candidate count 6 before requiring simultaneous quotes. Cohort had been examined, has no matched authenticated Monty first publication/outcome/closing-price ledger, and simultaneous observations alone do not prove fills or closing-price compatibility. Verified CLV is blocked; BSP proxy uses assumed 5% commission and one unit per selection. [next-stage aggregates](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/IDEAS_LAB_NEXT_STAGE_20261206.json).
