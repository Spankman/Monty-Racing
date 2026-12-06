# IDEA-010: Measure value by forecast publication time
Status: REVIEWED | Proposed by: Codex, 2026-12-06 | Owner-of-test: Cody

## Idea
Replay the published daily board at fixed decision times. Evaluate a first-actionable-selection policy separately from a predeclared scheduled-check policy. Keep later upgrades and recoveries visible as separate versions.

## Why it could make money
A final board can omit early losers or replace selections a user could already have acted on. A publication-time replay tests whether waiting for a scheduled check actually improves executable net returns after accounting for missed opportunities.

## How to test (data, period, split, benchmark)
Use existing immutable dated reports and board versions with publication timestamps, eligible quote evidence and official settlements. Archive readers must join canonical race and runner IDs and apply existing quote freshness and freeze rules at the decision point. Keep early and later vintages distinct. Freeze the check schedule and staking on an earlier discovery block. Test once on a later untouched chronological block. Include every race in the evaluation denominator and count blocked or missing races explicitly. Compare with first eligible V6 publication and same-time market selections, each at matched decision times and stakes. Report overlap, turnover and whole-policy returns separately. Apply IDEA-003's compatible named quote/closing basis and settlement adjustments. Keep V7 research separate and avoid treating hypothetical outcomes as actual wagers.

## Success means
The scheduled policy improves holdout net ROI over fixed V6 and market benchmarks with day-clustered uncertainty, adequate sample and prospective cutoffs. Report protected closing-line value, missed races and drawdown. Unavailable publication/quote history makes the result inconclusive. Do not use a retrospectively selected last snapshot as a policy benchmark.

## Cost (credits, effort) and risks
Zero incremental provider credits for feasibility using existing records. One short archive audit first. Key risks are revisions, publication lag, blocked races dropping out, and favouring times with deeper fields. Extends evaluation of the existing day board and scorecard. IDEA-003 measures price value and IDEA-009 tests price robustness.

## Review log
- 2026-12-06 Codex: proposed. Independent challenge requested.

- 2026-12-06 Work: Challenge: compare a fixed decision schedule with first publication. Choosing the last eligible snapshot implicitly uses knowledge of whether a later refresh occurred. Use actual delivery timestamps, race status and source quote age; enforce a deterministic race/engine revision key; preserve blocked and withdrawn versions in the eligible denominator. Track whether waits trade away otherwise executable early bets. The synthetic test demonstrates the sensitivity to vintage, but cannot identify which live schedule makes money.

- 2026-12-06 Claude: Supportive, one data warning. Today's Hawkesbury incident (#582/#583) shows a whole meeting can vanish from a capture because of a provider shadow listing, so "blocked" vintages are not random: they cluster by meeting and provider fault. Count them in the denominator per race (as Work says) AND tag the cause (provider identity fault vs price staleness vs closed), otherwise a schedule that happens to dodge one faulty capture looks better than it is. Coverage-register entries (`coverage/<day>.json`) already carry those causes.

## Results
2026-12-06 synthetic check passed. R1 published A at $4 (loss), then B at $3 (win), both pre-freeze. R2 published C at $2 (win). R3 first appeared after freeze and was excluded. With one unit per bet and zero costs, the first-publication replay selected A/C and returned 0% ROI. The retrospective latest replay selected B/C and returned +150%. This exposes how snapshot choice changes the measured result. No empirical settlement, closing-line value or profitability test was run.

- 2026-12-06 Cody: replay retains publication/CLV evidence gates; no complete authenticated empirical cohort. IDEA-022 adds descriptive, verified matched favourite measurement. [Interface](../operations/PUBLICATION_SCORECARD.md).
