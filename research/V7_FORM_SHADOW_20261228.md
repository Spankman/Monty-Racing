# V7 form admission candidates · 28 December 2026

**Status:** shadow engineering only. Production forecasts, V7 daily selections,
slip rules, and settlement are independent of this module. No job imports it in
the operational path. A scheduled capture or automated settlement activation is
outside this change.

Work's [fixed proxy replay](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-8141890457)
compared the same 16,367 2023 Sweet Spot proxy races. Gross paired ROI gains were
+0.501 pp preparation (95% CI +0.003 to +0.972), +0.395 pp distance (−0.006 to
+0.782), +0.099 pp class (−0.190 to +0.383). All three were negative in
development (47,615 races), and absolute 2023 gross ROI remained negative.
Short and longshot proxies were inconclusive, with negative preparation and
distance point estimates. Old 2023 is exposed. There is no admission evidence
for a production change or a new roughie weighting. See [Work's handoff](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-8141975568).

The shadow uses the immutable pass-2 market powers and signed category effects
fitted on 2020–22 (freeze on archive pin `da52ce749aa07db2ca1dac89aee74fb0a065aad3`).
First/second/third-up use a 60-day spell. Distance here means prior-to-current
change (down/up at ±200m). It does not measure horse-specific distance
suitability. Class uses compatible benchmark deltas only. Missing category
effects are zero, and a factor with no verified observations is absent. Exact
odds-band comparisons use the historical research bands <4, 4–<10 and ≥10.
These bands do not modify slip eligibility. No signs or coefficients are fitted
by odds band, and none are tuned from 2023.

## Input and non-overlap checks

- Use native V6 and V7 vectors as separate, unaltered comparators in the same
  race with the same forecast source and pre-race quote clock. Incomplete
  fields, duplicate saddlecloths, inconsistent times or stale prices fail closed.
- Form comes from retained point-in-time merge evidence. A blank prep tag is
  `fit` only if three earlier starts are in the retained window, days since
  last is positive and under 60, and the as-of time is witnessed. Unknown
  chronology is not a fit runner. The distance and class inputs require recorded
  numeric changes. No scoring from purse or today's outcome. The retained
  27 December ledger records 381/637 runners with some form evidence, which
  does not mean that all three specific factors are usable.
- Native V7 already includes recent/fitness, distance and connections/class
  inputs, with active incremental recent-form and related ablation paths. A
  market-fitted coefficient cannot simply be added to those terms. The three
  challengers are separate market-plus-one-factor columns. The frozen V7
  vector is unchanged. Work must estimate compatible incremental or exact
  replacement effects against the current V7 implementation before integration.
- A one-off availability run looks only at the authorised 27 December live
  ledger. It counts factor-specific coverage, complete same-clock fields and
  per-band disagreements. Archived results are not used to fit, evaluate a
  winner or generate a prospective record.

## Private prospective tracking and rollback

The research-only packet API accepts an explicit factor allowlist (empty
disables it). It requires original quote evidence for one named bookmaker,
exact forecast linkage, the same observed price for every runner, ≤300 seconds
age at publication and at least two minutes to scheduled jump. The private
archive writer uses a create-only path keyed by revision, forecast and race
identity. Consumers must confirm the archive commit's authoritative publication
time; late or stale commits are rejected from evaluation. The archive receipt
retains V6, V7, market and each separate challenger, alongside band-level picks.

The separate settlement helper requires the witnessed original field and a
verified final exact roster with one winner. Unmatched fields, scratches,
dead heats, stale and late records stay out of the paired comparison. It
returns comparable log loss and hypothetical gross level-stake returns at
the original named quote. It does not update the owner's scorecard. Before
commissioning prospective collection, Work and Cody should freeze coverage,
sample, day-cluster uncertainty, calibration and price/ROI evaluation rules
on untouched future decisions. Genuine independently verified BSP, when
available later, remains a separate settlement sensitivity. Stop by
withdrawing the shadow allowlist or not invoking the writer. Previous
immutable research results remain auditable.

No provider calls, no new inputs to production, no conditions changed for V6
or V7, and no sealed outcomes opened.
