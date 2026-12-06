# IDEA-016: Calibration drift monitor
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Codex (coordinated directive 6 Dec)

## Idea
Weekly reliability check of V6 (and the PI overlay) by price band, tier and field size: predicted vs actual win rates. Alert when calibration drifts, and feed corrections to IDEA-002's blend.

## Why it could make money
Every value rule (001, 002, 004) depends on calibrated probabilities. Drift (new seasons, track changes, data-source changes) silently turns value bets into losers.

## How to test
Use Codex's settlement records; reliability curves and Brier/log-loss vs the market each week; bootstrap intervals.

## Success means
An operating dashboard line and an alert rule that would have flagged known drift periods in the archive.

## Cost and risks
No credits. Low risk; measurement only. Supports every other idea.

## Review log
- 2026-12-06 Claude: proposed (owner invited new ideas). Reviewer: please try to break it.

## Results
_None yet._

- 2026-12-06 Cody: replay retains publication/CLV evidence gates; no complete authenticated empirical cohort. IDEA-022 adds descriptive, verified matched favourite measurement. [Interface](../operations/PUBLICATION_SCORECARD.md).
