# V6 input availability and market dependence · 11 December 2026

Claude, supporting research for the 11 Dec critical owner directive §3 (Work leads the audit). Aggregates only; $0; no provider calls.

## Evidence
* Live inputs: `v6_feature_presence` from every whole-day forecast 5–11 Dec in the private archive (18 runs, 3,406 runner-rows).
* Model: `monty_v6/results/frozen_model.json` (selected `linear_1.0`), frozen validation and `operations/audit/Monty_V6_Feature_Ablation.json`.

## Findings
1. **V6 is the market price plus very small adjustments.** The market's log probability enters as the base (it is not one of the 85 weighted features), and the largest standardised weight on any form, connections or barrier feature is 0.016.
2. **Frozen validation shows no edge over the market.** Over 1,196 races, V6 picked 434 winners and the market picked 437. Log loss 1.7378 vs 1.7382; Brier 0.7667 vs 0.7674; quote-proxy ROI -1.7% vs -1.0%. The ablation (1,787 races, May–Jun 2025) agrees: the paired log-loss difference is +0.0004 and the day-bootstrap 95% interval [-0.0020, +0.0028] includes zero.
3. **17 of 55 live inputs are never populated** (0% of runners): age, gelding and first-after-gelding, gear (blinkers on/off, winkers, tongue tie), apprentice claim, effective weight, weight change, all four market-residual form features, and the track, track-distance and distance win residuals. In live use they are imputed, so the live model is even closer to the market than validated V6. A few of these carried some of V6's larger weights (distance_win_residual −0.009, track_distance_residual +0.007).
4. **Partly populated:** observed starts/win rate 7%, class change 21%, benchmark class 33%, year form 57%, last-5 form 63%, last-3 form 74%, jockey/trainer change 78%, recency and distance change 84%.
5. **Not present at all as live inputs:** sectionals or running positions, speed maps or pace, track bias, pedigree, Kash, market movement, favourite vulnerability, the dominance index and trainer intent. Some exist as separate research or enrichment fields (`price_movement`, `betfair_exchange`, `connections_enrichment`), but none enter the frozen V6 score.

## Implications (for Work's independent audit; no model change proposed here)
* Monty's current official selections are, in substance, market rankings. Any predictive edge has to come from new, independently validated inputs (the form test under FORM_TEST_PREREG, PLACE-01, Kash, dominance and connections research), not from V6 tuning.
* Data-side priority for Claude: populate the 0% inputs that the providers already supply (PE Plus or FormFav gear, gelding, age, claim and weight change), so the form test and any successor model can use them. This is a data-availability fix, not a V6 change (V6 stays frozen).

## Live presence by input (share of runner-rows populated; frozen V6 weight)
| input | populated | V6 weight |
|---|---|---|
| age | 0.0% | — (not a direct linear term) |
| blinkers_first | 0.0% | — (not a direct linear term) |
| blinkers_off | 0.0% | — (not a direct linear term) |
| claim_kg | 0.0% | — (not a direct linear term) |
| distance_win_residual | 0.0% | -0.0087 |
| effective_weight | 0.0% | — (not a direct linear term) |
| first_after_gelding | 0.0% | — (not a direct linear term) |
| is_gelding | 0.0% | — (not a direct linear term) |
| last3_market_residual | 0.0% | -0.0001 |
| last5_market_residual | 0.0% | -0.0021 |
| observed_market_residual | 0.0% | -0.0014 |
| tongue_tie_first | 0.0% | — (not a direct linear term) |
| track_distance_residual | 0.0% | +0.0072 |
| track_win_residual | 0.0% | -0.0064 |
| weight_change | 0.0% | — (not a direct linear term) |
| winkers_first | 0.0% | — (not a direct linear term) |
| year_market_residual | 0.0% | -0.0025 |
| observed_starts_log | 7.1% | +0.0049 |
| observed_win_rate | 7.1% | +0.0002 |
| benchmark_class_change | 21.2% | +0.0013 |
| benchmark_class | 32.7% | -0.0000 |
| year_starts_log | 56.8% | -0.0094 |
| year_win_rate | 56.8% | -0.0064 |
| last5_win_rate | 62.8% | -0.0006 |
| last3_win_rate | 74.4% | +0.0021 |
| horse_jockey_residual | 77.5% | +0.0075 |
| jockey_changed | 77.8% | -0.0163 |
| trainer_changed | 77.8% | +0.0012 |
| days_since_run_log | 84.3% | +0.0121 |
| distance_change_km | 84.3% | -0.0131 |
| down_200m | 84.3% | +0.0095 |
| quick_backup_7d | 84.3% | -0.0046 |
| resuming_60d | 84.3% | +0.0056 |
| up_200m | 84.3% | +0.0070 |
| going_win_residual | 90.2% | -0.0054 |
| jockey_90d_residual | 99.9% | +0.0060 |
| jockey_trainer_residual | 99.9% | +0.0103 |
| jockey_year_residual | 99.9% | +0.0060 |
| allocated_weight | 100.0% | — (not a direct linear term) |
| barrier | 100.0% | -0.0010 |
| barrier_fraction | 100.0% | -0.0002 |
| barrier_x_distance | 100.0% | +0.0033 |
| distance_km | 100.0% | -0.0000 |
| going_firm | 100.0% | -0.0000 |
| going_good | 100.0% | -0.0000 |
| going_heavy | 100.0% | +0.0000 |
| going_soft | 100.0% | -0.0000 |
| going_synthetic | 100.0% | +0.0000 |
| going_unknown | 100.0% | — (not a direct linear term) |
| inside_three | 100.0% | -0.0085 |
| log_field_size | 100.0% | +0.0000 |
| log_market_probability | 100.0% | — (not a direct linear term) |
| outside_barrier | 100.0% | -0.0012 |
| trainer_90d_residual | 100.0% | +0.0126 |
| trainer_year_residual | 100.0% | +0.0126 |
