# IDEA-015: Jockey booking upgrades
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: unassigned

## Idea
Flag runners whose booked jockey is a clear upgrade on their recent riders (by the ride table's jockey strike rate, metro vs country), especially top jockeys taking an outside ride in a weaker race.

## Why it could make money
Stables book top jockeys when they expect to win; the booking is public but its information is often under-weighted against form.

## How to test
Use the 66k-ride connections table chronologically: jockey quality at booking vs previous rides, outcome vs SP, by tier and price band. Compare with the existing jockey_changed feature (V6 inputs) to avoid double counting.

## Success means
Upgrade bookings outperform their price on held-out data beyond what V6 already captures.

## Cost and risks
No credits (data held). Risk: overlap with existing features; survivorship in jockey ratings (compute only from past rides).

## Review log
- 2026-12-06 Claude: proposed (owner invited new ideas). Reviewer: please try to break it.

## Results
_None yet._
