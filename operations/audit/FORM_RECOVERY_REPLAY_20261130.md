# Queue deployment and matched form recovery replay · 30 November 2026

## Production verification

Owner-approved [#353](https://github.com/Spankman/Monty-Racing/pull/353) merged first at be79be3ea823d11684b5373a5971e7a4a280235f. [#354](https://github.com/Spankman/Monty-Racing/pull/354) was retargeted to main and its potential GitHub merge tree was file-identical to tested head 735806f95681c74d2e834b67e8c72de039e82779. Hosted operational/offline CI passed for both exact heads. Main is at 70f3bfbd3654864f42eb0ef932d085072e1e2673 with zero differences from the tested #354 tree. Rollback target be79be3ea823d11684b5373a5971e7a4a280235f is the reviewed pre-#354 tree; use a reviewed revert of the #354 merge relative to its main parent if needed. No rollback applied. Retain #353 and prior immutable receipts.

[Ordinary workflow 46364400702](https://github.com/Spankman/Monty-Racing/actions/runs/46364400702) completed RM6, RM7, RM6PS and RM7PS (#357–360), all using one shared capture, plus #361 RM6 Tamworth R7 using a separate scoped capture. Both public forecast hashes, private receipt hashes and all 22 private file hashes matched at exact commits. Two daily races and one scoped race scored per engine. Daily quote ages were 14.1 s and scoped age 18.7 s at capture; zero expired fields. Zero qualifying wagers. Both groups together used 14 measured credits and two attempts whose costs were unavailable. No paid research acquisition or subscription change. The late-afternoon 2/24 dated count is not a comparable coverage window to morning 13/24.

| Production measurement | #348–352 prior | #357–361 after #354 |
| --- | ---: | ---: |
| Backlog discovery from Actions logs | 43.961 s | 12.166 s |
| RM6 issue creation to terminal publication | 67 s | 58.8 s |
| Single race issue creation to terminal publication | 136 s | 96.2 s |

Backlog discovery dropped 31.795 s (72.3%) in this pair. The requests ran in different card windows, with different scored fields and scoped races, so this is observed production timing rather than a controlled latency or reliability guarantee. No fault was induced. The remaining daily views completed by worker finish. Prior acceptance safeguards, 300-second freshness, and provider and frozen digests preserved. Existing trial coordinator remains enabled with final reconciliation 2 December at 08:30 Brisbane.

## Exact feature register and retained-archive analysis

The authoritative [55-field register](FORM_FEATURE_AVAILABILITY_20261130.csv) consolidates #355 definitions/availability and #356's exact V7 coefficients and benchmark provenance. The duplicate #356 CSV was retired and its note links here. Seven staged columns and zero new live-verified columns. Production remains 13/43 (30.2%); 20/43 (46.5%) and 30/43 (69.8%) are the first milestones.

[Reproducible replay](form_recovery_replay.py) used the retained Monty_Repaired_Checkpoint_2026-11-17.zip, verified all 55 V6 artifact digests and the pinned V7 model hash, decoded aligned matrix/labels and ran the genuine scoring functions without a refit on 584 matched AU races / 6004 runners across 15 dates, 1–15 June 2025. V7 calibration ended before this window. The cohort was previously used in Monty research and does not provide a fresh independent live validation. Compare the same scheduled-off exchange market and races under a replay mask matching the 13 observed live V6 active columns, then add available retained-history columns and benchmark. Production quote availability is a separate question.

| Comparison | Race log loss | Top pick strike |
| --- | ---: | ---: |
| Market | 1.908782 | 32.36% |
| Sparse-mask V6 | 1.908629 | 31.68% |
| Seven-field V6 | 1.908628 | 31.51% |
| Sparse-mask V7 | 1.904934 | 32.02% |
| Seven-field V7 | 1.904720 | 31.68% |

Historical V6 active availability rose from 13.00 to 16.86 mean observed per runner. Recency/distance columns were present on 3,404–3,405 runners each; benchmark on 2,751. Benchmark alone changed no probability by more than 1.2e-16. The seven fields did not establish incremental lift over each engine's sparse mask: day-bootstrap 95% intervals for paired log loss differences were [-0.002083, +0.001928] V6 and [-0.001846, +0.001313] V7. V7 did better than the raw market on log loss in this previously used window, but that does not attribute the difference to the restored features, establish a fresh market edge or improve top-pick strike. See [aggregate metrics and intervals](FORM_RECOVERY_REPLAY_20261130.json). Historical archive price proxies and absent matched dividends do not establish win, quinella or trifecta ROI; none published.

The production receipts do not retain raw provider responses or feature matrices. The archive verifies genuine historical computation but has no independent current per-runner canonical crosswalk and capture-time evidence against the PuntersEdge board and acceptances. Live recovery remains zero. Keep #355/#356 staging only. Next evidence is a permitted, timestamped sample that ties the six fields to the exact prior retained starts plus a capture-time corroborated class; for residuals require verified histories joined to complete historical market fields. No expansion to new feature families until this recovery is established.
