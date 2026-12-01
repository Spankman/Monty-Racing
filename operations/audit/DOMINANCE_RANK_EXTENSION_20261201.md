# Opposition depth and market agreement · 1 December 2026

Exploratory follow-up to [the probability-gap replay](DOMINANCE_REPLAY_20261201.md). Same 584 AU races, 6,004 runners and 15 previously exposed June 2025 dates. Frozen engines and original race leaders retained. Each optional ranker changes only the ordering of eligible races. No fitting, new features, thresholds or provider acquisition.

Opposition score = leader probability divided by leader probability plus the root sum of squared opponent probabilities. It discounts a concentrated challenge from one or more rivals. Model–market agreement score = geometric mean of the leader's model and archived market probabilities. Neither score is a re-estimated win probability. Controls are top three per date under same-engine frozen probability and archived market probability. Starting-price return proxy uses 5% commission on winning profit.

| Ranker | Wins / 45 | Strike rate | BSP proxy ROI | Picks matching engine probability | Picks matching market |
|---|---:|---:|---:|---:|---:|
| V6 opposition | 24 | 53.3% | −12.85% | 38 | 38 |
| V6 agreement | 25 | 55.6% | −11.07% | 44 | 45 |
| V7 opposition | 24 | 53.3% | −12.57% | 34 | 37 |
| V7 agreement | 25 | 55.6% | −11.07% | 43 | 44 |

Probability-only controls were V6 25/45 and −11.07%, V7 25/45 and −10.69%. The archived market control was 25/45 and −11.07%. Opposition changed actual picks but neither engine's strike rate or proxy ROI improved. Agreement largely reproduced the market selections. Across eight comparisons and two outcomes, all Bonferroni-adjusted approximate date-block intervals included zero (floating-point roundoff near zero). All picks settled below $4 BSP. There is no evidence here for longer-priced races, a live pre-race price improvement or independent out-of-sample calibration. The familywise adjustment covers this extension; earlier exposure to the sample and sequential research choices remain limitations.

Keep probability-only ordering. A next meaningful test needs independent later complete card snapshots plus timestamped form and official settlement. Roughie event timestamps and matched exotic results/dividends remain unverified. No production change.

Reproduce with `PYTHONPATH=PINNED_V7_CHECKOUT python operations/audit/dominance_rank_extension.py ARCHIVE PINNED_V7_CHECKOUT/v7/artifacts/fold_3_model.json` using the same verified artifacts as the [first replay](DOMINANCE_REPLAY_20261201.md). [Aggregate output](DOMINANCE_RANK_EXTENSION_20261201.json).
