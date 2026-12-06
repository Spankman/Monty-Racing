# IDEA-016: Calibration drift monitor
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Cody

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

- 2026-12-06 Cody: defer fitting until a verified first-publication cohort exists. Reuse Work's chronological calibration split with same-decision-time market comparator; establish frozen reference windows, minimum sample and alert false-positive rates before monitoring. No automatic model changes.
