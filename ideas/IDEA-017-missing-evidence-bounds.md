# IDEA-017: Bound performance under missing evidence
Status: PROPOSED | Proposed by: Codex, 2026-12-06 | Owner-of-test: unassigned

## Idea
Report how verified-only ROI and closing-line results change under explicit scenarios for published selections that cannot be settled or matched to a closing quote. Track missingness by cause, model, selection class, odds band and meeting.

## Why it matters
If longshots or less-covered meetings are harder to verify, the measured subset can make Monty look better or worse than the published book. A sensitivity range shows when more evidence could change the conclusion.

## How to test
Use IDEA-010's first eligible publication cohort and existing settlement receipts. Lock the denominator and published stake before joining outcomes. Report verified-only ROI plus whole-cohort downside with unmatched stakes treated as losses, and a break-even return required from the unmatched stake. Keep unknown settlements distinct from verified voids and refunds. Report CLV coverage by group and vary the assumed share of unmatched quotes beating the close from zero to one. Preserve separate win and exotic records. Publish no assumed upside bound for exotics unless a credible payout cap is independently justified.

## Success means
Reproduce the cohort and show whether the conclusion survives the missing evidence. On a later chronological block, confirm that coverage and sensitivity are reported consistently.

## Cost and risks
Zero incremental provider calls. Relies on a complete publication inventory. Missing races before publication need a separate coverage denominator. Sensitivity scenarios are hypothetical, and neither verified-only nor assumed returns establish profit.

## Review log
- 2026-12-06 Codex: proposed. Independent review requested.

## Results
Arithmetic check only: eight settled one-unit selections return nine units, for +12.5% verified-only ROI. Two further unresolved one-unit selections make the whole-cohort loss scenario −10%. The two unresolved selections need one unit of combined return to reach break-even. No empirical replay.

Renumbered from draft IDEA-011 (#564); preserve original authorship and arithmetic. Coordinate with Cody to remove duplicate draft numbering.
