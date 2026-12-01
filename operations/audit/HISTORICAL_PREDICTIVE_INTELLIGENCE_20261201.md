# Monty historical predictive intelligence · 1 December 2026

## Conclusion

The tested exchange-history features did not demonstrate predictive value beyond the archived market. The all-form offset model finished slightly worse than market alone on both chronological checkpoints. Simple form without a market offset performed materially worse. The recency/distance block gave the smallest favorable later point estimate, with its adjusted interval crossing zero and a worse 2024 point estimate. Keep frozen V6 official and V7 research-only. No new score is ready for promotion.

## Data and design

Read-only integrity check passed on the owner-private SQLite from [the acquisition audit](MULTISOURCE_HISTORICAL_ACQUISITION_20261201.md), compressed database SHA-256 `88c0a1781dd087ba7df027b281a245ddce7d698d20519af63b77a64728bfbff7`. Original archive contains 116,498 AU win markets / 1,128,760 runner rows and 16,029 NZ / 169,653. The earlier audit had already quarantined 223 conflicting publisher markets and enforced unique market/selection keys. Here 116,058 AU races with 1,124,715 observed runner records passed. Overlapping exclusions include 199 non-single-winner markets, 241 missing/non-early clocks and 30 incomplete quote vectors. The archive does not reliably expose abandoned races, declared scratchings, payouts or official dead heats; exclude non-unique winners, without classifying them all as ties. NZ remained separate and unused.

The benchmark is proportional inverse **scheduled-off observed exchange back price** on each observed field, with a scheduled clock strictly before the recorded off. This does not establish executable volume, availability at Monty's earlier freeze, independent starter completeness or quote chronology inside the feed. No BSP, full preplay aggregate or in-play value entered the predictors. BSP is reported only as a retrospective benchmark. Betfair data and the private database are owner-personal/internal use, without raw redistribution through Git.

Locked the [feature and evaluation design](HISTORICAL_PREDICTIVE_PROTOCOL_20261201.md) before viewing model results. Fit conditional softmax and fixed L2 on 68,094 AU races in 2020–23. Standardize using training rows. Test on 17,035 2024 races and 30,929 2025–October 2026 races, with no model selection on results. Secondary expanding-origin checks refit at the start of each year. Past Monty archive/model investigations cover parts of both proposed test years and earlier years supplied history. **No untouched independent holdout is claimed.** Sequential past results feed later dates only, with an assumed next-day availability boundary; actual publication times and revisions remain unverified. A synthetic check verified that same-day duplicate observations do not enter history, absent histories stay missing, and market offsets normalize correctly.

## Market benchmark, later replay

One top market selection per race, deterministic tie break, one unit per quoted selection, 5% commission on each winner's profit. **35.61% win strike**, log loss **1.762243**, race-summed Brier **0.770229**, ROI **−2.23%** (−688.79 units), **779.48-unit** maximum drawdown on daily settled equity and **25** consecutive losing selections. Favourite simulated ROI by year was −2.61% in 2025 and −1.76% in Jan–October 2026. This is a quoted-price simulation, with no inferred execution, liquidity, rebates or independent race reconciliation. Observed winners versus expected below use the normalized book probabilities. Each runner-band row is a separate all-runner diagnostic, so it is not a per-race betting strategy.

| Scheduled-off odds | Runner rows | Wins | Strike | Expected wins | Quote-proxy ROI |
|---|---:|---:|---:|---:|---:|
| 1–1.99 | 3,978 | 2,358 | 59.28% | 2,338 | −2.57% |
| 2–3.99 | 27,336 | 9,124 | 33.38% | 9,020 | −3.71% |
| 4–9.99 | 76,207 | 12,098 | 15.88% | 12,192 | −6.78% |
| 10–19.99 | 64,605 | 4,721 | 7.31% | 4,729 | −6.35% |
| 20–49.99 | 58,678 | 2,041 | 3.48% | 2,024 | −6.37% |
| 50+ | 66,391 | 587 | 0.88% | 626 | −15.15% |

[Aggregate results](HISTORICAL_PREDICTIVE_REPLAY_20261201.json) include BSP-only odds bands, market ranks, venue/state, distance, field size, raw-class grouping, calendar month/year and calibration summaries. Class group is approximate: 18,358 of 30,929 leaders fall into other/unknown. Metropolitan/provincial/country tiers and race-time going were not independently established and are excluded. Geographical segments are descriptive, without claims from scanning attractive small groups.

## Candidate feature availability

Exchange identity and consistent observed name are an internal linkage, not authority registration. No contradictory name or repeated same-day horse identity remained in this filtered dataset, and the implementation quarantines either. Reconstruct histories strictly before the race date. A previous eligible archive start is not necessarily the last real-world start. Missing dates are not debut evidence. Zero wins is distinguished from unknown; last-three/five remain null below required sample size. Training fills standardized missing values with a reference value plus a missing indicator and never claims that fill is form evidence.

