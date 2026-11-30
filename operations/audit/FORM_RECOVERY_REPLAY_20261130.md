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

## Extended ablation · 30 November 2026

Same immutable 584-race, 6,004-runner June 2025 cohort, both pinned engines, full published matrix/label and 55 V6 hash checks rerun. Each of the seven staged fields was tested on its own, and the five disjoint groups were tested against the identical sparse baseline per engine. The script rejects any grouping that does not reconcile to the 30 missing register inputs. Then all 30 were enabled only where present. No refit, no additional provider calls, no live field verification.

| Added group | V6 mean observed of 43 | V6 loss change vs sparse | V7 loss change vs sparse |
| --- | ---: | ---: | ---: |
| Retained starts, rates and residuals | 23.00 | −0.000533 | −0.000040 |
| Track, distance and going | 17.00 | −0.000525 | −0.000162 |
| Trainer/jockey and connection residuals | 19.00 | −0.000654 | −0.000095 |
| Prior-start recency/distance | 16.40 | −0.000001 | −0.000214 |
| Class and connection changes | 13.99 | −0.000884 | −0.000068 |
| All 30, where present | 37.39 | −0.002865 | −0.000718 |

Negative is better. Every addition's two-sided day-block bootstrap interval versus its engine's sparse mask includes zero (benchmark alone is exactly zero). No correction for trying multiple alternatives; avoid winner-picking on this previously exposed cohort. The all-30 intervals versus raw market also include zero. Full-restored top-pick strike: V6 32.02%, V7 31.85%, raw market 32.36%. Archived finite values in a residual column can include its documented neutral prior; the counts do not establish populated or independently matched live histories. No win or exotic net ROI inferred from these probabilities.

Inventory and sources: existing trial and public authority links establish dated race fields, not a new canonical crosswalk for these runners. [PuntersEdge acceptances](https://puntersedge.online/developers/api-reference/racing-acceptances) identify a nomination and provide publication time and last official start; their name-derived horse reference alone does not prove the retained-series join. [Race form](https://puntersedge.online/developers/api-reference/racing-form) is a candidate for runner distances and past results, not a substitute for complete historical market vectors. Preserve the prior publication cutoff, verify retained-market membership and canonical horse identity independently and reuse existing timestamped evidence before acquiring new fields. No live uplift claimed.

Latency follow-up: the post-upgrade production batch remains the latest observed command set at this checkpoint. Scoped #361 spent 14.857s in the runner, including 5.912s provider fetch, then 3.370s publishing and 0.690s terminal delivery. The remaining ~77s of its 96.2s total include workflow startup and other queued requests; do not label it provider latency. A new provider path could forfeit acceptance and independent evidence, and even eliminating the fetch would save at most ~6 seconds in that run. Keep scoped and daily reuse rules and priority ordering. Use the next already budgeted isolated single command and mixed batch as distinct latency samples before changing the queue or capture path. No deployment or rollback changes. The 2 Dec trial reconciliation remains scheduled.

## Live-source and single-race evidence checkpoint · 30 November 2026

[Tamworth R7 fields](https://www.racingandsports.com.au/form-guide/thoroughbred/australia/tamworth/2026-11-30/race-fields) and the [published race result](https://www.breednet.com.au/race-results/australia/tamworth/2026-11-30/7) corroborate BM58 and 1200 m for the scoped production race. The [public runner form](https://www.racingandsports.com.au/form-guide/thoroughbred/australia/tamworth/2026-11-30/R7?showPriceComparison=1) exposes previous-start dates and distances alongside runner and connection names. These pages were inspected after the command. No capture-time provider class pair, authoritative runner-to-retained-market identity crosswalk or historical market eligibility is established by them. Keep all seven candidates unverified live, retain 13/43 as the production count and keep #355/#356 staged. No new provider calls.

Six focused tests on #355 code passed locally using the real retained feature builder and frozen feature source. They cover consistent pre-jump evidence, null unmatched inputs, missing/late availability, formula parity and exclusion of current or future outcomes. The isolated checkout omitted CLI-only imports and the historical provider client. This is regression evidence only. No new predictive experiment: the existing 584-race matched replay remains the comparison, with null incremental results against sparse baselines and no verified ROI.

The [ordinary #361 job](https://github.com/Spankman/Monty-Racing/actions/runs/46364400702/job/141666675076) divides approximately 96 seconds into 9.6 seconds before the hosted runner starts, 21.6 seconds from runner start through the first daily issue lookup, 44.5 seconds from that lookup to the scoped request index read, and 20.5 seconds from that read to the scoped terminal comment. The 44.5-second interval includes the primary run, 12.2 seconds of backlog discovery and earlier requests. The scoped runner took 14.9 seconds including 5.9 seconds of acquisition; publication and terminal delivery took 4.1 seconds combined. These are intervals from one mixed batch. Keep the existing capture path and compare with an isolated scoped request in the next budgeted window. No queue or production change, and the 2 December trial reconciliation remains in place.
