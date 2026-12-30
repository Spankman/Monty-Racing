# Study 7 · Amendment 2 · 30 December 2026 (Claude, on owner instruction "1" to run now)

Registered **before any stewards incident is joined to any outcome**. The original preregistration
(`research/PREREG_STEWARDS_EXCUSE_20261217.md` at 646799e) and Amendment 1 (≥7-day gap primary; 3 and 14 days
descriptive) stand unchanged except for the mechanics below, which the original left open.

## Inputs (pinned)

- **Rosters, results, win BSP:** Betfair monthly ANZ thoroughbred files `ANZ_Thoroughbreds_2020_01` to `2023_12`,
  private `betfair-research` @ `8fc8d0097233b68989c785fd4980168f62d6e457`. Only these 48 files are read. Every row is
  checked to be dated 2020–2023. AU states only.
- **Stewards reports:** private `factor-research` @ `f8752db3e85bb377a875d2ac9c9e5138efa48a2f`, `stewards/` (QLD,
  2020–23; backfill reconciled on #260 and merged in #926).
- **Prior-start margin and grade:** Form Ledger history @ `389217b56d`, joined by date, track, race and saddlecloth.

## Mechanics fixed now

1. **Meeting crosswalk (metadata only, no outcomes):** a stewards report (date, RQ code) maps to the unique Betfair AU
   meeting on that date whose runner names cover at least 60% of the report's named horses. The runner-up meeting must
   cover under half as many. Otherwise the report is unlinked and excluded.
2. **Prior start:** the Betfair runner in that meeting and race whose normalised name matches exactly one stewards row
   (incident arm), or no row in a race that is present in the report with at least one row (verified no-comment
   control). Any other comment, including incidental ones, is excluded from controls.
3. **Attribution:** only non-negated incidents count.
   - S1: held_up or checked_hampered_crowded with role `victim`.
   - S2: slow_or_awkward_begin, own action.
   - S3: wide_without_cover. The parser cannot assign a role to this phrase, and the phrase itself is the affirmative
     own-action description, so a non-negated mention qualifies.
   - Any S1-category incident with role `cause` or `unclear` excludes the runner from both arms.
   - S6: a vet finding classed `adverse` (routine and unclear are excluded).
4. **Immediate next start:** the horse's next Betfair AU start by normalised name after the prior date.
   - Excluded if two or more starts exist on that next date, or if none is observed by 31 Dec 2023.
   - The 2024+ period is never read, so late-2023 priors with no observed next start drop out rather than being followed.
5. **Target race:** one winner, valid win BSP above 1 for every starter, at least 2 starters.
   - p = normalised reciprocal BSP.
   - Unit stake; 7% charged on positive market-level net profit (locked). Gross is also reported as the owner's view.
   - Bookmaker SP is unverified, so the owner's bookmaker-SP view is NEEDS DATA, not substituted.
6. **S4:** prior ledger finish_margin 0–3 lengths, or Betfair PLACE_RESULT = WINNER.
   **S5:** comparable ladders only: BM n, Class n, or Listed < G3 < G2 < G1; next grade ≤ prior grade.
   **S7:** next BSP 10–30.
7. **Same-report pairing:** within each target-year split and arm, keep only source reports that contribute both a
   flagged and a control next starter after all restrictions.
8. **Log-loss gain:** fit one multiplier m ∈ {0.80, 0.81 … 1.30} on development flagged races (ties nearest 1). On
   validation, gain = BSP log loss − model log loss on flagged races, with a paired day bootstrap.
9. **Place markets:** descriptive only, not computed in this run.

Decision rules, minimum samples, Bonferroni family (99.285714%), bootstrap (5,000, seed 20261217), dev 2020–22 and
one-time 2023 validation are exactly as originally locked. Aggregates only. No live changes.