| Historical candidate | Observed AU rows | Missing |
|---|---:|---:|
| Any eligible earlier start, latest result or days since observed start | 580,188 | 48.41% |
| Prior 365-day observed win rate | 467,955 | 58.39% |
| Three earlier starts | 179,098 | 84.08% |
| Five earlier starts | 60,310 | 94.64% |
| Prior favourite/beaten favourite flag | 571,058 | 49.23% |
| Two prior favourite flags for consecutive beaten-favourite calculation | 307,728 | 72.64% |
| Prior distance change | 580,182 | 48.42% |
| Same venue prior residual | 176,901 | 84.27% |
| Same 200m distance band prior residual | 297,306 | 73.57% |

These overlap conceptually with the frozen register's observed career/year, last3/last5, market residual, recency, distance and suitability fields. They use a deliberately different filtered history and no frozen feature defaults, and are not verified drop-in replacements. Current live count remains 13/43. Trainer/jockey, weights, gear, gelding, class transitions, true interstate travel, registered identity, verified going and sectionals lack compatible as-of data. Horse intent is represented only by observed prior favourite, recency and distance context. No new dominance re-ranking on already tested evidence, BSP substitution for time-series movement, or exotic inference from winner/place labels. Retain the $4 progression and separate win/exotic tracking.

## Conditional model comparison

Race-grouped mean negative log likelihood (lower is better), race-summed Brier and highest-ranked strike. No changes to V6/V7. The archive lacks genuine matched compatible frozen inputs for an honest new V6/V7 comparator.

| Later replay | Log loss | Race Brier | Leader strike | Leader quote-proxy ROI |
|---|---:|---:|---:|---:|
| Market only | 1.762243 | 0.770229 | 35.61% | −2.23% |
| Form only | 2.219838 | 0.886152 | 13.49% | −9.27% |
| Market plus all blocks | 1.762505 | 0.770270 | 35.59% | −2.27% |

All-form leader drawdown 775.59 units and longest losing sequence 25. Form-only drawdown 2,870.63 and longest losing sequence 67. Combined all-form minus market log loss **+0.000262** (familywise 95% weekly block interval **−0.000128 to +0.000658**); the 2024 estimate is **+0.000209** (−0.000353 to +0.000783). Form-only later delta +0.457595 (+0.443587 to +0.471818). Twenty policy/period contrasts corrected together. The code and full aggregate retain coefficients, coverage, Brier, expected strike and every unsuccessful experiment.

| Feature block alone on market offset | 2024 Δ log loss vs market | Later Δ |
|---|---:|---:|
| Outcome form/career | −0.000006 | +0.000143 |
| Market history and favourite context | +0.000121 | +0.000017 |
| Recency/distance | +0.000129 | −0.000064 |
| Venue and distance suitability | +0.000201 | +0.000078 |

All four individual blocks' adjusted intervals cross zero on both periods. Every leave-one-block-out replay remains slightly worse than market; all their later adjusted comparisons cross zero. The 2024 leave-form-out model is detectably worse than baseline on the adjusted interval. These are comparisons against market, not pairwise causal attribution from collinear features. No inferred feature importance from coefficient magnitude alone. Expanding walk-forward models trained only on prior years also lost on log loss to market in 2024, 2025 and 2026. [Expanding-window and sensitivity metrics](HISTORICAL_PREDICTIVE_ROBUSTNESS_20261201.json).

## Roughies and quote integrity

The research simulation considered at most one positive theoretical after-commission EV runner per race at $10+. The market-only apparent **+73.38%** quote-proxy ROI on 694 later picks is not evidence of sustainable profit: **all 694** occur in books below 100% implied probability, with totals as low as **26.72%**. For normalized inverse prices, positive EV can be created mathematically by an underround. A field marked complete within the observed source does not rule out stale, unmatched or omitted quotes. With underrounds removed the market creates **zero** such bets. This secondary screen is a diagnostic, not a tuned profitable policy.

The fixed market-plus-form roughie simulation returned **−11.05%** from 2,696 selections (138 winners; 387.35-unit daily drawdown; 147 consecutive losses). Underround-excluded expanding models returned −19.40% in 2024 (1,069 picks, 95% weekly ROI interval −42.19% to +3.98%), −20.90% in 2025 (886; −45.62% to +6.89%) and −32.57% in 2026 (675; −64.54% to +4.25%). No evidence of underestimated roughies from these inputs. This does not change Monty's owner-approved daily targets, standard qualifiers, one-per-race, $10 minimum or standalone win treatment.

## Ranked next research

1. Verify dated official fields and the pre-cutoff quote sequence for the 84 already screened September candidates. Extend exact identities and reserve a genuinely later complete card cohort before tuning.
2. Prioritize dated compatible trainer/jockey, form and independent going/quote lineage over more combinations of the same exchange-only history. Obtain a suitable chronological cohort for real V6/V7 and a fixed market comparator.
3. Research genuine market movements only where both observed snapshots predate the decision. Use paired market-relative and cost-aware evaluation.
4. Validate finishing order, dead heats, refunds, scratching adjustments and actual tote product dividends before exotic value or ROI claims. Existing three manually verified dividend fixtures do not support a benchmark.

Reproduce with `OPENBLAS_NUM_THREADS=2 python operations/audit/historical_predictive_replay.py PRIVATE_DATABASE.sqlite` and `OPENBLAS_NUM_THREADS=2 python operations/audit/audit_exchange_robustness.py PRIVATE_DATABASE.sqlite`. No fixed model artifacts, selection rules, production systems, subscriptions, provider credits or budgets changed. A$0 additional expenditure.
