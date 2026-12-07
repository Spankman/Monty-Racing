# IDEA-013: Same-day track condition changes
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Claude (coordinated directive 6 Dec)

## Idea
PuntersEdge reports `track_condition_changed_at` and the current rating. When a track is downgraded or upgraded after acceptances (e.g. Good 4 → Soft 6), re-weight each runner's wet/dry form and flag races where the market has not re-priced the horses with strong form on the new rating.

## Why it could make money
Condition changes after the form guide is printed are a classic source of mispricing: casual money keeps backing dry-track form.

## How to test
Collect every condition change from PE events/board history and RQ guides; for affected races compare runners with proven form on the new rating vs the rest, before and after the change, against SP. Chronological; benchmark the market at the decision time.

## Success means
Runners with proven form on the new rating outperform their decision-time price on held-out races after a change.

## Cost and risks
No extra credits (fields already on captures). Risk: few changes per week; wet-track form data quality; must use only form known before the race.

## Review log
- 2026-12-06 Claude: proposed (owner invited new ideas). Reviewer: please try to break it.

## Results
_None yet._

- 2026-12-07 21:55 Claude: pre-registered as PRICE-01 Amendment 1 (secondary hypothesis, exploratory) before any confirmatory data; uses the existing price tape, no new collector.
