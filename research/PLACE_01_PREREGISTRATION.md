# PLACE-01 — prospective test of IDEA-028 (place-market overlays)

**Registered:** 8 December 2026, before any prospective capture exists. Claude, #562; owner directive of 8 Dec (Priority 1). Independent validation: Cody (#561).
**Status of evidence:** retrospective only. The final-price signal is in `ideas/IDEA-028`. No live or executable returns have been shown.

## 1. Retrospective sensitivity (8 Dec, Betfair archive 2020 – Nov 2026, 113,491 races, 1.09M place bets)
Value = Harville place probability (from de-margined win BSP) × place BSP. 5% commission unless stated. Day-clustered 95% intervals.

**Commission and price slippage** at value >1.20:

| Commission | Slippage | 2020–23 | 2024–26 |
|---|---|---|---|
| 5% | 0% | +6.4% [+1.1, +12.6] | +7.1% [+0.1, +14.9] |
| 5% | 5% | +3.4% | +4.1% |
| 5% | 10% | +0.4% | +1.1% |
| 7% | 0% | +5.1% | +5.9% |
| 10% | 0% | +3.3% | +4.0% |

The edge is thin. It survives commission, but not much price slippage.

**Most stable pocket:** place price $1–$4 with $200–$1,000 matched place volume.
- Place $1–2: **+2.3% [+0.8, +3.9]** and **+3.3% [+1.7, +5.1]**.
- $200–$1,000 volume: **+4.0% [+1.1, +6.7]** and **+4.1% [+1.9, +6.2]**.

**Higher place prices** ($4–10: +13.4% / +18.9%; $10+: +38% / +26%) show bigger returns, with wider intervals.

**Threshold sweep:**

| Value threshold | 2020–23 | 2024–26 | Note |
|---|---|---|---|
| >1.10 | −0.3% | +0.6% | |
| >1.15 | +1.5% | +2.4% | |
| >1.20 | +6.4% | +7.1% | |
| >1.25 | +11.9% | +15.0% | |
| >1.30 | +18.8% | +24.0% | Lower intervals touch zero |

**By class:**
- Maidens: +16.5% / +10.1%.
- Handicaps: +3.7% / +4.9%.
- Class 1–6: −5.4% / +9.6%.
- Listed/Group: +4.5% / +0.7%.

## 2. Capture (read-only; owner's home runner; `operations/place_capture.py`)
- **What:** AU thoroughbred WIN and PLACE markets. Snapshots at **T−300, T−180 and T−60 s** (±25 s), each with:
  - projected BSP (near and far)
  - best three back and lay prices with sizes
  - total matched
  - `isMarketDataDelayed` and `lastMatchTime`
- **Outcomes and final BSPs** come from the Betfair monthly archive (already collected) or the market result after settlement.
- **Storage:** encrypted to the owner certificate in the private archive, branch `place-capture` (Betfair written permission, 8 Dec 2026). Public GitHub receives aggregates only.
- **Never bets.** `betfair_exchange.READ_ONLY` refuses every non-read call (tested).

## 3. Decision rule (fixed now)
1. At each offset, de-margin the **win** near prices into probabilities.
2. Use Harville to get each runner's place probability for k = the place market's `numberOfWinners`.
3. **Value** = place near price × place probability.
4. A **signal** is value > 1.20 at that offset.
5. Fields of 5–14 runners. AU flat only. Races with any runner missing a near price are excluded.

## 4. Hypotheses
- **P1 (primary):** T−60 signals return > 0 at **actual place BSP**, after the owner's actual commission rate (5%, 7% and 10% reported).
- **P2:** returns are ordered T−60 ≥ T−180 ≥ T−300. Information builds toward the jump.
- **P3 (secondary, pre-declared pockets):** maidens; handicaps; place $1–$4 with ≥$200 matched place volume at T−60.
- **P4 (execution):**
  - the share of T−60 signals still > 1.20 at final BSP
  - the slippage distribution (final place BSP vs T−60 near price)
  - delayed-data staleness (T−60 time minus `lastMatchTime`)
- Class comparisons (Maiden, Handicap, Class 1–6, Listed, Group; benchmark bands if Work recovers them) are reported descriptively.

## 5. Success, futility and sample
- **P1 supported:** mean ROI > 0 with a day-clustered 95% lower bound > 0, **and** the result holds at 7% commission.
- **Futility at the 4-week interim:** mean ≤ 0 with an upper bound < +3%. Stop P1.
- **Minimum:** 2,000 T−60 signals or 8 weeks, whichever is later. No threshold tuning after registration. Amendments are dated and apply forward only.
- **Even if supported:** this justifies a **manual, owner-approved trial** only. No automatic wagering, ever, without a separate owner decision.

## 6. Known risks
- **Delayed app key.** The owner's Betfair key is the free delayed key (data up to about 3 minutes old). A "T−60" snapshot may reflect T−240 prices. P4 measures this. If staleness is large, a live key (one-off Betfair fee; **owner approval required**) or a different design is needed.
- **Thin liquidity:** small place pools may not absorb stakes at BSP. Matched volume is reported with every result.
- **Runner availability:** the home runner must be up during racing hours.
  - Plan B: run the capture interactively from `run.cmd` (no admin rights needed).
  - Plan C: approximate from the monthly archive's pre-play place averages. This proxy is weaker: −2.4% / +4.0%.

## Amendment 1 — 9 Dec 2026 (before any outcome was examined)
**Evidence.** Freshness audit of the first full capture day (8 Dec): [run](https://github.com/Spankman/Monty-Racing/actions/workflows/monty-place01-freshness.yml), aggregates only, `operations/place01_freshness.py`.
- 182 snapshots across 31 races and 9 venues; WIN and PLACE equally.
- `isMarketDataDelayed` = **100%**, which confirms the delayed app key.
- Best back price is present for **100%** of active runners.
- Projected near BSP is present for **0%**. Betfair returns no projected SP under this key.
- Last-match age at capture: median 104 s at T−300, 98 s at T−180 and 73 s at T−60. The 90th percentile is about 171–179 s. About 8–9% of snapshots exceed 180 s.

**Change (forward only; no outcome has been looked at).** §3 used projected near prices. Those are unavailable, so the **decision price is the exchange mid** at each offset:
- mid = √(best back × best lay) when lay/back ≤ 1.5; otherwise the best back
- applied to WIN (for Harville de-margining) and PLACE (for value)

Execution is still at **actual place BSP** from the monthly archive. P4 now measures mid-to-BSP slippage directly. Everything else in this document is unchanged: threshold, hypotheses, sample size, futility rule and no wagering.

**Implication.** With a delayed key, "T−60" prices can be up to about 3 minutes old. Results will be reported as **delayed-key results**. A live key costs money and needs owner approval; it has not been requested.
