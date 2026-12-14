# Monty selection and presentation rules

[Owner #748](https://github.com/Spankman/Monty-Racing/issues/748#issuecomment-7681852757) · Sweet Spot retains genuine V6 race leaders within $4–$10. Below the three-pick target, fill from the strongest original V6 runner within the same band in unprotected races, one runner per race, keeping rating ties. Protect actual published BEST BETS and selected or already-published roughie races. If best-bet publication evidence is unavailable, emit the standard tier only. Label and settle the lower-expectation tier separately. No odds relaxation.

## Default national publication · 13 December 2026

[Owner directive, 13 December 2026](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7660958989). Select the genuine frozen V6 top-rated runner in each eligible race at $4–$10 inclusive. Rank nationally by frozen win probability and retain whole groups tied at four decimals until at least three are selected, where available. Rank roughies on genuine Ruffy Score, require $10 or higher, at most one per race, and exclude Sweet Spot races. Keep all standard-qualified roughie races. Fill from eligible relaxed candidates only if fewer than three qualify, retaining cutoff ties. Keep original price times and confidence labels. Default daily and single-race selections are standalone WIN. Earlier rules below describe historical or explicitly requested outputs.

Ferg's instruction, confirmed 17 November 2026:

- Select as many or as few genuine opportunities as the evidence supports.
  A meeting may have several best bets or roughies, one, or none. The entire
  card may have no supported bets. There is no per-meeting minimum or maximum.
- Assess each horse against the other horses in its own race. Historical
  data teaches the characteristics of winners; it is not today's opposition.
- Review all available AU/NZ TAB meetings before presenting the day's supported
  opportunities. State any meetings or countries excluded from the actual run.
- Do not automatically promote the highest-ranked horse at every meeting, or
  the highest-ranked runner above an odds threshold, into a qualifying bet.
- A leading winning chance and a positive-value opportunity are different
  claims. A negative numerical edge alone does not mean the horse cannot be
  the strongest winning chance. State what the output actually establishes.
- Do not invent selection thresholds, confidence, scores, form, odds or model
  execution. Sparse-input research rankings are not validated betting selections.
- Missing features alone must not prevent a Monty run or provisional selections.
  Use the frozen model's saved imputation for unknown inputs; never invent them.
  Label incomplete-data outputs provisional and disclose material gaps. Do not
  require all 43 active features before executing or presenting provisional
  best-chance/roughie rankings. Continue seeking suitable data to improve them.
- Do not fill empty slots, force a roughie, or substitute expert picks while
  calling them Monty. If available evidence supports no selections, say so.
- State the racing date and quote capture time. Recheck scratchings and going
  when obtaining new data. A rerun of a saved snapshot is not a fresh-price run.
- Preserve earlier frozen records. Corrected or rerun selections are new
  records with their own timing; never rewrite the earlier baseline.

Default presentation: concise best-bet and roughie lists, including race,
saddlecloth, horse and captured fixed-win price. Group by meeting only when
useful; grouping must never determine how many selections are made.

## Daily best roughies · owner directive

Owner decision [2 December 2026, comment7330521178](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7330521178): finalise daily best bets first, including provisional selections and their win/quinella/boxed-trifecta/boxed-first-four races. Before auditing or ranking the daily roughie pool, exclude every selected best-bet race using country + meeting + race identity. Best bets always take precedence; identical race numbers at different meetings are distinct. Apply the same sequence per engine; the combined ticket retains V6 as its source and V7 remains research-only.

A $10+ runner may still be a leg in an exotic alongside the best bet. That does NOT make it a separate best roughie of the day. Preserve model-ranked exotic legs, original probabilities, full private research rankings and historical receipts.

In the remaining eligible races, require fixed-win odds of at least $10 and at most one daily roughie per race. Keep the highest-ranked standard qualifier per race and retain additional standard-qualified races. Where fewer than three qualify, progressively fill remaining places with the next highest genuine-score valid relaxed candidates; the next selected score defines the relaxed cutoff. Never relax the best-bet race exclusion, odds floor, freshness, field, named-book or other data-integrity gates. Return fewer than three if the remaining pool is insufficient. Rank the resulting list globally by unchanged score and expected-value tiebreaker, label relaxed entries lower confidence and keep all daily roughies standalone WIN assessments, separately from qualified wagers. New private receipt tracking uses best_bet_race_precedence.v1; never rewrite earlier frozen records to apply this policy retrospectively.

## Selective daily best-bet ticket · 1 December 2026

Keep every existing standard qualifying race, with at most one primary runner per race. If fewer than three qualify, use existing frozen win probabilities to rank valid provisional leaders globally and fill only the remaining positions. Standards and relaxed assessments remain separate from qualified wagers. Keep V6 as the sole combined best-bet source; V7 has its own research list. Apply the existing $4 price ladder and omit unselected races from private daily display. Keep the full private forecast for audit and preserve scoped commands and daily roughies. Private receipts track engine, tier, assessment type, original probabilities, prices and market favourite separately from actual wagers. No hypothetical ROI is presented as settlement. Dominance scoring and exotic value research remain independent, chronological research under #260; no weights enter production. White, black and gold HTML accepts only the supplied Monty-Vision-Official-Master.jpeg in operations/assets. The original master is committed byte-for-byte. SHA-256 `869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125`.
