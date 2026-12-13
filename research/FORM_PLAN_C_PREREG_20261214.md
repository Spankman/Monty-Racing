# FORM Plan C — results-availability assumption · preregistration, 14 December 2026

Owner decision 14 Dec 2026 09:55 (#560). Separate experiment: FORM Plan B (`research/FORM_PLAN_B_PREREG_20261212.md`, Work `17a8ee7`) stays frozen and blocked. Prepared by Claude because Cody and Work are out of credits; Work verifies independently when available.

## The one change from Plan B
Plan B needs timestamped evidence that every prior result was known before the decision cutoff. The PuntersEdge backfill records race dates, not observation times. **Plan C assumes that a prior start's official result, margin, SP and comment are available from the day after that race.** Same-day starts are excluded, as the builder already does. Every Plan C result is reported as "Plan C (results-availability assumption)", never as Plan B.

## Everything else is Plan B, unchanged
- **Windows.** Development 1 Jun–31 Aug 2026; holdout 1 Sep–30 Nov 2026, evaluated once. No December data.
- **Inputs.** `operations/form_builder.py` output: Betfair canonical roster with race-scoped name match, and the de-margined best back at scheduled off as the same-clock market. Current-race barrier and weight are post-race export, so **they are not admitted** (Plan B excludes target-export-only facts).
- **Admission.**
  - The Betfair roster is complete, ≥70% of the field has prior history, and the field is whole.
  - At least two runners.
  - Every month must clear the 60% floor: the builder's Jun–Nov table shows 79–87%.
  - The evaluation needs ≥1,000 races and ≥60 racing days.
- **Model.**
  - Race-relative softmax with L2 0.01·Σw²/2 on mean race log loss.
  - Zero initial weights; L-BFGS-B (SciPy 1.14.1, maxiter 1,000, ftol 1e-12, gtol 1e-8); abort on non-convergence.
  - Predictors: log1p prior starts, log1p days since last run, position percentile over the last 1/3/5 starts, observed and missing counts over the last 1/3/5, and last-three mean margin.
  - Missing indicators for gappy columns; median imputation and mean/SD scaling from development runners only.
  - No prior SP or market-derived features in the form model.
  - Secondary arm: the same model with log market probability as a fixed offset.
- **Arms.** Form-only, form + market offset, market. **Frozen V6 is unavailable:** no V6 at the same clock exists for these races, and it is recorded as unavailable, never substituted.
- **Primary endpoint.** Paired race log loss, form-only minus market. Two-sided day-clustered bootstrap (2,000 reps, seed 20261214) at 97.5%.
  - POSITIVE if the upper bound is below 0.
  - FUTILITY if the lower bound is at or above 0.
  - Otherwise INCONCLUSIVE.
  - No retuning on the holdout.
- **Also reported.** Top-pick win strike (owner priority; ties broken by ascending selection id), Brier, and 10-bin calibration. No ROI claim.
- **Outcomes.** Betfair `WIN_RESULT` for admitted markets only. Races without exactly one winner in the admitted roster (dead heat, void, missing) are outcome-stage attrition and are counted.

## Freeze sequence (each a separate run, hashes posted on #560 before the next)
1. `freeze`: inputs only. SHA-256 of the sorted admitted-cohort manifest, this spec and `research/plan_c.py`.
2. `fit`: verifies the manifest hash and reads development winners only. Fits both form arms. Weights are committed as `research/plan_c_weights.json` and their SHA-256 posted.
3. `evaluate`: verifies the manifest and weights hashes, then reads holdout winners **once**.

Script: `research/plan_c.py`. Workflow: `.github/workflows/monty-plan-c.yml`. $0, no provider calls.
