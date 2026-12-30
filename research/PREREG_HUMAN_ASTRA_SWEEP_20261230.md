# Pre-registration — Human Astra Stage 2: weighting-level sweep

Owner direction (30 Dec 2026): test not only which form factors to use but **at what weight, in every mix**, and replay
how each mix would have tipped. Committed before any Stage 2 outcome is examined.

## Data and clocks

- Form Ledger history at `389217b56d`, AU thoroughbreds, complete priced fields with one winner (as in Stage 1).
- 2020 is burn-in for lagged features. **2021 = selection year. 2022 = confirmation year.**
  2023 = exposed check (seen in earlier passes). The sealed period is not read.
- Everything is lagged: horse, jockey and trainer histories update only after the whole race day.
  Prior-start market = archive scheduled-off proxy. Target-race BSP is never a feature.

## Factors (18, standardised on 2021; missing = 0 = neutral)

1. MAR won residual
2. MAR finish-vs-market-rank residual
3. MAR trend
4. Raw finish level
5. Wins in last 3 ledger starts
6. log days since last start
7. First-up
8. Second-up
9. Third-up
10. Distance down ≥200 m
11. Distance up ≥200 m
12. Benchmark class drop
13. Benchmark class rise
14. Barrier position relative to field
15. Weight relative to the race mean
16. Apprentice claim
17. Jockey market-adjusted strike: (wins − Σ market prob) / (rides + 20), cumulative from 2020, lagged
18. Trainer market-adjusted strike, same

## Weight levels

Each factor weight ∈ {−2, −1, −0.5, 0, +0.5, +1, +2} × 0.05 log-odds per SD, added to the market log-probability scaled
by the 2021 market-only fit.

Search:
- all singles (126)
- all pairs (153 × 49)
- triples among the 8 best single factors on 2021 (56 × 343)
- 20,000 random mixes (each factor at 0 with probability 0.5, otherwise a uniform non-zero level; seed 20261230)
- fitted L2 conditional logits on 2021 at penalties 1, 10 and 100

## Replay ("how it would have gone"), $1 bets at the archive proxy price, gross; 5% commission sensitivity

- **TOP:** model top pick in every race
- **SWEET:** best model runner priced $4 to <$10 when model/market ≥ 1.10
- **ROUGHIE:** $10–25, model win chance ≥ 7%, model/market ≥ 1.10

## Decision rules (fixed now)

- **Candidate A:** the single best mix by 2021 Δ log loss vs the market.
  GO if its 2022 Δ log loss has a 97.5% day-bootstrap upper bound below 0 AND the 2023 point estimate is below 0.
- **Candidate B ("robust"):** best by the worse of 2021 and 2022. Its 2023 result is reported as the only remaining
  check; it is weaker evidence because 2023 is exposed.
- **Luck check:** among the 2021 top 50, how many also improve in 2022. Under no signal, about half or fewer would.
- **ROI** is secondary and noisy. A mix that only wins on ROI in one year is not admitted.
- **Categories:**
  - race type: maiden, benchmark, class/other, listed/group
  - field size: 4–7, 8–11, 12+
  - distance: ≤1200, 1201–1600, 1601–2000, 2000+
  - Singles and fitted L2 are run within each cell. A cell weight needs 1,000+ races in each year and the same
    Candidate A gate.
  - **Racing conditions (owner, 30 Dec: "don't put it down to luck — winter, good tracks, metro vs country"):**
  - season: summer Dec–Feb, autumn, winter Jun–Aug, spring
  - metro (explicit principal-track list) vs provincial/country
  - Saturday vs midweek (a quality proxy)
  - going from the ledger `track_condition`: good, wet (soft/heavy), firm, synthetic. Coverage is reported; the cell is
    skipped if thin.
  - crosses: metro Saturday, country midweek, winter country, spring metro, maiden country, benchmark metro
  - Within every cell, all singles and all pairs are swept at every level on 2021, plus fitted L2. GO needs the 2022
    97.5% upper bound below 0, with 1,000+ races in each year. Also reported: how many of the cell's top 10 hold up in
    2022, and the 2023 point estimate.
  - A condition edge must repeat in the same condition in a different year. That is how a real "winter edge" is told
    apart from luck.
- Provincial vs country cannot be split from the ledger (no official tier field), so the two are combined, not guessed.

## Stage 1 result carried in (30 Dec)

MAR NO_GO: 2021→2022 ΔLL +0.00012, 2022→2021 +0.00006, 2023 +0.00026; no interaction or category passed.
MAR factors stay in this sweep only as candidates alongside the others.

## Admission

GO mixes become bounded V7 candidates only after their factors are verified as available live. Otherwise they stay neutral.
Results are aggregates only. A$0, no provider calls, no production change.
