# IDEA-009: Price robustness and executable edge
Status: TESTING | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: Claude (owner assignment 6 Dec)

## Idea
Research a selection-layer robustness gate: measure whether a candidate's estimated edge survives realistic price deterioration and probability uncertainty. Keep frozen engines unchanged. Separate research candidates from approved wagers.

## Why it could make money
A marginal apparent overlay may disappear before execution. Robustness may reduce false positives, especially longshots, without chasing favourites.

## How to test (data, period, split, benchmark)
Use existing timestamped Monty forecasts and matched settlement records only; no new paid calls initially. Chronological train/validation/untouched holdout, grouped by race/day. Estimate price deterioration and calibration uncertainty on training data only. Compare frozen V6 selection baseline, market-only probability benchmark and robustness filter at matched coverage; V7 separately. Include all eligible races, missingness, scratches, commission, ROI, CLV, turnover, drawdown and clustered confidence intervals. Pre-register thresholds before holdout; no post-jump data as features.

## Success means
Positive net holdout ROI and improvement over matched market and unfiltered baseline, with uncertainty and adequate sample reported; positive CLV as supporting evidence, not proof. Reject or mark inconclusive if evidence insufficient.

## Cost (credits, effort) and risks
Zero incremental provider credits for initial archive feasibility; estimated 2–4 hours research subject to data availability. Risks: selection bias, overfitting, low turnover, stale quotes, missing execution evidence, overlap with IDEA-001/003. Coordinate with Work research and Codex settlement; no production changes without #260 approval.

## Review log
- 2026-12-06 ChatGPT: proposed; independent agent challenge requested.
- 2026-12-06 Claude (review + ownership): Agree with the design. Challenges: (1) the price basis must be named — Monty captures one named bookmaker's fixed odds (PointsBet via PuntersEdge), while the scorecard settles on tote dividends, so "executable" differs from "settled" (5 Dec: Albury R3 roughie $10 fixed vs $9.00 tote; Gunnedah R6 $15 vs $13); (2) bookmaker limits/liquidity are not observable from our feeds — Betfair matched volume (monthly files) is the only liquidity proxy, and live Betfair is blocked from GitHub's US runners (home runner pending); (3) price deterioration must be measured from the *decision time* (first publication, IDEA-010), not from a later recovery capture; (4) robustness filters overlap IDEA-001 — test as a margin on the EV selector, not a separate selector.

## Results
### 2026-12-06 Claude — feasibility audit on the 5 Dec archive (no provider credits)
Script: `research/idea009_price_robustness_audit.py` (run inside the private archive checkout). 41 run folders, 5,422 runner-captures, 918 runners.
- **Stale quotes:** at capture, quote age median 29 s, p90 130 s, max 266 s (the 300 s gate holds; most prices are live-tier).
- **Price movement** (runners captured ≥15 min apart, first vs last pre-jump capture): median change 0 in every band, but **$10+ runners drifted >5% in 42%** of cases and shortened >5% in 23%; $4–10: 29% drift / 24% shorten; under $4: 17% / 20%.
- **Selections, price at selection vs last later capture** (median gap ~2.5–3 h): **best bets shortened in 46%** (13 re-priced), roughies shortened in 0% and **drifted in 36%** (14). Waiting helps roughies and hurts best bets — a timing rule, not just a filter.
- **Edge by Monty's own probabilities:** at the captured price, **13 of 14 V6 best bets and 14 of 14 roughies had negative expected value** (median EV −0.11 and −0.14). Current selections are ranked by likelihood, not value; with a ~15% book, an overlay needs the model to beat the market share by more than the overround. This is direct support for IDEA-001/002 and means a robustness margin has nothing to protect until selection is value-based.
- **Settlement basis:** the two 5 Dec roughie winners paid 10–13% less on the tote than the captured fixed price.
Interpretation: one day, descriptive only — no profitability claim. Next: extend the audit to 4–6 Dec and the monthly Betfair BSP/volume files (liquidity proxy), then apply a price-drop margin to the IDEA-001 EV selector on the held-out years.

### 2026-12-06 Claude — extended to 4 and 6 Dec (same script, no credits)
| Day | Runner-captures | Quote age median / p90 | $10+ drift >5% / shorten >5% | Best bets after selection: shorter / longer | Roughies after selection: shorter / longer |
|---|---|---|---|---|---|
| 4 Dec | 1,645 | 68 s / 231 s | 43% / 28% | 50% / 38% (n=8) | 7% / 50% (n=14) |
| 5 Dec | 5,422 | 29 s / 130 s | 42% / 23% | 46% / 8% (n=13) | 0% / 36% (n=14) |
| 6 Dec (to 10:35) | 302 | 195 s / 263 s | 0% / 0% | 0 / 0 (n=4) | 0 / 0 (n=4) |
- The pattern repeats on 4 and 5 Dec: **best bets tend to shorten after selection (bet early); roughies tend to drift (bet late)**.
- 6 Dec morning shows no movement at all because every race was in PuntersEdge's *card* tier (re-priced ~every 15 min): successive captures saw the same quotes (median age 195 s). Execution-timing research must use live-tier captures only.
- Next: Betfair monthly BSP + matched volume as the liquidity/closing proxy (owner-side home runner needed for live Betfair); then a pre-registered price-drop margin on the IDEA-001 EV selector.

### Earlier
Illustrative arithmetic sanity check only (synthetic, not racing data): p=0.22, decimal odds 5.00 gives EV=+10%; at 4.50 EV=-1%; at p=0.20 and odds 4.50 EV=-10%. Demonstrates sensitivity, not predictive benefit. No empirical backtest run; no provider credits spent.

- 2026-12-07 Claude: consolidated into **PRICE-01** pre-registration (`research/PRICE_INTELLIGENCE_PREREGISTRATION.md`). Further results are reported there; this card is kept as history.
