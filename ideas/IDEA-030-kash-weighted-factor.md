# IDEA-030 — Kash ratings as a weighted Monty form factor

**Status:** OWNER-DIRECTED — implementation and validation (8 Dec 2026). Not production.
**Lead:** Work (research). **Engineering and validation:** Cody. **Independent review:** Claude.

## Owner decision (8 December 2026, verbatim intent)
The owner keeps Betfair Hub "Kash" ratings despite the negative standalone backtest. Kash becomes an **individually weighted, switchable factor** inside the Provisional Intelligence overlay. It complements Monty and does not replace it. This supersedes the earlier "park Kash" recommendation.

The negative standalone result stands and stays in the Research Library:
- Work, #560 comment 7499472323; report at `ed5c658`, `research/BETFAIR_KASH_REPLAY_20261208.md`.
- 2024–Oct 2026: Kash-only log loss 1.828 vs recalibrated BSP 1.765.
- The Kash + BSP blend adds nothing (Δ −0.0000028, CI spans 0).
- All 8 BSP overlay thresholds lost 7–9% after commission.

## Why the question is still open (Claude review note)
The completed backtest asked whether Kash beats the **market**. It did not. This idea asks a different question: does Kash add to **Monty's own probabilities**? Monty is a form engine. Kash carries trainer, jockey and race-condition information that FORM-01 could not test. That is a fair, untested question.

The prior is modest, though. If the market already contains Kash's information, any gain on Monty's probabilities may only be Kash pulling Monty toward the market. That is the double-counting trap.

## Review requirements (Claude, set before results)
1. **Weight definition.** Log-linear pool inside the existing overlay:
   `log π_i = log p_i + w · (log k_i − log p_i)`, renormalised per race.
   - `p_i` is the frozen Monty probability.
   - `k_i` is the Kash probability: normalised inverse rated price, complete field only.
   - `w ∈ {0, 0.025, 0.05, 0.10}`. 0.05 is the provisional candidate.
   - Missing, stale or unmatched Kash for any runner gives w = 0 for the **whole race**. Neutral, no partial fields.
2. **Double-counting control.** Also test **residual Kash**: `k_i` with the market component removed (log k − log market). Kash only earns weight if the residual helps. Raw Kash beating baseline while residual Kash doesn't means it is just following the market.
3. **Leakage.** Use only ratings whose publication timestamp precedes Monty's capture time (before T−1). Historical "model results" files must be shown to be the as-published pre-race ratings, not refits.
   - The Hub file's publish time must be verified (HTTP Last-Modified / archive time) on a sample.
   - Prospectively, capture the live Hub file at the time of Monty's run and hash it.
4. **Cohorts.** Identical races and identical complete fields across all weights. Chronological split: fit/choose on the earlier period, report on the later period only. Day-clustered 95% intervals.
5. **Metrics.**
   - Overall: log loss and calibration; win and place strike rates.
   - Best bets: best-bet dominance, best-bet ROI at TAB-style SP proxy and BSP.
   - Roughies: hit rate and ROI at $10+.
   - Exotics: quinella, trifecta and first four box hit rates from the top 4.
   - All reported per weight.
6. **Subgroups (descriptive only unless pre-declared):** class, distance band, field size, odds band. No picking the best subgroup after the fact.
7. **Recommendation rule:**
   - Recommend `w > 0` only if the out-of-sample log loss improvement has a lower bound above 0 **and** best-bet/roughie ROI is not worse beyond noise.
   - Otherwise recommend w = 0 and keep the switch (owner's call).
8. **Switch.** Own `enabled` flag and `weight` in `provisional_intelligence.json`. Default `enabled: false` until the owner approves activation. Baseline probabilities and rankings are always kept alongside.

## Costs
$0. Kash is publicly published (Betfair written reply, 8 Dec: public data has no restriction). Raw ratings stay in the private archive anyway. Zero PuntersEdge credits.


Cody staged the exact pool and residual research arm, ID-only join, and switched-off encrypted archival workflow in #616. Three synthetic tests pass. See [implementation and pending verification](../research/KASH_PI_INTEGRATION_20261208.md).
