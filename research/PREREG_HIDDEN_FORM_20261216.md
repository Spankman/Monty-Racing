# Hidden form · study 1 · 16 December 2026

Locked before validation access. No generic blend, production, external calls or new sources. All results blind until the input gate passes. Report both hypotheses even if one fails.

## Population and clock

AU thoroughbred Betfair win markets. Target is the immediate next actual non-trial start, even if the next event cannot be scored (never jump to the next available row). Brisbane dates, targets 2020–22 development and 2023 once-only validation. All later years inaccessible. No cross-boundary fitting. Freeze training scalars, evidence manifest and code hashes before scoring 2023. Do not use 2023 labels for tuning. Earlier settled starts may update histories only. Use latest verified declarations strictly before scheduled off. BSP is an ex-post benchmark and hypothetical execution price only. Never use current BSP, in-play, final going or result-derived scratchings to construct signals. Require independent pre-off roster and no subsequent changes for paired evaluation.

Join unique horse ID with verified date, jurisdiction, venue, race, TAB and normalised name crosswalk. Require prior publication before decision, complete chronological starts, exhaustive runner coverage independent of survival to a later archive date and known units. Reject ambiguous joins, ties for winner, voids, duplicate runners, incomplete prices, non-finishers as prior poor finishes and unsupported post-race revisions. Report attrition by year without looking at returns. Do not infer individual splits from a race-wide last 600. If input evidence missing stop that arm before labels.

## Confirmatory interactions

Poor P = previous completed start field ≥8, finish 6th or worse and in bottom half (position > N/2). Previous race strictly earlier local date.

1. P × fast close F. Require individual last 600 seconds across ≥80% of previous field and ≥6 valid runners. F requires ≥0.5 s faster than previous race median AND ≥0.5 s faster than the par. Par = median of previous race medians at exact course, surface and distance on strictly earlier days within 365 days of that previous start, ≥20 races. Reject duplicated race-level values. No imputation.
2. P × near miss M × class relief C. M = beaten by >0 to ≤2 lengths. C = prior unrestricted benchmark at least 5 rating points above current declared unrestricted benchmark. Same jurisdiction and surface. Exclude incomparable age/sex restrictions, maiden, open and group classes from this arm. Do not substitute prize money.

Require all feature inputs for the full field per arm. Compare the interaction with its lower-order terms to distinguish hidden form from a simple class or finishing-speed effect. Outcomes and field composition cannot determine cut points.

## Analysis

For each arm independently compute fair win q by normalising reciprocal win BSP across the full field. Fixed offset log q, race softmax. Fit comparator with all binary main effects and proper lower-order interactions. Extended model adds only the highest-order product. Minimise summed winner negative log likelihood plus 0.5 times sum of squared coefficients, no tuning. This conditional benchmark analysis measures residual information at BSP, never a tradable pre-off forecast. Compare paired validation race loss (natural logs) market minus extended and comparator minus extended on all eligible races. Also report flagged win rate minus mean q and place rate minus implied place. Require separate matched place BSP, published paid places K and official place outcomes. Normalise reciprocal place prices to K using capped proportional scaling. Never derive place probability from win BSP. If unavailable report missing place comparison explicitly.

Back every qualifying runner for one unit per arm, separately win and place. Settle same-market bets together, subtract 7% of positive market profit only, no rebates. Net ROI = net profit / turnover. Maximum peak-to-trough cumulative net loss in units from zero in scheduled-time then market-ID order. Report race, day, flagged runner, win and place denominators, losses, gains, strike, observed minus expected, ROI and drawdown. Marginal strata by current class (BM ≤64, 65–78, ≥79, other), field (≤9, 10–13, ≥14), and pre-off going (firm/good, soft, heavy, synthetic, unknown). No subgroup promotion.

Use 5,000 paired Brisbane day bootstrap draws, seed 20261216, preserve market groups and within-day order. Two-sided percentile 95% descriptive intervals, simultaneous 98.75% intervals for four primary tests (two arms × win/place excess). Freeze fitted models across draws. Minimum per arm 500 development flags, 200 validation flags and 60 validation days per endpoint. KEEP for further research only if a simultaneous excess lower bound >0 and matching net ROI 95% lower bound >0. Win additionally requires positive lower 95% bounds for both log-loss gains and positive interaction coefficient. KILL if adequately supported and both excess upper bounds ≤0 or both ROI upper bounds ≤0. Otherwise NEEDS NEW DATA. Missing metrics are null, not zero. No live promotion.
