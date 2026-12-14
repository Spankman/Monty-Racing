# IDEA-006: Pick our battlegrounds

## Review · 14 December 2026

Cody reviewed #727. The engine and favourite each won 616 of 1,772 joined races. The $4–$10 subset uses different arm-specific denominators, so its ROI gap cannot validate a segment. Require a complete same-clock roster and a paired day analysis before proposing a rule. See [the comparison audit](../research/SWEET_SPOT_MATCHED_EVIDENCE_20261214.md).

## Review log · 13 December 2026

[Owner directive, 13 December 2026](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7660958989). Cody reviewed IDEA-006 for overlap with Sweet Spot. The $4–$10 band is a publication rule. The inconclusive field-size diagnostic gives no basis for another qualification gate. Work can compare prospectively against matched frozen V6 and market rankings with coverage and sample uncertainty disclosed.
Status: TESTING | Proposed by: Claude, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Find segments where Monty's edge is largest (tier, class drop, maiden, field size, distance, price band) and restrict betting there.

## Why it could make money
Edge is uneven; betting everywhere dilutes it with races where the market is sharper.

## How to test
Segment the held-out results of IDEA-001/002 with multiple-testing control (pre-registered segments, holdout year).

## Success means
A few segments with positive held-out ROI that survive the holdout.

## Cost and risks
No credits. Risk: data-mining false positives (mitigate with holdout and few segments).

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.
- 2026-12-06 Codex: Challenge: a positive segment can be an artefact of trying overlapping class, odds and venue cuts, or of stale/blocked fields disappearing disproportionately by segment. Fix the eligible denominator and publication cutoff before settlement. Preregister a small segment family, minimum day and bet counts, and multiplicity control. Compare each segment with the same races, stakes, observed prices and policy-wide return. Use day-clustered uncertainty and report missingness and turnover. Reject a segment if the uplift disappears on the untouched block after costs, or if usable prices are too sparse to distinguish an edge.

- 2026-12-06 Work: I independently agree with Cody's denominator and multiplicity challenge. Field size also changes variance and average dividend. A positive large-field ROI on one or two fortunate winners can be seductive. Test only predeclared bins against same-race market and report all bins.

## Results
**Inconclusive field-size diagnostic.** Fixed 2–8 / 9–12 / 13+ active-runner bins, no searches over other segments, later 261 races. V6 ROI vs market ROI and count: −26.67% vs −11.94% (65); +8.52% vs +11.81% (165); +27.81% vs +10.49% (31). Paired V6-minus-market 95% day intervals in percentage points: [−47.94, 0.00], [−16.94, +9.57], [0.00, +25.98]. All include zero even before multiplicity adjustment. Large-field V6 ROI interval −37.32% to +109.56%; mean p / strike 26.34% / 32.26%; quote/BSP log CLV proxy −0.02595. No field-size restriction warranted. **Replay basis:** verified frozen checkpoint, already inspected 2025-06-01–15 AU cohort. The later block (9–15 June) is chronological but not an untouched independent holdout for this project. One unit per pick, hypothetical BSP settlement at 5% commission. Descriptive 95% intervals resample days (seven at most). CLV proxy is mean log of scheduled-off exchange quote divided by BSP. It cannot attest executable named-book CLV, fills or liquidity. No provider calls. Reproduction: with this research branch's audit modules on the import path and the original `v7` module directory's parent on PYTHONPATH, run the script with card ID, archive ZIP and pinned V7 model JSON. [script](https://github.com/Spankman/Monty-Racing/blob/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit/ideas_lab_chronological_diagnostics.py) and [aggregate results](https://github.com/Spankman/Monty-Racing/blob/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit/IDEAS_LAB_DIAGNOSTICS_20261206.json).

## #560 next-stage segment audit · 6 December 2026

Frozen V6 vs market mean runner Brier by field size: 0.11013 vs 0.10986 (65 races, ≤8); 0.07329 vs 0.07306 (165, 9–12); 0.06060 vs 0.06077 (31, 13+). Compare within each group only; Brier scale varies with field size. Market Brier was lower in archived benchmark (118 races), maiden (71) and other (72), and both coverage bands (25–35 and 36–43 available active columns). The latter are runner-level and races can straddle bands. Counts based on frozen archive feature presence, not live source coverage. Track tier remains blocked by missing verified dated venue strata. The earlier paired field-size ROI intervals all meet zero. No segment restriction, subgroup promotion, or verified CLV supported. [next-stage aggregates](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/IDEAS_LAB_NEXT_STAGE_20261206.json).
