# Seven staged form inputs · 2 December 2026 AEST

Live coverage remains **13/43 (30.2%)**. The immediate target is 20/43, then 25/43. No activation or new provider acquisition occurred. The earlier six-day trial reconciliation is already recorded separately in [the final trial evidence](FEATURE_RECOVERY_AND_TRIAL_FINAL_20261202.md).

## Earlier-day identity audit

The [read-only audit](audit_prior_start_id_asof.py) checked all 1,128,760 Australian runner rows in the verified 82-month exchange database. For each row it independently selects the nearest strictly earlier local date with the same exchange ID and with the same folded name, ignoring later dates. Ambiguous current name or ID days and ambiguous earlier matching days cannot contribute to agreement. Name folding follows the previous audit, including removal of trailing country suffixes. The results describe source-record agreement and give neither a verified horse crosswalk nor archive completeness.

| Observation | Runner rows |
| --- | ---: |
| Earlier same-ID row | 583,300 |
| Earlier same-name row | 1,047,429 |
| Unique latest same-name row has a different ID | 922,949 |
| Of those, no earlier same-ID row | 464,129 |
| Of those, an earlier same-ID row predates the different-ID row | 458,820 |
| Same ID and folded name agree on the unique prior day, with positive distances | 124,480 |
| Explicit BM-number labels in exchange RACE_TYPE | 0 |

The 458,820 cases show where an ID-only history could silently choose an older row if the newer record represents the same horse. A folded-name join could instead select a namesake or a normalization collision. Even the 124,480 agreements can miss an official intervening start. The archive gives past race dates and distances but no decision-time publication history or verified mapping to live nominations. The targeted local fixture passed for an intervening different-ID record, a same-day collision and subsequent recovery, AU/NZ separation and explicit benchmark detection. No runner-level records were committed.

## Per-feature state

| Staged input | Frozen computation | Status and evidence needed |
| --- | --- | --- |
| Days since last run | `log1p(min(days, 730))` | Live blocked. Independently matched most recent retained start on an earlier local date. |
| Resuming after 60 days | `days >= 60` | Live blocked. Same verified date pair. Keep the inclusive boundary. |
| Quick backup within seven days | `days <= 7` | Live blocked. Same verified date pair. Keep the inclusive boundary and earlier-day restriction. |
| Distance change | `(current_m - previous_m) / 1000` | Live blocked. Same prior record plus both verified official distances. |
| Distance increase of at least 200 m | `current_m - previous_m >= 200` | Live blocked. Use signed metre delta from the same independently verified pair. |
| Distance decrease of at least 200 m | `previous_m - current_m >= 200` | Live blocked. Use the reverse metre delta from the same independently verified pair. |
| Benchmark class | Exact published race BM number | Live blocked. Existing staging checks both provider views. The previously corroborated Tamworth R7 BM58 confirms historical class only. A timestamped matching class pair and independent class evidence for the captured field are still needed. |

The first six use #355's existing bridge and retained-series semantics. The seventh uses #356. The [PuntersEdge acceptance contract](https://puntersedge.online/developers/api-reference/racing-acceptances) says its runner reference is nomination-scoped, its horse reference is based on folded name, and last-start date excludes trials and jump-outs. The acceptance last-start date can flag disagreement. It does not supply last-start distance or prove that the start belongs to the frozen retained series. The [race form](https://puntersedge.online/developers/api-reference/racing-form) and [horse form](https://puntersedge.online/developers/api-reference/racing-horses-form) document potential distance and results evidence. Their stored form can be partial, and a later retrieval or an official race date cannot prove pre-decision availability. The latest logged ordinary RM6 [#385](https://github.com/Spankman/Monty-Racing/issues/385) demonstrates command execution. Its published coordination record does not independently establish the seven inputs.

## Cody handover

1. Start with one already-budgeted normal capture of a benchmark race. In approved private evidence storage, retain the dated field and board capture timestamps, explicit class strings, independent class evidence, and the timestamped prior-start records where available. Keep the provider and independent source identifiers and the current/prior race date, venue, race number and runner number.
2. Resolve stable authority horse identity before crossing dates. Require evidence that the previous eligible retained start is the latest one. Reconcile the provider's official last-start date against the matched retained history and quarantine missing or conflicting links until reconciled. Keep all six null when retained-start identity or chronology cannot be established. Admit date fields alone only if genuinely supported and the staged bridge can represent the evidence without fabricating distance.
3. Exercise the existing bridge and parser against this evidence without production wiring. Require time-zone-aware availability at or before decision, prior local race date and current scheduled start after cutoff. Compare exact per-runner raw inputs with the frozen computation, record per-race coverage, and exercise exact 7/60-day and ±200 m boundaries and missing/conflicting cases. Keep benchmark missing on non-BM, missing, mismatched or later declarations. Retain provisional and production approval gates.
4. Use an untouched chronological matched cohort once genuine coverage is available. Compare identical pre-freeze market quotes with sparse and restored frozen V6 and separately V7. Report paired log loss, calibration, strike and intervals. Keep returns separate and report them only with compatible executable quotes and settlement.

The existing [584-race, 6,004-runner frozen replay](FORM_RECOVERY_REPLAY_20261130.md) already compared both engines with the market and ablated the seven inputs. V6 race log loss was 1.908629 sparse, 1.908628 restored and 1.908782 market. The paired interval for restored minus sparse V6 included zero. Benchmark alone cancels within a complete field. This exposed replay supplies compatibility evidence rather than independent predictive improvement. No repeat fit, activation, expenditure or changes to frozen artifacts or betting rules.
