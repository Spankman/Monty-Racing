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
