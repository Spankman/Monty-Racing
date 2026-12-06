# IDEA-002: Blend Monty with the market (Benter)
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: unassigned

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

## Results
_None yet._
