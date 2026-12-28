# V7 prep-stage and distance change · owner decision 28 December 2026

This replaces the shadow-only plan in #919 for preparation and distance change.
Class does not enter the live adjustment. The trained V7 model and official V6
artifact remain pinned. The same V6/V7 selection surfaces, existing tips blend,
odds bands, approved filters, chance floors, exotic formulas and stakes apply.
V7 choices stay labelled research.

## Probability contract

- `V7-FORM-LEDGER-20261228.1` uses the frozen development category log coefficients
  from pass 2. First-, second-, third-up: −0.0016495526, +0.0064270702, −0.0055387849.
  Distance down/up by 200 m or more: +0.0162895834/−0.0040761314. Reference
  categories have coefficient zero. This measures change from the prior distance.
- Reuse the same PE form cache lookups and ordinary backfilled cache writes already
  completed by existing enrichment. No extra calls or extra races are requested.
  A same-date cache, exact runner and race match, a witnessed read before the
  advertised jump, valid earlier calendar dates and same scheduled start are
  required. Ambiguous or missing histories have no new effect. No cached race or
  observation after advertised jump can affect this adjustment.
- On observed inputs, replace the directly overlapping calibrated V7 native terms
  (days-since/resuming/quick-backup and distance-change/up/down, plus their
  missingness terms). Terms come from the existing exact model score reconciliation.
  If that trace is missing, the applicable factor remains neutral. Do not
  replace the odds calibration slope, benchmark class, or distance suitability
  and track residuals. The portable same-race days increment is omitted where
  prep replaced the native family. The independent historical-last-three-wins
  increment and track/distance-residual ablation retain their existing scope.
- Renormalise the field, then limit the total change so each final probability
  is 85%–115% of its original value. Unknown factors apply no logit increment for
  that runner. A change to other runners can still change its normalised share.

## Routing, monitoring and rollback

The change runs before the normal V7 selection builder, so ranked order, win
edge, ladder and downstream V7 Sweet Spot and roughie candidates inherit the
new probabilities. The combined board still applies existing V6/V7 precedence.
Exotics and BEST PLACE use the blended V7 research field when the preparation
or distance adjustment actually applied; other fields retain V6. The
Adelaide Theory generator and format are independent. Its duplicate exclusions
use a separately retained original V7 board view to avoid feeding changes from
this adjustment into that slip.

The authenticated private forecast records the original and adjusted V7 vectors,
revision, matched cache source and clock. A neutral race is marked as having one
shared vector. Published forecasts remain immutable. Evaluate later against
exact pre-race forecast receipts and authoritative final results. Use hypothetical
**gross** returns with no commission, keeping each engine and bet type separate.
Do not interpret the exposed 2023 result as confirmation or live profitability.

Set the repository Actions variable `MONTY_V7_FORM_LEDGER=off` to disable both
signals for new assessments and retained board rebuilds. Old recorded forecasts
remain readable. Leaving the variable unset enables the feature after owner merge.
No operational workflow is deliberately dispatched for acceptance.
