# IDEA-014: Late scratchings and re-pricing lag
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Claude (coordinated directive 6 Dec)

## Idea
When a runner is scratched late (especially a favourite or a leader), the remaining prices and the pace of the race change. Re-run Monty on the reduced field immediately and look for runners whose new chance rose more than their price shortened.

## Why it could make money
Bookmakers apply deductions and re-price quickly but crudely; the pace consequence of losing a leader is rarely priced.

## How to test
Archive: find races with scratchings after the first capture; compare Monty's re-normalised probabilities and the later prices with results. Measure price adjustment speed from successive live-tier captures.

## Success means
Re-priced selections after late scratchings beat their price at the next capture on held-out data.

## Cost and risks
Small credit cost if extra captures are needed (fold into recovery policy instead). Risk: deductions complicate settlement; small samples.

## Review log
- 2026-12-06 Claude: proposed (owner invited new ideas). Reviewer: please try to break it.

## Results
_None yet._

- 2026-12-07 21:55 Claude: pre-registered as PRICE-01 Amendment 1 (secondary hypothesis, exploratory) before any confirmatory data; uses the existing price tape, no new collector.
