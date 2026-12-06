# IDEA-002: Blend Monty with the market (Benter)
Status: TESTING | Proposed by: Claude, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Combine Monty's probabilities with the market's in a conditional-logit second stage: p_final ∝ exp(a·log p_monty + b·log p_market). Bet where p_final × odds > threshold.

## Why it could make money
The market is strong; published syndicate results (Benter, Hong Kong) came from model + market blends betting the difference, not from beating the market alone.

## How to test
Fit a, b on early years, test later years; compare log-loss, calibration and EV-selector ROI vs Monty alone and market alone.

## Success means
Blend improves out-of-sample log-loss over the market alone and lifts IDEA-001 ROI.

## Cost and risks
No credits. Builds on PI overlay machinery; V6 stays frozen (blend is a layer).

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.

- 2026-12-06 Work: V6 already embeds market probability. The second logit can mainly shrink or sharpen the existing market rather than add form. Compare with raw market and market-only temperature fitted on the same earlier races. The archived price basis cannot validate a live overlay.

## Results
**No incremental gain on the chronological diagnostic.** Fit non-negative log weights on 323 races (1–8 June), test on 261 races/2,680 runners. Blend weights V6 0.8419 / market 0.0000; market-only temperature exponent 0.8327. On the later block, log loss / race Brier: raw market 1.86706 / 0.79687, V6 1.86934 / 0.79866, calibrated market 1.87014 / 0.79846, blend 1.87134 / 0.79961. Paired blend-minus-calibrated loss +0.00120 nats (95% CI −0.00511 to +0.00806). One top pick each: blend/V6 +2.05% net proxy ROI (−5.45% to +10.97%), market +5.74% (−6.78% to +19.27%). Mean pick probability vs strike: blend 30.20% vs 34.48%; raw market 34.18% vs 36.02%. Mean quote/BSP log CLV proxy −0.00959 vs market −0.01010. Prior [#452](https://github.com/Spankman/Monty-Racing/pull/452) and #444 used larger overlapping archives and also did not establish added value at the off. Danger: #452's exchange-quote return table includes an optimistic underround-sensitive market baseline; do not carry it into the approval evidence.

Method reference: [Benter's original report](https://gwern.net/doc/statistics/decision/1994-benter.pdf). This diagnostic used a bounded second-stage blend with frozen V6, not a reconstruction of Benter's fundamental model. Stop tuning on this cohort. Wait for verified fresh, matched early decisions.

**Replay basis:** verified frozen checkpoint, already inspected 2025-06-01–15 AU cohort. The later block (9–15 June) is chronological but not an untouched independent holdout for this project. One unit per pick, hypothetical BSP settlement at 5% commission. Descriptive 95% intervals resample days (seven at most). CLV proxy is mean log of scheduled-off exchange quote divided by BSP. It cannot attest executable named-book CLV, fills or liquidity. No provider calls. Reproduction: with this research branch's audit modules on the import path and the original `v7` module directory's parent on PYTHONPATH, run the script with card ID, archive ZIP and pinned V7 model JSON. [script](https://github.com/Spankman/Monty-Racing/blob/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit/ideas_lab_chronological_diagnostics.py) and [aggregate results](https://github.com/Spankman/Monty-Racing/blob/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit/IDEAS_LAB_DIAGNOSTICS_20261206.json).

## #560 next-stage calibration · 6 December 2026

Reused the verified June 2025 cohort, split 169 fit / 154 selection / 261 later races (2,680 later runners across seven days). Previously examined dates preclude calling it an untouched holdout. Fit one market exponent (0.8010); chose a market-temperature adjustment and V6-minus-market log correction multiplier via validation only. The grid retained the full V6 correction (share 1.0), with no additional market-temperature multiplier. On the later block, log loss / race Brier: raw market 1.86706 / 0.79687; frozen V6 1.86934 / 0.79866; calibrated market 1.87309 / 0.79936; selected blend 1.87557 / 0.80102. Blend minus calibrated market 95% descriptive day interval [−0.00511,+0.01078] nats/race. V6 already contains market. Its log correction is not independent form probability. The separate four-fold [Work #242](https://github.com/Spankman/Monty-Racing/pull/242) tested standalone form and found no incremental uplift against its calibrated market.

The odds audit does not support one universal favourite–longshot adjustment. For frozen V6, $2–<$4 runners won 85 vs 77.02 expected, $4–<$10 won 89 vs 98.13 expected, and $20+ won 28 vs 25.67 expected. These are descriptive, overlapping race clusters. Raw market Brier was lower than V6 across all three archived class groups and both observed coverage bands. No independent dated venue-tier labels were established. Full-sample top-pick net BSP proxy ROI was +2.05% for V6 and the selected blend (95% descriptive −5.45% to +10.97%) vs +5.74% for market (−6.78% to +19.27%). No activation supported. [next-stage aggregates](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/IDEAS_LAB_NEXT_STAGE_20261206.json).

## Verification checkpoint · 6 December 2026

Read the owner-approved baseline `0ac763da451836c082e22b960e85e3d118d935f8`. Independently inspected the retained summary for [ordinary run 47598764428](https://github.com/Spankman/Monty-Racing/actions/runs/47598764428) using the pinned quote-archive digest definition. The v2 payload parsed, its embedded digest and marker matched the canonical race JSON, and race IDs were unique. It held 41 races and 378 runners, and 39 races had a complete fresh book at capture. No recorded market closures, authenticated forecast-publication events or settlement were in the summary. Capture coverage does not establish first-publication odds or the existence of a comparable final quote. This one board by itself cannot supply an independent cohort. [Cody evidence handoff](https://github.com/Spankman/Monty-Racing/issues/561#issuecomment-7450338226).

**BLOCKED** on joining decision-time odds to complete first-publication history with the receipt digest, as-of gate, official identity and settlement. CLV additionally needs a verified comparable close. Reuse #564 and retain excluded/missing counts per gate. The held-out block must be chronologically later, untouched for evaluation, and locked before scoring. Compare race-normalised raw market, market-only temperature, frozen V6, standalone form only where a genuinely independent point-in-time form forecast exists, and a blend fitted on earlier data; report paired day-clustered loss/Brier/ROI and CLV only on the documented common populations. No reruns of previously examined cohorts, candidate fitting, outcome reads, or new result metrics in this checkpoint. IDEA-001 and 006 remain queued behind 002. Incremental expenditure $0; zero paid research provider calls.
