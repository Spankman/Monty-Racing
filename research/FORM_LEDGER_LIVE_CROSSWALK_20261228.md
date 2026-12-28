# Form Ledger engineering and V7 input crosswalk · 28 December 2026

Base `70c5cb7485b4130eba4c657fac4989303a3d2f08`. This workstream audits data and runtime
compatibility. Work owns all profitability fits, interactions and recommendations. 2023
has already been examined. It is retrospective for further research.

## Ledger integrity and price contract

The builder starts with the Betfair AU/NZ starter roster and joins Krok by dated venue,
race, saddlecloth and horse name, after the 80% starter match gate. Longitudinal form
uses country and normalised name. It excludes same-day repeats, then updates previous
starts only after the whole day's feature construction. A name key is weaker than a
canonical horse ID. An earlier local date establishes sequencing under the approved
assumption. The historical ledger lacks native evidence timestamps sufficient to verify
exact provider arrival before each race. Win/loss-only Betfair labels do not establish
a finishing position. The aggregate checker counts duplicate saddlecloths, country/name
ambiguity, roster and scratch conflicts, exact finish versus flag-only outcomes, missing
features, positive prior gaps and comparable clocks. It opens the four pinned 2020–23
ledger files in Actions, with no provider transport. It does not model outcomes.

- **Bookmaker SP unavailable.** The historical builder reads Krok `sp`. The retained
  provenance audit found no valid ledger SP, and no `sp` on any of 7,076 sampled matched
  Krok starters. Krok `starting_price` and its source label were present for 5,663. The
  same sample contains distinct `win_bsp` and `last_fixed_price` fields, and evidence on
  #260 says `starting_price` may be composite. Presence of a source label cannot certify
  bookmaker SP rules, pool, or timing. Keep the canonical bookmaker SP null. To admit
  a Krok price, require the retained publisher contract defining source labels and
  reconcile exact runner matches against independently named bookmaker SP. Fields such
  as `last_fixed_price` may be reported under their own names once their contract is verified.
  [Work provenance audit](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-8141548054)
- **Betfair BSP** is independently identified for 68,294 complete matched race fields
  (662,670 starters). Keep it as exchange settlement only. Keep `scheduled_off_back`
  separate as the archive price proxy. It cannot establish a historical morning quote
  and must not be written into `sp`.
  [Work source results](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-8141522836)
- Pass 2 showed no log-loss improvement from prep stage, distance change or benchmark
  change on 2023. SP was insufficient for the exemption return rule. Keep #898/#904
  provisionally. This audit does not rerun pass 2 or Work's BSP replay.
  [Pass 2 results](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-8141066516)

## V7 live research inventory

Private day run `52179065985-1-daily` on 28 December shows 37 scored races and daily
weighting revision `V7-DAILY-PI-20261221.3` at workflow commit `39fe9fbf023b3f03cd2dda4010bdf21befcea436`.
Counting nonzero enabled signal entries in that run's V7 candidate pool gives 265
favourite–longshot, 78 distance-window roughie, 14 portable days-since, three portable
last-three-wins and two beaten-favourite step-up entries. These counts are candidate
entries and can repeat a runner across surfaces. They are neither unique runner counts
nor performance. The trace establishes application on one run only.

