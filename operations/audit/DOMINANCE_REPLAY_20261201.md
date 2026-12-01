# Best-bet dominance and research evidence · 1 December 2026

**Finding:** The leader–runner-up probability gap did not improve either frozen engine over ranking race leaders by their original win probability. Do not add a dominance weight or change the daily ticket policy from this replay.

## Matched retrospective replay

The retained 1–15 June 2025 AU archive contains 584 complete races and 6,004 runners. Verified all 55 frozen V6 artifacts against the pinned manifest and the V7 model against its SHA-256. V6 fitting/model selection preceded June; V7 calibration ended 31 May. No fitting or threshold selection occurred here. This development window had been examined before and its reconstructed card fields lack certified decision-time publication timestamps. It is a chronological replay, with no claim of blind or prospective validation.

Each policy took one leader per eligible race and ranked its three choices per calendar day at equal one-unit stakes. The tests compare model probability, model probability gap, the archived market-probability leader and a separate shortest-BSP rule. The shortest-BSP comparator is retrospective and uses the closing price, not a verified available earlier offer. The archived market-probability leader matched the shortest BSP in 542/584 races. A complete hindsight daily board cannot prove that all choices were simultaneously actionable on a live card. No standard-qualification or exotic return is simulated. BSP win return assumes 5% commission on each win's profit.

| Ranking | Wins / 45 | Strike | BSP proxy ROI | Mean leader probability | Binary leader Brier |
|---|---:|---:|---:|---:|---:|
| Archived market probability | 25 | 55.6% | −11.07% | 61.3% | 0.258 |
| Shortest BSP | 23 | 51.1% | −19.14% | 62.8% implied | 0.265 |
| V6 probability | 25 | 55.6% | −11.07% | 61.0% | 0.257 |
| V6 gap | 24 | 53.3% | −11.43% | 59.8% | 0.261 |
| V7 probability | 25 | 55.6% | −10.69% | 58.1% | 0.255 |
| V7 gap | 22 | 48.9% | −20.84% | 56.8% | 0.252 |

All 270 policy selections, including repeated races across policies, settled below $4 BSP, so no other odds-band performance was estimated. Across six paired comparisons and two endpoints, every Bonferroni-adjusted day-block interval included zero. For gap vs same-engine probability, ROI differences were −0.36 percentage points for V6 (−21.68 to +18.80) and −10.15 for V7 (−45.43 to +15.58). Day-block intervals are approximate with only 15 days and do not correct for earlier exposure to this archive. Reported Brier scores describe each differently selected subset and are not proof of better calibration. Full strike, ROI, bootstrap and band results are in [aggregate output](DOMINANCE_REPLAY_20261201.json).

## Roughie feature support and blocked validation

4,024 starters had BSP at least $10, of which 182 won. That is an archive support count, not eligible named fixed-win odds or an ROI finding. On those starters, 2,283 had both recent form and distance change populated (107 winners), 302 had both class and distance change (20 winners), and 4,024 had both trainer and jockey 90-day residuals (182 winners). No positive first-after-gelding or first-blinkers labels were present among these starters. Zero labelled events is a coverage issue. It does not establish no gear effect. The class/distance and trainer/jockey counts are not effect estimates. Condition histories, beaten-favourite status, gear publication times, interference and market movement need a compatible timestamped join. The older [roughie study](https://github.com/Spankman/Monty-Racing/blob/cd775dc07a0a716ecb47a6e4db934c5fb451a72a/operations/audit/RUFFIE_AUDIT_2026-11-26.md) did not establish robust positive proxy ROI. No new feature tuning was done.

## Exotic validation

Reuse the existing [boxed Harville arithmetic baseline](https://github.com/Spankman/Monty-Racing/blob/165f6424eee8e39c84a67c974e49ebab90c0bb76/operations/audit/BOXED_EXOTIC_BASELINE_20261130.md). The aligned win archive lacks complete finishing order and matched product dividends, and cannot test pace/overlooked runners for top-two or top-three results. Keep full frozen probabilities and the official $4 progression unchanged. Compare market, V6, and V7 Harville on the same future eligible fields, then compare a calibrated alternative on disjoint chronological days. Separate one-line boxed quinella from six-line trifecta and assess each on verified gross dividends minus total line spend. An observed tote dividend is an outcome, not a pre-bet quote.

## Next evidence

Before adding opposition depth, form consistency, class/distance or trainer/jockey interactions, freeze a small candidate family, capture timestamped pre-race market/field data and use an independent later cohort with day-level splits. Restore compatible form inputs with existing #355 work before treating feature coverage as predictive gain. Compare selected choices on identical decision-time snapshots and use paired date-clustered uncertainty. Preserve the prior negative and null results. No production change, purchases or provider calls.

Reproduce with `PYTHONPATH=PINNED_V7_CHECKOUT python operations/audit/dominance_replay.py ARCHIVE PINNED_V7_CHECKOUT/v7/artifacts/fold_3_model.json`. V7 checkout `efc51abb1595ef1eb8417e2d4e0d591f6d3c9378`; retained archive SHA-256 `77bdbd3812bbc2f7e763e206dbf285ca140d3a307b72a61b0c33a176ea32cc1a`.
