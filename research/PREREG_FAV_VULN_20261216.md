# Study 2 · Favourite vulnerability · 16 December 2026

Locked before this study reads 2023. Earlier Study 1 used overlapping 2023 aggregate outcomes. IDEA-022's 35.14% versus 34.58% is context only. Estimate baseline anew. No source collection, live recommendations or in-play features.

## Clock and cohort

Australian thoroughbreds in the ANZ archive, local meeting dates. Development 2020–22 then 2023 once. Never access later data. BSP defines retrospective off-time groups, benchmark and hypothetical fills only. No assertion a morning ticket could observe BSP. Require a complete settled win market with one winner and unique shortest BSP. Exclude co-favourites. Use advertised distance, class, draw and rider as declaration proxies only, no same-day results in features. Krok links require unique meeting, number, TAB and normalised name. Report matched/all AU Betfair starters before scoring filters. Require all runners linked for Krok-dependent current features and all draws or all riders present respectively to limit result-dependent missingness. Incomplete current Krok fields cannot gate the Betfair-only tests. Report limitations of historical declaration timestamps and name matching.

Track previous observed AU starts by normalised horse name from Betfair, invalidate ambiguous same-day names, conflicting known IDs and intervening Krok-only starts. Reset histories on missing Betfair months. Do not assume a debut implies first-up. Use only earlier dates for rider counts from fully linked fields with valid win results and complete rider lists. No 2023 model updates, routine prior-day history replay allowed.

## Six primary unions

1. F1 first start ≥90 calendar days after prior start, or next start within 90 days of that return.
2. F2 rise within like BM, numbered class or Listed/Group ladders (Study 1 grade function), or distance reduction ≥200 metres.
3. F3 draw ≥10 with ≥12 starters.
4. F4 favourite BSP ≤2.00 with ≥12 starters.
5. F5 different rider, current trailing 365-day win fraction strictly lower than previous rider's at the same cutoff. Require 30 rides each and full calendar warm-up.
6. F6 BSP ≥1.20 times explicitly identified opening win price (WIN_OPENING_PRICE or WIN_PREPLAY_OPENING_PRICE). Skip if absent. No substitution of extremes, averages, in-play or scheduled-off quotes.

## Tests

For each flag and baseline, score the favourite, second and third together, and all non-favourites with win BSP 10–30 inclusive. Exclude rank portfolio if a tie crosses third. Also report second and third individually when unique, descriptively. Overlaps never summed across portfolios. Include races regardless of whether favourite wins. Unit stakes per runner separately win and place, commission 7% on positive net market profit. A/E = successes / sum normalised implied probabilities. Study 1 fair prices, place cap and settlement reused. Where paid slots unavailable, realised place count only as settlement proxy, never as predictor. Missing place quotes excluded from place only. Report samples, strike, net ROI, drawdown and race winner log loss vs market. Fit one probability multiplier per group using development log loss only on 0.80–1.30 grid step .01, renormalise full field. Freeze settings hash before validation.

Paired local-day bootstrap 5,000 replicates seed 20261216, percentile 95% intervals. Family-adjusted two-sided bounds for six favourite win A/E tests and 24 beneficiary ROI tests separately (Bonferroni .05/6 and .05/24). Class family BM, CL, G, other and field ≤9, 10–11, ≥12 descriptive only. Never promote slices.

Require 500 development bets and 200 validation bets over ≥60 validation days per relevant endpoint. KEEP for research only if favourite adjusted win A/E upper <1, favourite multiplier <1 and 95% log-loss gain lower >0, and at least one supported primary alternative endpoint has adjusted ROI lower >0. KILL if supported favourite adjusted A/E lower ≥1 or all four supported alternative ROI upper bounds ≤0. Otherwise NEEDS DATA. No KEEP/KILL on incomplete archive read. Results concern the joint hypothesis, report vulnerability and profitability separately.
