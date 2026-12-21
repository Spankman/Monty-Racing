# Pace research checkpoint — 21 December 2026

Owner: Peter Ferguson. Work/Cody currently assigned; owner authorises Claude to resume only if credits interrupt current work. A$0; no duplicated work.

## Verified model
Run [50786267618](https://github.com/Spankman/Monty-Racing/actions/runs/50786267618), exact code a348585c36ac61cb971f5e8ae3dc6150fcd2e6b3, completed success. 283 verified archives; 374 source-complete fields, 131 dates, 3489 runners; 166 scratch-recovered fields (38+46+82), 1569 recovered runners. Independent official final-starter roster certificates: zero. No target finish or ROI outcomes opened. 126 more source-complete fields needed for 500/60; this is only a telemetry coverage count, not the final eligibility gate.

100m mean absolute normalized rank error: fitted .269434 vs uniform .278591 (3.29% lower); one prior .249155 vs .277258 (10.14% lower), 2+ .237013 vs .268391 (11.69% lower); no history .282044 vs .280885 (0.41% worse). 200m all .269254 vs .278591, 2+ .236645 vs .269636. 100m leader and pairwise fitted worse than simple history-or-uniform, so retain comparator and examine metric tradeoffs. Not evidence of better win or financial selections. No current speed-map deployment.

## Exact next actions
1. Recover the withheld batch-3 official meeting/PDF/scratch parsing evidence below using source-format-specific extraction; retain exact identity and independent explicit scratch exclusions. Do not lower evidence gates. Prior batch 2 also withheld 22 cases. Reuse private projection files and manifest, not reacquisition of archives. Latest private projection pin d465c22030871c52851570191b2ff9693bb4fb16. Public script research/pace_recovered_model_all.py and workflow .github/workflows/pace-recovered-model-all.yml; retain existing prior-day fitting and explicit per-batch counts. No repeat of completed runs.
2. Independently establish final starters and inspect already-retained live pre-off fields for compatible prior 100/200m rank, runner ID and availability. Report source schema, field coverage, unknowns and permitted use; avoid any metered capture. No mapping proxy treated as equivalent without validation. Preserve chronology and 500 races/60 dates gate.
3. Test incremental evidence-positive selection influence under the permitted scope; do not access sealed target outcomes without applicable approval. Automatic experimental V7 weight only after live contract and predictive influence gates; V6 official frozen, V7 prospective development-only, existing slips/recovery unchanged. No owner action currently.

## Withheld meeting scope (no runner data)
- 2023-02-17/Sunshine_Coast: meeting_schema
- 2023-01-15/Sunshine_Coast: meeting_schema
- 2023-06-11/Sunshine_Coast: scratch_bounds
- 2023-05-21/Sunshine_Coast: race_headers
- 2023-09-03/Sunshine_Coast: meeting_schema
- 2023-08-20/Sunshine_Coast: scratch_bounds
- 2023-11-10/Sunshine_Coast: meeting_schema
- 2023-10-13/Sunshine_Coast: meeting_schema
- 2023-12-15/Sunshine_Coast: meeting_schema
- 2023-10-27/Sunshine_Coast: meeting_schema
- 2023-12-01/Sunshine_Coast: ambiguous_field
- 2023-02-16/Ipswich: meeting_schema
- 2023-03-23/Ipswich: meeting_schema
- 2023-03-10/Ipswich: meeting_schema
- 2023-02-02/Ipswich: scratch_bounds
- 2023-01-14/Ipswich: race_headers
- 2023-05-06/Ipswich: meeting_schema
- 2023-06-17/Ipswich: runner_parse
- 2023-04-19/Ipswich: runner_parse
- 2023-10-04/Ipswich: meeting_schema
- 2023-08-11/Ipswich: meeting_schema
- 2023-07-28/Ipswich: scratch_bounds
- 2023-07-13/Ipswich: scratch_bounds
- 2023-11-17/Ipswich: meeting_schema
- 2023-11-29/Ipswich: meeting_schema
- 2023-12-15/Ipswich: meeting_schema
- 2023-10-18/Ipswich: meeting_schema
- 2023-11-03/Ipswich: meeting_schema
- 2023-02-18/Toowoomba: meeting_schema
- 2023-04-06/Toowoomba: meeting_schema
- 2023-03-25/Toowoomba: runner_parse
- 2023-06-17/Toowoomba: scratch_bounds
- 2023-09-09/Toowoomba: scratch_bounds
- 2023-08-12/Toowoomba: runner_parse
- 2023-11-04/Toowoomba: meeting_schema
- 2023-10-21/Toowoomba: meeting_schema

Permanent coordination Issue #260. Owner's credit handoff instruction is committed on main AGENTS.md; leave checkpoints before interruption, no need to wait for active runs.
