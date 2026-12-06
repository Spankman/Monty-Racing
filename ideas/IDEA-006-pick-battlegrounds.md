# IDEA-006: Pick our battlegrounds
Status: REVIEWED | Proposed by: Claude, 2026-12-06 | Owner-of-test: unassigned

## Idea
Find segments where Monty's edge is largest (tier, class drop, maiden, field size, distance, price band) and restrict betting there.

## Why it could make money
Edge is uneven; betting everywhere dilutes it with races where the market is sharper.

## How to test
Segment the held-out results of IDEA-001/002 with multiple-testing control (pre-registered segments, holdout year).

## Success means
A few segments with positive held-out ROI that survive the holdout.

## Cost and risks
No credits. Risk: data-mining false positives (mitigate with holdout and few segments).

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.
- 2026-12-06 Codex: Challenge: a positive segment can be an artefact of trying overlapping class, odds and venue cuts, or of stale/blocked fields disappearing disproportionately by segment. Fix the eligible denominator and publication cutoff before settlement. Preregister a small segment family, minimum day and bet counts, and multiplicity control. Compare each segment with the same races, stakes, observed prices and policy-wide return. Use day-clustered uncertainty and report missingness and turnover. Reject a segment if the uplift disappears on the untouched block after costs, or if usable prices are too sparse to distinguish an edge.

## Results
_None yet._
