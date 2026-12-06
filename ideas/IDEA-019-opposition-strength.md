# IDEA-019: Opposition Strength Index
Status: PROPOSED | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea and potential value
Extend existing class/dropper and race-relative form research, IDEA-006 and IDEA-002. Build lagged opponent ratings using only results available before each race; compare against class and market baselines on chronological holdout. Avoid future opponent results, circular ratings and sparse runner histories.

## Success means
Incremental out-of-sample predictive or measurement value, with calibration, net ROI, CLV where available, uncertainty and coverage reported; no promotion without owner approval.

## Cost and risks
Reuse existing permitted evidence only; zero new paid acquisition authorised. Defer if data unavailable. No new pipeline or frozen-engine changes.

## Review log
Independent challenge requested.

- 2026-12-06 Work: Independent challenge: Opponent ratings can repeat market information and reward fields with richer data. Require matched time, prior-only rival ratings, explicit coverage and a direct-history comparator.

## Results

**Work-owned coordinated directive, 6 Dec.** New offline 82-month diagnostic using each horse's latest admissible prior start. Its opposition rating is the mean pre-race, 365-day smoothed win-minus-market residual of at least three rated rivals, excluding the horse itself. Require earlier-day same-ID and same-folded-name agreement for the last-start link; ambiguous days rejected. Market benchmark uses normalised scheduled-off exchange quotes. Compare market alone, market plus direct horse history, and the same with opposition. No frozen predictor modifications. Strict earlier dates are a temporal guard, but source publication and cross-race authority identity are unverified.

Fit 68,094 races through 2023, validation 17,035 in 2024, diagnostic 30,929 races / 297,195 runners in 2025–Oct 2026. These dates were inspected by other experiments. No tuning on this split and no claim of an untouched project holdout. 24,784 diagnostic runners (8.34%) had admissible opposition input. Opposition versus direct log-loss delta in 2024 +0.000028 nats (95% paired day interval −0.000015 to +0.000070), later −0.000020 (−0.000049 to +0.000009). Later raw / direct / opposition race log loss 1.762243 / 1.762305 / 1.762286, race Brier 0.770229 / 0.770248 / 0.770239; opposition top pick expected 34.93%, observed 35.57%. Unverified scheduled-off quote proxy, one unit per top pick and 5% assumed commission, raw −2.23% vs opposition −2.40% net ROI. This is a quote proxy, not realized returns. No verified CLV or class-controlled matched confirmation. The small signal is inconclusive, with poorer headline results than market. Do not tune this construction on the same years. [Script](https://github.com/Spankman/Monty-Racing/blob/42852874173d27c3c84da32a841db0e7fb32ff81/operations/audit/idea019_opposition_replay.py) and [aggregates](https://github.com/Spankman/Monty-Racing/blob/42852874173d27c3c84da32a841db0e7fb32ff81/operations/audit/IDEA_019_OPPOSITION_20261206.json).