| Historical factor | Closest live evidence | Compatibility, overlap, and status |
| --- | --- | --- |
| Days since last start, recent wins | `pe_form_enrichment.features`; `pi_portable_recent` matched to frozen V7 terms | Native V7 has days-since and recent wins. The existing daily increments apply only on complete matched fields with identical native feature values. No second full-weight overlay. Observed in the pool. |
| Prep stages and poor-form exemption | `form_filter.verdict` from dated completed PE runs, at least one last-five top four or eligible exemption | Selection gate, separate from probability weighting. The historical five-exact-finish subset is narrower than the live filter and cannot establish live impact. |
| Form Momentum | PE prior positions and field sizes, where held and verified | Last-three win rate is not four-start relative finish momentum. Require complete rank and field denominator, correct prior-start ordering and known runner match. Research only, no new weight. |
| Distance move and current distance | PE prior/current distance and frozen input `distance_change_km`; PI 1200–1599m roughie signal | Change and current race distance are distinct. Existing roughie PI signal observed, no second distance weight. |
| Benchmark class change | PE/RQ explicit numeric benchmark class, `benchmark_class_change` | Compare only compatible explicit benchmark codes. Traditional class, purse and missing benchmark do not substitute. No new standalone weight. |
| Favourite Failure / Ruffy | RQ or PE beaten-favourite history where populated; current market price and the existing roughie open-race factor | Historical prior SP and Betfair market ranks are different clocks and measures. Existing step-up and market correction observed; no duplicate overlays. |
| Track/distance win residuals | Native V7 term trace and `v7_negative_factors` counterfactuals | Candidate-only zero-term experiment requires every runner to have the exact observed term and reconciled logits. Existing switch is enabled by default; application was not observed in this candidate-pool check. Historical course/going group scores are not equivalent. |
| Drifter, late money and exchange gap | `price_movement.enrich` and `betfair_exchange.enrich` | Drifter configured and requires comparable clocked quotes; comparison ran but no nonzero drifter signal observed in this pool. Exchange disabled on this run and PI exchange discount disabled. BSP and scheduled-off proxies cannot supply these live features. |
| Race Predictability | Full-field same-clock model score gap and market concentration | Historical comparison requires the exact form leadership and complete field. Existing roughie openness uses favourite price and is not a validated race predictability score. No new weight. |
| Pace Conflict | PE completed-start form and independently labelled RQ/official positional snapshots | PE last 600m is a sectional time, not settling rank. Native Krok `in_running.in_run` has no proven call distances and is a post-race result. No live pace input admitted. |
| Stewards Excuse | Verified earlier official report, dated runner/race join, non-negated attribution | The target report is post-race. For next-start research require known publication before decision and verified roles, preserving victim, cause and own-action separately. No live predictive weight verified. |
| Expert Consensus / Kash | Tip counts from field-matched eligible tips, separate publisher ratings | Tips policy already assigns V7 10% when usable; avoid a second expert factor. Candidate pool counts do not establish tip contribution on this run. Kash is unresolved as an independently verified timestamped live feed. |

Implementation paths and existing rollback switches are in
[`v7_portable_recent.py`](../operations/v7_portable_recent.py) and
[`v7_negative_factors.py`](../operations/v7_negative_factors.py).
`MONTY_V7_PORTABLE_RECENT=off` and `MONTY_V7_NEGATIVE_FACTORS=off` independently restore
their input overlay unchanged. The deployed V7 generation revision is separate from the
frozen V7 score, and comparative results must stay separate by revision and original
publication. No new weights qualify for implementation until Work provides an explicit
incremental effect, compatible feature and input clock, coverage, sample uncertainty,
overlap test and evidence suitable for the owner admission policy.

## Pace handoff

Use verified labelled official calls on matched earlier races to check position
semantics. A compatible row needs meeting/date/race/runner identity, source and observed
time, verified Jockey or runner note only if relevant, the exact distance-to-finish at
each call, starter count and original positions. Require earlier-date form and known
availability before using it as today's predictor. Missing call distances or times,
incomplete rosters, and unknown order stay neutral. Existing PE cache sample found 315
positive last-600m values in 841 prior runs and no structured settling ranks. Work
verified that Krok's 93,104 sequences have 1–6 entries without labels. Use neither as
a live speed map. Continue via existing RQ positional exports where permitted, with
held official data as validation. If no labelled match exists, Work can run a separately
labelled prior-sectional experiment rather than infer a speed map.
[PE coverage checkpoint](V7_PORTABLE_RECENT_LIVE_20261221.md)
[Issue #260 pace checkpoints](https://github.com/Spankman/Monty-Racing/issues/260)

Engineering only. Zero paid calls, no engine, selection, scheduling, output or active
weight changes.
