# Frozen V6 benchmark verification · Cody · 7 December

Source main `1be345822b2f62cead5e779aaedb4e5b541f17fd`. Frozen JSON SHA-256 `f44e31f74ed017f915963950b17f144fbf6c994854403a39ba197fe5923d3fb7`. Selected `linear_1.0`.

| Original validation aggregate | Frozen V6 | Normalized market |
|---|---:|---:|
| Races | 1,196 | 1,196 |
| Winner log loss | 1.73782536 | 1.73821422 |
| Top-pick wins | 434 | 437 |
| Top-pick strike | 36.2876% | 36.5385% |
| Quote-proxy ROI, 5% on winning profit | −1.6987% | −0.9760% |

These reproduce the rounded owner figures from the saved aggregate. The point difference is −0.000388856 nats/race, with V6 behind on strike and on quote-proxy ROI. There is no demonstrated advantage. Statistical distinguishability from zero is undetermined. The original race-paired predictions, outcomes and dates were unavailable and marginal hit intervals cannot recover paired loss uncertainty. V6's README requires the original V5 cleaned runner export, absent at the documented main path and in this workspace. The original April validation was used for model selection and cannot certify generalization.

## Market influence and Selection DNA (024/026)

Source inspection confirms per-race softmax of log normalized market probability plus a standardized linear correction. Largest absolute coefficient: jockey_changed, −0.0162640021 per standard deviation. This is a coefficient, not a bound on the joint probability shift. Historical market-relative columns are observed_market_residual, year_market_residual, last3_market_residual, last5_market_residual, track_win_residual, distance_win_residual, track_distance_residual, going_win_residual, jockey_year_residual, jockey_90d_residual, trainer_year_residual, trainer_90d_residual, jockey_trainer_residual and horse_jockey_residual. Remove all fourteen and their missingness indicators plus the market offset and market-derived selection/availability features from a genuine market-blind challenger. Lagged outcome minus historical market expectation is market information even without future leakage. The original code holds out same-day outcomes, but retrospective going, jockey changes and assumed next-local-day outcome availability do not certify publication-time validity.

## Reproduction and acceptance

Run `python operations/audit/v6_market_validation.py monty_v6/results/frozen_model.json` for aggregate verification. Pass private `--earlier` and `--later` NPZ arrays with race-unique IDs `race`, ISO racing dates `day`, winner flags `y`, same-basis displayed back odds `odds`, and held-out runner matrix `X` in exact frozen input order. Verify all original cohort and artifact hashes before empirical reproduction. The diagnostic reconstructs the frozen linear scoring formula, builds the raw inverse-odds market and fits a single normalized power recalibration on earlier days only. It computes paired race log-loss differences with seeded 95% percentile race and day-cluster bootstraps, each on identical races. Day resampling retains all races in a sampled day. It reports p(V6)−p(market) in percentage points on every $10+ runner, independent of selection and qualification. Actual Ruffy variation, recalibration exponent and bootstrap results remain unmeasured. Two synthetic tests passed (`python -m unittest discover -s operations/audit -p test_v6_market_validation.py`). This tool consumes no provider credits.

Future models must preregister complete as-of inputs, a split by whole chronological days, untouched holdout, comparison cohorts and economically meaningful improvement before outcomes are opened. Compare raw market, recalibrated market and frozen V6 on identical decision-time quotes and races. Require the day-clustered 95% paired interval for candidate minus recalibrated-market log loss to be entirely below zero and meet the preregistered effect threshold. Report race-only interval as sensitivity, calibration by odds band, Brier, coverage, missingness and subgroup multiplicity. Require positive net ROI and positive same-book executable CLV with uncertainty on a prospectively locked policy, using verified timestamps, commission, scratches, deductions and voids. Keep hypothetical displayed-quote ROI apart from financial evidence, and win, roughie and exotic records separate. With absent evidence or underpowered intervals, stop before promotion.

This consolidates IDEA-024 measurement and IDEA-026 attribution into one validation workflow. #564 and IDEA-022 remain untouched. Zero spending or provider calls; no production, model or selection change.


### 7 December · verified sync

Private-archive Git history cleanup is complete (`eb43e7d`, quote retention compliance §11). Owner recovery key rotation and 16/16 verification passed. Research decryption is restricted to GitHub Actions with derived outputs only. Owner-approved #593 slip text is live: “Market-led selections · edge not yet proven”, “BEST BET · MARKET-LED”, and “RUFFIES · LONGSHOTS · NO PROVEN EDGE”. The permanent shortcut register is case-insensitive and existing approvals still apply.
