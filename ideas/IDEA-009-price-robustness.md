# IDEA-009: Price robustness and executable edge
Status: REVIEWED | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: unassigned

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

## Results
Illustrative arithmetic sanity check only (synthetic, not racing data): p=0.22, decimal odds 5.00 gives EV=+10%; at 4.50 EV=-1%; at p=0.20 and odds 4.50 EV=-10%. Demonstrates sensitivity, not predictive benefit. No empirical backtest run; no provider credits spent.

## Independent challenge · 2026-12-06 Codex
The illustrative EV arithmetic checks out. A robustness filter can appear to work by discarding bets without comparable execution records or by surfacing fewer races on difficult days. Fix a timestamped first-publication cohort before fitting, freeze price-haircut and probability-uncertainty bands on earlier days, and report missingness and abstentions in whole-policy returns alongside matched-coverage comparisons. Keep bookmaker and exchange cohorts separate. Do not interpret captured price as executable. No empirical approval or promotion.
