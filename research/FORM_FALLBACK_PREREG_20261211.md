# Independent form fallback research preregistration

Registered 11 December 2026 (Brisbane). Coordination #260 and Work #560. Related research IDEA-023 and #595. This document registers three separate alternatives. The smaller form test and its missing-position amendment at `c7fa0c0648d8bb4f54d537de1e481ea127b8bb53` remain the controlling protocol for that test. Its Jul–Dec 2026 outcome access and freeze rules apply regardless of fallback feasibility. This registration does not authorise purchases, new provider requests, an operational model change, or publication of licensed rows.

## Common rules

Use Australian thoroughbreds and Brisbane dates. Admit only matched whole fields with independently reconciled starters and canonical runner identity, point-in-time card and scratch evidence, and complete comparable baseline probabilities. Count all in-scope races in the independent schedule denominator, with explicit reasons for excluding races. A feature must have been available before the existing race decision cutoff. A historical event date by itself does not establish availability. An unknown finishing position gets the original amendment's indicator and missing-value treatment. Treat a verified non-finisher separately from an unknown result. Do not infer a rank or loss from missingness or the listed margin. Reuse the point-in-time builder and existing permitted archives. Open outcomes only for authorised development cohorts or by the separately designated evaluator after freeze.

For B and C, use de-margined same-cutoff market probabilities and frozen V6 on the same whole fields. Include frozen V7 with its own coverage and research-only label. Report BSP and SP separately and use Betfair archive evidence where matched. BSP is a closing benchmark and retrospective price proxy. Neither BSP nor SP may enter the prediction features. Set the flat one-unit top-pick policy, tie handling, odds-band and class cut points, commission and deduction rules, cohort hash, extractor hash, code, model specification, and archived baseline versions before the relevant window begins. Record the freeze and access boundaries on #560. Windows below are calendar bounds, with no automatic shifting or substitution if freeze or admission fails.

Primary outcome is per-race multiclass log loss. Estimate paired differences using a Brisbane-day clustered 95% interval and report race/day counts. Report Brier, calibration, top-pick win and place strike, cost-adjusted net ROI, drawdown and losing streaks on the matched roster. Report class, field-size and pre-decision odds-band strata descriptively. Track win, place and exotic returns separately, using actual verified prices or dividends and cost schedules. Mark a metric unavailable when the required source is incomplete. Place probability analysis requires the authoritative place terms and complete place market. Exotic work must use an ordered finish outcome and verified dividends for any profitability claim.

For B and C, require improved log loss against both primary benchmarks on the common cohort, controlling the four one-sided comparisons by Holm at familywise 5%. A profitable edge requires positive cost-adjusted net ROI with a day-clustered interval above zero as separate evidence. Otherwise report an inconclusive or failed result as applicable. Missing admission, incomplete coverage, failed freeze or model/benchmark provenance yields no confirmatory result. One final evaluation per eligible experiment. No early stopping based on returns.

## Plan B — Recent whole-field form cohort

Development is 1 January–30 June 2026 using the existing draw-up of inputs and only approved development labels. Prospective evaluation is 1 January–28 February 2027. Use the original market-blind form feature block and missing-position amendment. Compare its fixed specification and a separately identified market-offset version on the matched fields. The primary candidate is the market-blind model. The blend is secondary and descriptive. Require at least 60% eligible races in every calendar month scored and at least 70% of verified starters with a prior start in each eligible field. Require these admission gates for development and the complete prospective period. Assess coverage by month from inputs-only metadata. If a January date cannot be genuinely frozen and captured prospectively, do not reconstruct it afterwards or choose a favourable replacement.

## Plan C — Connections-first

Use the same fixed development and prospective dates as Plan B, with a separate cohort digest, spec and results. Reuse verified canonical trainer/jockey identities and timestamped pre-decision card data. The primary model is a regularised race-relative win model with trainer and jockey 90-day win rates, scheduled by date, and missing-history indicators. Count only confirmed starts whose outcome was published before the target cutoff. Use training-only shrinkage toward the pooled win rate with 10 prior starts, matching the existing builder. Keep the frozen field-level market probability as an offset. Include the trainer–jockey pair only as a descriptive extension. Do not combine provider identities without a verified crosswalk or substitute same-day or undated snapshots.

Require the common field checks, at least 60% eligible races in each complete month and verified connection identities plus verifiable prior-statistics coverage for at least 70% of runners in each eligible field. Empty verified history may use a training prior and a missing-history indicator. An unavailable or unverified source does not count toward coverage. Use existing timestamped connections archives only. B and C may share races. They are separate hypotheses and do not constitute independent replications.

## Plan D — Feature and interaction diagnostics

Use only already-permitted development evidence, outside the sealed cohort. First perform outcome-blind admission checks for the following fixed blocks, drawing on the existing registries and reusing their implementations.

| Block | Evidence to check first |
| --- | --- |
| Best Bet Dominance and Favourite Vulnerability | Frozen V6 top-two gap, same-cutoff market top-two gap and independently timestamped favourite signals |
| Trainer Intent and Ruffy Score | Dated trainer and jockey changes, plus equipment or class changes with verified pre-race provenance |
| Kash weighted factor | Existing versioned definition, weight provenance, and the input availability of the proposed factor |
| Race-class interactions | Verified decision-time race class and a versioned class mapping |
| PLACE-01 and exotic joint order | Existing study eligibility and authoritative place terms or ordered settlements, respectively |

Begin with existing development artefacts and report missing families plus monthly eligible field counts where already documented. No pseudo-positions. No new data feeds. Each scored follow-up needs its own fixed definition, primary endpoint, training period, later evaluation dates and multiplicity plan before labels are accessed for it. Existing PLACE-01 and exotic study protocols remain authoritative for those experiments. Metadata-only checks and static artifact traces are deliverables even when a scored study is blocked. Feature importance is descriptive unless tested prospectively under a separate fixed hypothesis. Raw rows, credentials and restricted outputs remain private and encrypted.

## Baseline and exposure check on registration

IDEA-023 documents 51,165 expanding-fold Betfair development races with no tested form blend beating the recalibrated BSP baseline on log loss. It also records a historical settlement source with zero attested pre-decision snapshots and a name-key proxy that does not establish identity. The prior study opened 2024, so this registration does not use that year as a fresh holdout. Its Betfair extract lacks trainer, jockey and sectional fields, so it cannot by itself support Plan C or connection-dependent Plan D blocks. Existing monthly inputs-only results on #560 remain the governing coverage evidence pending Claude's rerun. No new labels were accessed to choose these alternatives.

## Handoff

Post aggregate coverage by month, match rates, the frozen hashes and any no-go on #560. Ask the independent evaluator to attest non-exposure before running a held-out experiment. Only publish aggregates. Keep V6 official and frozen, V7 research-only, and the operational reserve untouched.
