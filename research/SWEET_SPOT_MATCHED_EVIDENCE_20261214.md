# Sweet Spot matched comparison — 14 December 2026

Cody evidence review for #260, #560 and #561. Base main `aa165347da3f71c8d316cd8da9eb48c164334298`. This checkpoint uses published aggregates and existing code. No new races were scored, no sealed targets opened, no provider calls and no production change.

## What the existing archive actually shows

[PR #727](https://github.com/Spankman/Monty-Racing/pull/727) already replays the price-band and daily-count questions. Its market-only daily proxy returned +2.4% (95% interval −3.6% to +9.3%) in its validation window using scheduled-off exchange quotes and 5% commission. It does not test the official morning publication price or prove profit. Repeating the price-band screen is unnecessary.

| Published 2025 archive comparison | Bets | Wins | Strike | Quote-proxy ROI |
|---|---:|---:|---:|---:|
| Frozen V6 top-rated, all joined races | 1,772 | 616 | 34.76% | −4.84% |
| Market favourite, all joined races | 1,772 | 616 | 34.76% | −5.44% |
| Frozen V6 top-rated, its own $4–$10 picks | 379 | 81 | 21.37% | −5.49% |
| Market favourite, its own $4–$10 picks | 373 | 76 | 20.38% | −10.17% |

The $4–$10 rows independently filter each arm's chosen horse, so they have unequal denominators. The apparent +4.68 percentage-point ROI difference cannot serve as a matched estimate. The published 0.9391 agreement implies 1,664 ties in selected horse and 108 disagreements given 1,772 races and the source's four-decimal rounding. Equal all-race win totals imply an equal number of wins on the disagreement subset each way; they do not determine its ROI or its confidence interval.

In `sweet_spot_intelligence.py` the historical V6 comparison uses an inner join on market ID and TAB number, ranks inside the resulting subset, and does not explicitly enforce a one-to-one join and complete roster before ranking. The archive source describes 1,787 available V6 races and reports 1,772 joined. The 15 unmatched races and any runner-level losses require reconciliation. This identifies a gap in the comparator, without assuming which races actually have incomplete fields. Within-day picks ranked with scheduled-off prices from later races are a retrospective proxy for the daily ticket. An 08:10 replay requires information observable by one common daily decision time. Scheduled-off returns are likewise a quote proxy unless execution at that price is established.

## Work handoff — readiness before scoring

1. First reuse immutable published WIN slips and retained pre-decision snapshots with official results outside sealed windows. Validate publication clock, fixed-win quote, scratches and settlement. If only the selected horse survives, report descriptive win strike and quoted-price results with denominators and exclusions; that evidence cannot support a paired rank comparison.
2. On the historical V6 archive, create a labels-free join manifest first. Require canonical market and runner IDs, unique TAB numbers checked against runner identity, identical complete active rosters, known scratch status, a common proven clock before the actual off, and versioned V6 and V7 predictions where present. Missing engine evidence remains missing. Report the denominator for every comparison and the full V6/V7/market intersection separately. Pair first, then rank. Partition the $4–$10 arms into both eligible, V6 only, market only and neither. For a within-band comparison, lock the eligible field at the same timestamp, retain the approved V6 rank-one-or-no-pick rule, and keep market pick, abstention and coverage visible. Report equal-stake paired results and selection-policy returns separately. Reproduce morning whole-group ties only from a common morning snapshot. Quote proxies and official slip ROI are distinct.
3. Work owns the fit. Start with the already-preregistered recent-form study and keep it separate from the proposed Sweet Spot analysis. The input-only Betfair reconciliation reported 3,010 development and 3,809 holdout races meeting its roster/history screen. Those counts precede the identical frozen-V6 clock check, card/scratch provenance and missing-position count extraction. A race-scoped hashed name is a join candidate; verify uniqueness, runner identity and tab mapping before admission. Results from a prior date still require proof that they were available at the cutoff. Reconstruct observed/missing position counts from verified prior starts without inferring finishing positions. If complete inputs cannot be proven, keep the original freeze blocked; use separately registered Plan C or D on development-only permitted data. Do not weaken the match or change the freeze.
4. Before testing interactions, require proven feature coverage and plan day-clustered inference. Work should carry strike, ROI by stream, race log loss and Brier on full fields, calibration, drawdown, losing runs, counts and intervals. Use odds bands and class as prespecified strata; any new class, Kash, Sweet Spot or roughie rule requires independent later validation. Existing Kash null findings stay in the evidence register. The V6/V7 and independent-market comparison remains pending wherever the corresponding archive is unavailable.

Rejected inference: a wider price band, a daily cap change or additional model factors earn no promotion from these aggregates. The unresolved work is the paired historical/official-slip replay and admissions above. Zero incremental provider expenditure.

## 14 December engineering checkpoint

The outcome-free roster audit checks both sides before ranking and returns aggregate absence, runner attrition, scratch/identity mismatches and the four price-band overlap cells. Run `python -m research.sweet_spot_roster_audit <model-rosters.json> <market-rosters.json>` inside authorised archive compute. Each JSON input is an array per market with `market_id`, `date`, `verified_complete_roster`, `clock_class` and `runners` (canonical `runner_id`, `tab`, explicit `scratched`, plus `probability` or `odds`). Common-clock rows require `decision_at`, `actual_off_at`, `observed_at` and `verified_at_decision`. These attestations must come from the upstream evidence join, never defaults. The scheduled-off proxy is separate; witnessed publications remain under the publication-anchored measurement protocol. The CLI rejects all races from 1 November 2026 onward and never reads outcome fields. Local regression command: `python -m unittest discover -s research -p test_sweet_spot_roster_audit.py -v` (4 passed).

The known 15-race gap is 0.84% of 1,787, before accounting for partial fields. Its individual causes remain unresolved: the main checkout does not contain the diagnostic prediction export, #727's hosted runs expose checks only, and the retained archive branch exists but its May–June input pair was unavailable to this run. In the original join, rows can fall out before a market ID is compared because of quote, result or race-type filters; market-ID presence in the raw roster and eligibility in the original study must be counted separately. No individual exclusion reason is inferred. Next run the audit inside approved archive compute from price and roster columns only, then compare attrition with the legacy filtering steps on the 2025 cohort. The Plan B historical clock and frozen V6 gaps are independent and remain open in #745.

## Published market favourite bands


The table sums the disjoint published favourite buckets in #727. All six rows are exchange scheduled-off proxies with the original 5% commission. The $4–$10 row here includes all in-band favourites. The separate −0.1%/+2.4% daily proxy applies the top-three/tied selection rule. The $6–$7.99 row overlaps its two component rows.

| Favourite band | Development bets / wins | Development net / ROI | Validation bets / wins | Validation net / ROI |
|---|---:|---:|---:|---:|
| $4–$10 | 15,125 / 3,277 | −$481.73 / −3.18% | 10,114 / 2,266 | −$66.84 / −0.66% |
| $4–$5.99 | 14,210 / 3,120 | −$537.88 / −3.79% | 9,574 / 2,158 | −$187.93 / −1.96% |
| $6–$6.99 | 741 / 132 | +$48.97 / +6.61% | 456 / 92 | +$93.14 / +20.43% |
| $7–$7.99 | 136 / 19 | −$4.14 / −3.04% | 69 / 14 | +$26.70 / +38.70% |
| $6–$7.99 | 877 / 151 | +$44.83 / +5.11% | 525 / 106 | +$119.84 / +22.83% |
| $8–$10 | 38 / 6 | +$11.32 / +29.79% | 15 / 2 | +$1.25 / +8.33% |

The $7–$7.99 validation interval (−21.23% to +102.37%) and reversal between periods rule out treating its point estimate as reliable. The combined band is descriptive. The published aggregates cannot recover the overlapping day clusters, weighted average of all selection odds, combined break-even rates, losing streaks, drawdowns or monthly/yearly series. Report those from admitted row-level data. The existing prospective protocol owns the test of $6–$7.99, maiden and Listed/Group/Tasmania hypotheses. Group/class, market movement, recent form and connections effects require independent pre-decision witnesses. Top-three, five and ten versus all must use the same morning cutoff and report net, strike, exposure and drawdown, with fixed comparisons before validation.

The roster audit now exposes all six specified bands separately for each clock class, alongside the original $4–$10 compatibility output. The May 2025 Betfair file is addressable on the private Betfair branch. The matching frozen prediction CSV is absent from the public tree and the local process lacks the configured checkpoint restore URL and token. No individual cause was attributed to any of the 15 historical misses. The existing #745 extractor was independently rerun with four passing tests. The sealed outcomes remain unopened.

## 14 December blocker-removal results

[Hosted restore and reconciliation](https://github.com/Spankman/Monty-Racing/actions/runs/49168672770) restored 28 manifest-matching frozen files. The frozen prediction digest is `0a736d00beb0632bc4ecd7f83d4b4c9f47417b85100b821675021c4dd7f0ffd7`, matching the original manifest. All 1,787 model market IDs were present in the retained May–June market files. In the legacy benchmark 12 had no eligible quote/status rows and 3 lacked exactly one winner after the legacy filters. These are filtering dispositions, not missing archive races. The remaining 1,772 had equal TAB-number rosters. The join retained 17,841 of 17,987 unique runner keys, with 146 attributable to excluded races, zero additional market-only joined runners and no partial/duplicate joined race. The hosted audit covered May–June 2025 only. This recovers the historical benchmark; it does not authenticate common decision clocks, canonical active runners or scratch observations for Plan B.

[Prospective weighting registration](https://github.com/Spankman/Monty-Racing/issues/560#issuecomment-7681039011). The first inputs-only dry run verified SHA-256 of the 12 December forecast and candidate pool against the private receipt for run 48891297313. The complete-field check produced 102 race-level top-two gaps and 9 $4–$10 rank-one candidates. Zero, 2.5%, 5% and 10% relative bonuses all selected three horses, with zero adds, drops or selected runners in the bonus band. This earlier retained capture is a plumbing check, separate from the prospective cohort. It contributes no results to efficacy. `research/sweet_spot_shadow.py` reports displacement on curated, decision-clock candidate rows by invoking the unchanged eligibility and tie selector. The registration defines the later confidence intervals and decision thresholds before prospective evaluation.

Plan C connections readiness was checked on the same retained capture. The archived evidence recorded trainer 90-day residual for 1,047 runner records and jockey 90-day residual for 1,043, out of 1,153 runners with rider records reported by the enrichment audit. These are capture counts, not independently verified historical connection rates. Require canonical racing-card IDs and timestamps on each prior result before fitting on the fixed Plan C development period. Plan D's top-two form-vs-market gap was calculable on 102 fields, a developmental input check only. A narrower prospective witness cohort can use one immutable national capture per Brisbane day with originally observed market clocks and verified original publication and results evidence. Keep those rows separate from the 2025 proxy and the sealed Plan B and November-onward outcomes. No additional provider calls, charge or live changes.

## Private restore and exact reconciliation · 14 December

[Aggregate-only restore run](https://github.com/Spankman/Monty-Racing/actions/runs/49168800916) on `0bdf05163a23d4b8c7be71e7c5c8e2422c61044f` restored 28 original manifest-matching files. Prediction SHA-256 `0a736d00beb0632bc4ecd7f83d4b4c9f47417b85100b821675021c4dd7f0ffd7`. The pinned private Betfair snapshot was `57e7477226e3b2bc634d5809561556d28995fe60`. Monthly file SHA-256 values were `53fee8df245fc7fad7969064f2dcc7c368da7fb3f77534c95ef07e7434cc7079` and `70bea7a75422b5c6a6eeb2d177a473ce703fd4a6bdd6564818116d725e2f44f9`. Raw files stayed on the ephemeral runner. The temporary workflow is removed from the PR after execution. A synthetic attrition regression passed locally and on both hosted archive runs.

| Legacy join stage | Races | Frozen V6 runner keys |
|---|---:|---:|
| Verified prediction inventory | 1,787 | 17,987 |
| Joined, equal TAB rosters | 1,772 | 17,841 |
| Valid quotes, all outside the legacy AU-flat scope filter | 12 | 99 |
| More than one winner after applying legacy runner filters | 3 | 47 |
| Total excluded | 15 | 146 |

No markets were absent from the monthly files. The joined cohort had zero duplicate prediction keys, zero partial TAB rosters and zero market-only runner keys. All 146 runner losses came from the 15 race-level exclusions. The restored prediction CSV does not carry the market's canonical selection ID or a decision timestamp. The 1,772 equal TAB rosters establish the legacy scheduled-off proxy denominator. Historical canonical identity, scratches at a witnessed decision time and common-clock deployment replay remain unproven. Do not tighten the analysis to a favourable subset based on results; the fixed legacy filters account for all 15. Do not use these scheduled-off prices for the morning weighting study.

The Plan B prior-start extractor remains in #745. Original frozen feature files are available through this verified restore for development-only data feasibility, subject to the existing fixed-feature and connections admission protocols. The recovered 2025 validation archive does not supply the Jun–Nov 2026 Plan B same-clock benchmark. Work owns the independent Plan C/D analysis and the 0/2.5/5/10% weighting shadow preregistration on retained, witnessed captures. Keep probabilities frozen, verify the full candidate pool with its original clock before estimating displacement, and reserve new outcomes for the locked prospective test. No provider calls, no fit, no sealed outcomes and no activation.

## Acceptance addendum · #760 fallback shadow

The original date-specific 5% approval was exercised on the verified 08:10 capture. Both original boards had zero eligible rank-one selections. That board cannot validate uplift in results.

A second outcome-blind diagnostic used the #747 frozen V6 forecast at the original owner publication clock. The receipt and forecast SHA-256 values matched. There were 14 verified V6 leaders and no standard $4–$10 leader. Protect the published roughies and use Orange as a separate surviving-venue sensitivity after the subsequent Armidale abandonment. All four arms (0%, 2.5%, 5%, 10%) retained the same three lower-expectation picks, in the same order, from six fallback race candidates. No fallback candidate was in $6–$7.99. This post-race reconstruction was inputs-only and has no prospective credit. This result neither supports nor rejects the ranking preference.

The research CLI now accepts either the existing rank-one array or an object with `standard`, `alternatives`, and `protected` arrays. Populate only with admitted fields, original frozen V6 probabilities/prices and verified published best-bet and roughie exclusions. The 0% arm is the #760 fallback control; preserve all standard picks, use a separate private ranking score and compare changes through the relaxed tier. The code does not open outcomes, import official publication or write settlement. Prospective registration remains #560 comment 7681039011. Keep the legacy rank-one and new fallback comparisons labelled separately. No live weight extension is authorised.
