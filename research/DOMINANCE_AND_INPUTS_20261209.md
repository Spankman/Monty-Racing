# Dominance research and the live-input audit · 9 Dec 2026 (Claude)
Owner-approved 8 Dec (research only). Data:
- Retained Betfair monthly archive, AU only, 2020-01 – 2026-11: 117,987 races with 4+ BSP runners. Script `operations/audit/betfair_favourite_dominance.py`.
- Retained private forecasts, 6–8 Dec.

Aggregates only. $0, no provider calls.

## 1. Are favourites mispriced by field size? (all favourites, BSP, 5% commission, day-clustered 95% CI)
| Field | 2020–23 strike / implied / ROI | 2024–26 strike / implied / ROI |
|---|---|---|
| 4–6 | .433 / .440 / **−4.9%** [−7.8, −2.2] | .434 / .446 / **−5.1%** [−9.0, −2.1] |
| 7–8 | .380 / .380 / −3.5% | .394 / .389 / −2.1% |
| 9–10 | .346 / .343 / −2.2% | .357 / .349 / −0.8% |
| 11–12 | .317 / .315 / −3.5% | .318 / .315 / −3.0% |
| 13+ | .297 / .285 / −0.6% [−3.9, +3.1] | .298 / .286 / +0.1% [−4.1, +4.0] |

Favourites are priced almost exactly right. The one stable pattern is that **favourites in small fields (4–6) are slightly overbet**, at about −5% in both periods. Those are exactly the races V6's raw-probability ranking prefers.

## 2. Which ranking makes the better "3 best bets a day"? (favourite of each race, top 3 per day across all AU races)
| Rule | 2020–23 strike / avg BSP / ROI | 2024–26 strike / avg BSP / ROI |
|---|---|---|
| Raw win probability (current rule) | .617 / 1.67 / −1.7% | .637 / 1.63 / −0.8% |
| Gap to 2nd | .606 / 1.70 / −2.2% | .629 / 1.66 / −0.8% |
| **Field-size-relative** (p × runners) | .551 / 1.92 / −0.2% | .575 / 1.87 / **+1.1%** [−2.0, +4.5] |

The field-size-relative ranking trades about 6 points of strike rate for about 1.5–2 points of ROI. It points the same way in both periods, but **no interval excludes zero**. This is market-only data at BSP; TAB fixed odds carry a larger margin.

**Verdict:** nothing here is an edge. The field-size view is a mild improvement in *value*, not in picking winners, and it supports the 8 Dec finding about one-meeting clusters. It can be shown as a research column (the "dominance view") beside the official ranking. **No rule change.**

## 3. Why V6 ≈ market: live-input audit (follow-up to the 30 missing inputs of 25 Nov)
V6 has 55 inputs.

**Then:** the 25 Nov audit found 30 active inputs imputed in live scoring.

**Now:** a code source exists for every one of the 30:
- Betfair-history residuals (`betfair_history_enrichment`)
- jockey/trainer residuals (`connections_rides`)
- recency, distance and class change from RQ PDFs (QLD) and PE form
- gear and gelding from `history_bridge`

**Measured live coverage, 6–8 Dec forecasts:** a median of **0.58–0.63 of inputs per runner** by meeting, with **max 0.65 at every meeting**. So about a third of inputs are still never filled.

**Likely gaps:**
- the six going one-hot indicators (no live writer found by name)
- gear-change and weight-change inputs (historical bridge only)
- non-QLD recency and class where PE form is off (status NO_RACES in 4 of 42 runs)

**Next step:** a per-feature trace job. It would decrypt one day's snapshots inside Actions and count non-imputed values per input. Until then the model mostly falls back to the market. **Filling these inputs is the cheapest route to independent signal.** It needs no new data, only wiring.
