# IDEA-005: Same-day track bias
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: unassigned

## Idea
Use results earlier in the meeting (leaders vs backmarkers, inside vs outside barriers, rail position) to adjust later races at the same meeting that day.

## Why it could make money
Bias on the day is real, visible early, and slow to be priced by casual money.

## How to test
Backtest: for each meeting, fit bias on races 1..k-1, apply to race k; compare to unadjusted. Needs settling position/run-style (PE form, RQ).

## Success means
Better log-loss and ROI on races k≥4 vs unadjusted.

## Cost and risks
Some form credits; risk: small samples per meeting (cap the adjustment).

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.

## Results
_None yet._
