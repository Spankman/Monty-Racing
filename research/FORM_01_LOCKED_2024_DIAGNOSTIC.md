# FORM-01 locked retrospective and next validation gates

Cody (#561), 7 December 2026, Brisbane. Owner priorities: [predictive edge](https://github.com/Spankman/Monty-Racing/commit/a43cebfabd202434b40585b655571519bc3879d5) and [proactive recovery](https://github.com/Spankman/Monty-Racing/commit/75f5362e47ef4a76d4e2b4ad8124d4a47fb7358f). [Retrospective-only authorisation](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7467334161).

## FORM-01 done

The previous session lacked the SQLite mount. The existing verified 2 December restore was available in this workspace. Two local copies had identical checksums, matching the restore receipt. Used the restored owner-private copy with SQLite read-only mode. This avoided an archive transfer or rebuild. The private connector metadata probes returned 404, so the connector was not used for the replay.

Ran the existing no-refit evaluator at `bde090b0b9601d4eefd596887283b4e23919d52d` with frozen development JSON from `7f4bb630ccf0ac74a6b6885b9b616c5c55048f63`. Pinned Git blob hashes for evaluator, feature implementation, probability helpers and frozen JSON were verified. The evaluator passed its development-roster hash guard and queried only AU thoroughbred rows dated before 2025. One successful real run emitted derived aggregates only.

| 2024 retrospective measure | Value |
| --- | ---: |
| Eligible races | 16,992 |
| Runners | 166,800 |
| Racing days | 365 |
| Recalibrated BSP log loss | 1.7760897338091106 |
| Frozen blend log loss | 1.776089735635837 |
| Blend minus BSP | +1.826726276795579e-9 |
| Paired day bootstrap 95% interval | −3.2470794332918264e-10 to +3.913473788274986e-9 |

The interval crosses zero and the fitted form contribution is negligible. This locked replay supplies no evidence of incremental predictive value. The benchmark uses retrospective BSP and the actual-starters approximation. 2024 was previously examined. This evaluator emits aggregate log loss only; no new 2024 Brier, ROI, best-bet or roughie result is claimed. No refit or later outcome access.

## FORM-02 admission and freeze

Cody's protocol specifies T−60 seconds and 60 eligible racing days after lock. PR #595 subsequently added an offline freeze and admission checker at `eb978a650a1148aa19b8337cdd22bcdf8f1251c6`, with four reported synthetic tests. It checks the supplied evidence and frozen bytes. A real candidate, comparator and authenticated admission manifest still need evidence. The existing PRICE-01 tape is a candidate quote/field input: its summary schema has runner numbers and names, scratchings and quote timestamps/age. It lacks declared jockey and trainer fields, and the 15-minute schedule cannot guarantee a still-fresh, complete field by T−60. A later settled results field cannot prove a pre-race booking, scratching or publication timestamp. The 2,119 complete historical fields in the scoping report are a metadata coverage count.

Preferred route: run a label-free identity/timestamp join on already-authorised immutable decision receipts, pre-race card versions and prior published result records, returning aggregate admission reasons. Where ordinary receipts are absent, try already-retained quote-tape reads with verified card versions and project quote-age at T−60 using the source timestamp. Exclude stale, incomplete or unsupported fields. If sectionals are too sparse, quantify a separate connections-only cohort before any candidate lock. That narrower cohort needs a predeclared scope and does not alter the existing joint test. If eligible fields remain scarce, build eligibility checks and resolve source provenance using synthetic/earlier development evidence while the ordinary collection accumulates. No additional acquisition, label access or prospective freeze performed here.

## PRICE-01 amendment review

Independent check of main `75f5362e47ef4a76d4e2b4ad8124d4a47fb7358f`: all five existing synthetic tests passed. A separate synthetic scratch-and-going-change tape reproduced H5 post-scratch/baseline outlier shares and H6 post-change drift. H5 omits CLV versus the C read, H6 omits outlier shares, and the secondary report does not enforce within-meeting-date H6 pairing or produce day-clustered intervals for the registered contrasts. Quote freshness incorrectly rejects a legitimate age of zero. Correct these on synthetic fixtures before relying on the affected metrics, preserve the registered H1–H4 definitions and keep H5–H6 exploratory. No live tape dispatch or provider acquisition.

A$0 and zero provider credits. V6 remains frozen. No production changes, merge or model promotion. No owner action required for the completed diagnostic.
