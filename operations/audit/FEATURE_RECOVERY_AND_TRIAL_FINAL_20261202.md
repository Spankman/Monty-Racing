# Feature recovery and final PuntersEdge trial reconciliation · 2 December 2026

## Final trial decision — INCOMPLETE

Reconciled 43 GitHub artifact ZIP hashes and embedded receipt hashes across all ten trial workflow runs found on the trial branch. The 43 receipts comprise four plan receipts, 36 capture windows and three results receipts. There are nine ledger-registered races and nine with all four recorded windows, three short of the 12-race minimum. No plan or capture was found for 28–29 November. The 30 November plan was partial with zero races, so no capture was launched for that date. The provider results inventory is a separate count and not completed races. No duplicate capture or paid requests were made.

| Local day | Registered | Races with all four windows | Provider identity checks passed | PE observations under 300 sec | Measured PE credits | Attempts with no cost header |
|---|---:|---:|---:|---:|---:|---:|
| 26 Nov | 3 | 3 | 12/12 | 958/993 | 51 | 27 |
| 27 Nov | 3 | 3 | 11/12 | 1,249/1,283 | 45 | 26 |
| 28 Nov | No plan | 0 | — | — | — | — |
| 29 Nov | No plan | 0 | — | — | — | — |
| 30 Nov | 0 | 0 | — | — | 6 | 4 |
| 1 Dec | 3 | 3 | 10/12 | 912/946 | 47 | 28 |
| **Total** | **9** | **9** | **33/36** | **3,119/3,222** | **149** | **85** |

All 36 paired requests started within the recorded 30-second tolerance, finished and published their artifacts before the planned jump, and scored both frozen engines. Krok returned HTTP 200 in all paired windows. TAB and Sportsbet were provider-labelled in all 36. Across 2,623 paired runner/book observations, 2,564 PE and 139 Krok provider-reported clocks were under 300 seconds. Their timestamp semantics do not independently prove when an operator price was executable. No independent authority-verified windows or verified direct operator parses. All 36 prospective records were blocked on independent field/race, emergency status, operator fixed-win quote and original compatible as-of history. Zero admitted forecasts, zero official settlements, no trial ROI. The three results jobs returned provider-final inventories of 28, 24 and 30 races respectively; none provided independent settlement. The measured 149 credits are the sum of attributable request metering across verified receipts, not a claim about the cost of the 85 unmetered attempts or total account usage. No weekend/qualifying race acceptance inferred. Respect the owner-approved existing PE production configuration; this trial does not justify removing provisional labels, certifying national coverage, or altering the $9 plan.

Run IDs, artifact digests and per-race windows: [reconciliation evidence](PUNTERSEDGE_FINAL_RECONCILIATION_20261202.json). To reproduce, put GitHub artifact-list JSON under each run ID and the ZIP under each artifact ID in one restricted folder. Run `python operations/audit/reconcile_puntersedge_trial_receipts.py DIR`. No licensed encrypted raw evidence was opened or committed.

## Real archive identity check and staged feature validation

The additional audit used the entire owner-private AU exchange table from the 82-month database, 1,128,760 rows, no new feeds. Among 545,460 exchange selections, none had contradictory folded names within the ID, but **74,687 name keys map to multiple exchange IDs**. The key folds case/punctuation and strips trailing country suffixes. Multiple IDs could be source ID drift, namesakes, or normalisation collisions. The audit does not resolve them.

Conservative crosswalk bound: quarantine all folded-name conflicts and repeated horse-days, without stepping backward over a tainted same-horse day or reading same-day outcomes. That quarantines 1,120,807 rows for this use; only 1,309 target rows have an unambiguous earlier observed start and source distance on both rows, 120 have three and 42 have five. Of the 1,309, 337 share the prior observed venue. Another 6,644 admissible rows have no prior start held. That is an archive coverage count, never debut evidence. This whole-archive ambiguity filter is for auditing only: its backward application would see future alias evidence if used for backtesting. Use an as-of crosswalk for any predictive test. Earlier 179,098/60,310 counts used internal exchange histories without this new one-to-many crosswalk guard. They measure a different coverage level. Name-only stitching is invalid; use durable licensed authority registration plus dated corroboration and freeze the mapping before prediction.

Score coverage remains **13/43**. The six staged inputs in #355 are verified against retained historical formula/reference tests. They require a timestamped complete current field, eligible prior retained start, and strict cutoff in `history_bridge.stage_prior_start_features`. No trial receipt attests to the original compatible crosswalk, so none passes live. The seventh, explicit `benchmark_class` in #356, has prior parser/test evidence and public BM58 corroboration at Tamworth R7. The receipt evidence does not establish a same-snapshot pair of explicit published class values, so it remains staged. Do not infer class using generic race classification or carry earlier class forward.

| Group | Decision-time and integration requirement |
|---|---|
| Prior start and distance, six staged fields | Resolve current and prior dossiers independently. Retain source dates, result publication time and scheduled jump. Accept elapsed days and signed trip difference only from a genuine prior retained start. Apply original cap, units and thresholds. Do not substitute a first-run indicator. |
| Benchmark class | Resolve same dated race and retain source text, times and explicit BM number in both cards. Keep class change null until previous benchmark independently matches. |
| Last-three/five and observed/365-day history | Count matched eligible starts, and trace known vs smoothed inputs. Reimplement no formulas. Use exact frozen register definitions and existing builder, per-start published results and historical same-market probabilities where required. Require sufficient records before declaring “last 3/5 known” even when a shorter series mathematically yields a finite smoothed feature. |
| Trainer/jockey, track and distance suitability | Require durable dated person and track IDs, as-of prior history and normalized retained market. Historic trainer/jockey name statistics and exchange-only residuals do not prove compatible availability. Verify trip-band definitions against the frozen register and official going times. |
| Gear and gelding; movements; sectionals and hidden form | Require actual pre-cutoff revisions, two genuine before-decision prices on the same bookmaker, and recorded sectional/interference publication before the next decision. Provider-reported price age alone is insufficient. |
| Exotics | The preceding Doomben and Inverell fixtures prove limited joins. No new official full-order, dead-heat/dividend or refund coverage from this trial. Keep payout/cost history separate from prices and ordinary win ROI. |

## Cody handover and next gate

1. Keep trial and provisional delivery separate. Independent field/emergency/scratching and named executable bookmaker corroboration are the verified blockers. Preserve freeze and freshness rules. Do not duplicate the operational assignment or new capture.
2. For the next already-budgeted use, capture one owner-permitted paired field and linked eligible prior start with canonical registration and publication timestamps, then the explicit benchmark pair. Validate the existing seven inputs before counting them toward 25/43. Exercise unknown/mismatch/after-cutoff cases.
3. Use the 84 existing September price candidates only after joining dated authority field and bookmaker data. Then measure incremental V6/V7 improvement vs identical market observations on an untouched chronological cohort. The prior matched frozen seven-input replay and larger exchange-only test found no established incremental lift. No new model fitting on unverified joins, no V6/V7 weight changes, no V8/V9 work, no additional spend or new provider calls.

Reproduce identity coverage via `python operations/audit/audit_historical_horse_identity.py PRIVATE_SQLITE`. [Aggregate identity evidence](HORSE_IDENTITY_COVERAGE_20261202.json).
