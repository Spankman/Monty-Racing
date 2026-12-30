# Pre-registration — Human Astra Stage 3: racing-condition weights on top of Candidate A

Committed before any Stage 3 outcome is examined. Owner direction (30 Dec): edges live in racing conditions
(season, metro vs country) and should be added to V7 without double counting.

## Design

- **Base:** market (2021 scale) + Candidate A, the live V7 change from #929. Candidate A weights are fixed:
  class_rise, barrier_rel and weight_rel at +0.025 per 2021 SD.
- **Non-overlapping partition:** 8 cells = season (summer Dec–Feb, autumn, winter, spring) × venue (metro list vs
  provincial/country). Every race is in exactly one cell, so cell weights never stack.
- **Within each cell:** all singles and all pairs of the 18 Stage 2 factors at the 6 non-zero levels, added to the base.
  Select the best mix on 2021.
- **Cell GO:** 1,000+ races in the cell in both 2021 and 2022, 2022 Δ log loss vs base with 97.5% day-bootstrap upper < 0,
  and 2023 point estimate < 0. 2023 is exposed, so it can veto a cell but is not fresh validation.
- **Combined check:** apply base + every GO cell's weights on the full 2022 and 2023 years, compare with the base alone,
  and replay tips.
- **Admission:** only GO cells enter V7, as a per-race cell adjustment using live date and venue. If no cell passes,
  nothing changes.

Aggregates only. Ledger `389217b56d`. Sealed period untouched. A$0.
