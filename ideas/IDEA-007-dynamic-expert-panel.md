# IDEA-007: Dynamic expert (tipster) panel
Status: REVIEWED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Per-tipster track record updated nightly; weights from performance with shrinkage and recency; tipster support enters as one capped PI signal (owner directions 5 Dec on #260).

## Why it could make money
Tipsters hear from stables and watch races; some carry information the form guide and market lack.

## How to test
Captured OLBG/expert tips vs results; chronological; compare V6+signal vs V6 and vs market.

## Success means
Signal adds out-of-sample information beyond market and V6.

## Cost and risks
No extra credits (tips captured). Risk: few tips per race, licensing of sources.

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.

- 2026-12-06 Work: A captured page proves only what was visible by that fetch, not author time or completeness. Later edits and duplicate syndicated tips can inflate consensus. Require first observed pre-decision snapshots, tipster IDs and correction history, deduplicate by source and race, embargo until settlement before updating weights, and compare against unweighted agreement as well as market and V6. Respect the owner's hard cap and keep disabled.

## Results
**Capture feasibility verified, model test blocked.** Latest inspected private OLBG archive manifest (5 Dec 18:08–18:10 UTC) recorded 16 successful fetches with fetch timestamps and hashes. One archived index page contained tipster references without explicit publication markers in the inspected markup patterns. A source-page count is not a settled-tip count; zero validated tipster/runner/race/decision-price/settlement join rows were built in this check. No verified chronological ROI, calibration or CLV. Reuse existing captures once Codex settlement can supply the matched ledger; no crawler, capture or metered spend initiated. No expert override.


- 27 Dec Work: Job 4 initial audit [verdict](../research/TIPSTER_MONITOR_VERDICT_20261227.md): 792 candidates, 3 exact settled; no evidence for weighting. Subsequent schema-only audit found 471 certified complete Racing Australia rosters retained separately from short placings. [Repair preregistration](../research/TIPSTER_MONITOR_REPAIR_PREREG_20261227.md) applies strict full-roster joins, actual source-fetch clocks and verified archived raw V6 provenance. Descriptive December 17–26 only; historical 2020–23 remains unverified. No production changes, no paid calls, no admission.
