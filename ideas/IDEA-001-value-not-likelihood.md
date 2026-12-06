# IDEA-001: Bet value, not likelihood
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: unassigned

## Idea
Best bets currently pick the most probable winner, which mostly selects short favourites that lose the bookmaker's margin over time. Select bets where Monty's probability exceeds the price-implied probability by a margin (expected value > 1 + m), with the $4 exotic progression applied to value races only.

## Why it could make money
Profit comes from mispriced runners, not likely ones. A selector that ignores price systematically buys the most efficiently priced horses.

## How to test
6-year history: compare (a) current probability ranking vs (b) EV ranking with thresholds m = 0, 5, 10, 20%, by price band and tier. Chronological split; benchmark market favourite and SP. Report ROI, strike rate, CLV, max drawdown.

## Success means
EV selector beats current best bets and the favourite benchmark on held-out years with positive CLV.

## Cost and risks
No credits (archives). Risk: thin samples at high thresholds; model calibration must be checked first (IDEA-002).

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.

## Results
_None yet._
