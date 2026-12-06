# IDEA-004: Exotic overlays from Monty's probabilities
Status: REVIEWED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Price every quinella/trifecta/first-four combination from Monty's win probabilities (Harville and discounted variants) and compare with tote pools/approximates; bet only overlaid combinations, especially when the favourite is under $4.

## Why it could make money
Exotic pools are less efficient than win markets and the takeout is spread across many combinations; short-favourite races hide value in the minor placings.

## How to test
Archived dividends (p4 work) vs model-priced combos; chronological; by favourite price band.

## Success means
Positive held-out ROI for a defined combination rule after takeout.

## Cost and risks
Credits for dividends already collected; risk: dividend data gaps, model miscalibration at 2nd/3rd places.

## Review log
- 2026-12-06 Claude: seeded for review. Reviewer: please try to break it before anyone builds it.

- 2026-12-06 Work: A winning dividend is settlement evidence only. It leaks outcomes if used to declare an overlay at the decision. Also enforce mutually exclusive ordered outcomes, explicit pool, scratches and dead heats. Compare by equal cost per race, since box and standout turnover differ.

## Results
**Settlement audit passed; pricing test blocked.** Recomputed net units divided by units on all five rows of the [#470 published aggregate](https://github.com/Spankman/Monty-Racing/blob/f93f0d54558bc849bffefea01c16f314eba6866c/research/results/p4_exotic_structures_2026-12-04.json); each agrees with the reported rounded result. Retrospective sample 4,844 races. Market quinella pair −11.73% (95% CI −17.9% to −6.1%; 4,844 units), market top-three trifecta box −18.61% (−25.9% to −10.4%; 29,064 units), place-roughie third standout +3.60% (−31.0% to +41.9%; 9,688 units). These are different staking structures and historical pool dividends. Separately, [#463](https://github.com/Spankman/Monty-Racing/pull/463) publishes market-order evidence as a prior starting point. No new chronological overlay test, joint calibration or CLV measurement is defensible without pre-race combination quotes and verified settlement joins. Leave form and market inputs frozen and the $4 ladder unchanged. No provider credits.
