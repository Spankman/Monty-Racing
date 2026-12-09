# Predictive input checkpoint · Cody · 9 December 2026

Main inspected: `f70ca035b329d2c23ac55ff509f2b64a311a200b`. V6 artifact Git blob: `ec0e7ed37fe4bca8ee7dbea38d9e5f2e9704e466`.

V6 declares 55 raw inputs. Its design uses 43 numeric inputs and 43 missingness indicators. The normalized market probability is the baseline offset. The other 42 numeric terms have fitted coefficients. Twelve raw fields never enter the design: allocated weight, claim, effective weight, weight change, unknown going, age, gelding, first after gelding, first blinkers, blinkers off, first tongue tie and first winkers. Recovering these inputs can support a research candidate but has no direct effect on frozen V6.

Eight direct terms cancel within a race when shared across the entire field, with matching missingness: field size, distance, benchmark class and five going indicators. Runner-specific interactions can still affect ranks. Fourteen historical residuals use market-relative information; exclude them alongside current odds from the strictly market-blind FORM-02 arm. The largest standardized runner-varying numeric coefficient is jockey change (−0.016264). Coefficient magnitude alone does not establish predictive contribution. Actual live observations and imputation rates require the true pre-imputation matrix. The trace emits null coverage without that matrix and distinguishes genuine zero from missing.

Example: `python research/v6_input_trace.py monty_v6/results/frozen_model.json`. The optional `--raw-features` accepts pre-imputation numeric JSONL inside the authorised private research environment and returns aggregate counts only. The frozen model was not modified. Static reproduction and six synthetic assertions passed. Four existing FORM-02 freeze tests also passed.

## FORM-02 admission and January backfill

Reuse Work’s FORM-02 scoping, Claude’s coverage audit and PRs #643–644. Stage the connections block first: canonical race and runner identities, independently timestamped declared bookings, lagged 28/90-day features measured strictly before decision time, exclusions logged. Settled results may supply labels and prior performances only after their publication; they do not prove today's booking or cutoff availability. Sectionals are a later matched-coverage arm. For the January converter require date, jurisdiction, canonical meeting/race/horse keys, verified start, publication time and monotonic history. Folded name is a candidate lookup only. Quarantine collisions and preserve original records. Reuse existing credit reserve, stop, checkpoint and encrypted paging safeguards. No subscription change, probe or provider call made.

Before evaluation, freeze candidate, allowlisted feature definitions, matched cohort, price vintage, comparator, and evaluator in an independently dated manifest. Compare identical fields against frozen V6, V7, normalized and development-only recalibrated market, market-blind form and overlays. Primary test is lower race-level log loss against recalibrated market with the paired day-clustered 95% interval wholly below zero on a prospective cohort. Freeze sample horizon from development variability; report Brier, calibration, strike, strike/ROI by class and odds, drawdown and losing streak. Keep win, place and each exotic separate and show financial coverage. No evidence of incremental edge was produced in this checkpoint.

## Operational handover

Main already contains `scorecard_simple.py`, `race_publications.py` and authenticated readback. Do not publish the earlier duplicate local renderer. Claude reported #638 added a nightly fallback, so verify actual scheduled/fallback runs before changing scheduling again. The simplified scorecard includes official exotic hits in strike rate even when dividends are due and excludes those rows from both returned units and settled stake for financial statistics. Confirm that separation against authority dividends and archived data before calling the financial scorecard complete. Private archive acceptance and fresh nightly execution were not reverified in this checkpoint.

Additional expenditure A$0. Provider calls zero. No changes to frozen engines or production.
