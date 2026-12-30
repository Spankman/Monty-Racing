# Pre-registration — Human Astra Stage 0/1: factor inventory and market-adjusted Form Momentum

Owner brief: Human Astra Predictability Programme (Peter Ferguson, 30 Dec 2026), assigned to Claude.
Written and committed **before** any outcome in this study is examined.

## What is new (not a repeat)

- Form Ledger pass 1 tested raw finishing-position level and trend (NO_GO). Pass 2 tested prep stage, distance change
  and class change (NO_GO). The 2,187 matrix tested seven factor groups. The original Astra 1 momentum test was
  BLOCKED on data. None of these measured **how a horse ran relative to what the market expected of it at prior starts**.
- This study does that: a lagged market-adjusted performance residual (MAR), using only prior starts strictly before
  the target race date.
- The prior-start market is the archive scheduled-off best-back proxy, which is public before the later target race.
  BSP is never used for the target race except as settlement evidence.

## Data

- Private Form Ledger history, archive commit `389217b56db527668fbbbbd184e04106c2db5475`, 2020–2023 annual files only.
- AU thoroughbreds. Target races must be complete fields (field_size = rows, unique saddlecloths), with a scheduled-off
  back price above 1 for every runner and exactly one winner. Prior starts may come from any ledger race with a priced
  complete field.
- Horse identity: `horse_ref` when present, else country plus normalised name. Same-day repeats are excluded.
- 2020 is burn-in only (history accumulates; no fitting or evaluation targets in 2020).
- 2024 to 31 Oct 2026 is sealed and is not read.

## Stage 0 — inventory (descriptive, no outcomes)

Per year: the non-empty rate of every ledger column, and the share of target runners with 1+, 3+ and 6+ prior ledger
starts within 365 days.

## Stage 1 — features (frozen here)

For prior start j: q_j is the field-normalised scheduled-off implied probability, and m_j is its market rank.
- `won_res_j = won_j − q_j`
- `rank_res_j = (m_j − finish_j) / (n_j − 1)`, exact finishing positions only (positive means it beat its market rank).

Use up to 6 most recent prior starts within 365 days, with shrinkage constant k = 3:
- **F1** = Σ won_res / (n + 3)
- **F2** = Σ rank_res / (n_exact + 3)
- **F3** trend = mean rank_res of the last 2 minus mean of the earlier ones (needs 4+ exact; else 0), times n_exact/(n_exact+3)
- **F4** improved despite losing = last start lost and rank_res ≥ 0.25
- **F5** faded favourite = last start market rank 1 and finished 4th or worse
- **F6** has_history = at least 1 prior start
- **RAW** comparator (not market-adjusted) = Σ (1 − (finish−1)/(n−1)) / (n_exact + 3) − 0.5·n_exact/(n_exact+3)

Missing history: every feature is 0 (neutral). Nothing is imputed.

## Models

Conditional logit per race: score = b0·log(market q) + Σ b·features, L2 penalty 0.5·‖b[1:]‖², b0 bounded [0.05, 5].
- M0 market only
- M1 market + F1–F6 (primary)
- M2 market + RAW (raw-form comparator)
- M3 market + RAW + F1–F6 (does market adjustment add anything beyond raw form?)

## Evaluation

- **Fold A:** fit 2021 → test 2022. **Fold B:** fit 2022 → test 2021.
- Primary metric: mean Δ log loss per race (M1 − M0) on the winner, with a 2,000-rep day-block bootstrap.
- **GO gate (pre-registered):** in BOTH folds, point Δ < 0 and the 97.5% upper bound < 0, with at least 5,000 test races
  per fold.
- Secondary, reported whatever the result:
  - M1 vs M2, and M3 vs M2
  - multiclass Brier
  - calibration slope
  - A/E winners by price band (<4, 4–<10, 10+)
  - hypothetical gross ROI and a 5%-commission sensitivity for $1 on each runner with model/market ≥ 1.20,
    settled at the archive proxy price (labelled as a proxy, not an executable price)
- **2023:** fit on 2021–22 and evaluate once. 2023 has already been examined in earlier passes, so it is reported as
  exposed confirmation, not as fresh independent validation.

## Stage 1b — pre-specified interactions (no others)

Each one is added singly to M1 and judged by the same gate against M1:
- F2 × benchmark class drop
- F2 × first-up
- F2 × field ≥ 12
- F2 × roughie band (≥ $10)
- F2 × Sweet Spot band ($4–<10)
- F2 × distance change ≥ 200 m

## Categories (descriptive only, no category fits in Stage 1)

M1 vs M0 Δ log loss within:
- maiden, benchmark, class/other, listed/group (from the `race_class` text)
- field size 4–7, 8–11, 12+
- distance ≤1200, 1201–1600, 1601–2000, 2000+
- favourite price < 2.5, 2.5–4, 4+

Only cells with 500+ races are reported.

## Decision rule

- **GO:** a bounded V7 candidate under the owner's auto-admission policy, with the exact live mapping verified first.
  The live PE form cache has prior positions, but prior-start market prices must be confirmed as available live
  before any weight goes live.
- **NO_GO:** recorded in the Register and not retested without materially new evidence or method.

Outputs are aggregates only. No per-runner rows are published. A$0, no provider calls, no production change.
