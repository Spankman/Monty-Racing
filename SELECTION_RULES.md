# Monty selection and presentation rules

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


## Deployed daily best-bet / ruffy exclusion — 2 December 2026

Owner [decision7330521178](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7330521178) and chat clarification are implemented in [PR384](https://github.com/Spankman/Monty-Racing/pull/384), deployed main `967f20150a7382301a8656f216d9080ebc4febfd`. Final tested head `f87170c06d2cd5521abd5bf36c9a6c3011e4db02` passed operational/offline CI; actual merged main (including concurrent PNG-delivery changes) passed299offline operational tests,55originalV6hashes unchanged. No provider calls/purchases/retraining.

[Authoritative permanent selection rule](https://github.com/Spankman/Monty-Racing/blob/967f20150a7382301a8656f216d9080ebc4febfd/SELECTION_RULES.md#daily-best-roughies--owner-directive): finalise daily best bets first, including provisional/exotic races; exclude those country/meeting/race IDs before standalone daily ruffy audit/ranking/filling. $10floor,one per race,all data/freshness gates remain hard; fewer than3is valid. Keep additional standard qualifiers and existing genuine-score progressive fill. A longshot may remain an exotic leg alongside the best bet, but is not a separate best ruffy of the day. V6combined source,V7research-only. Raw research scores/rankings,history and single-race behaviour unchanged.

[Offline archive evidence/report](https://github.com/Spankman/Monty-Racing/blob/967f20150a7382301a8656f216d9080ebc4febfd/operations/recovery/DAILY_RACE_EXCLUSION_20261202.md):27NovV6/V7each replace1overlap while retaining3;30Novsingle-race archive yields0ruffies;25Novanomalous fixture staysblocked. New receipt policy best_bet_race_precedence.v1 binds matching best-bet/ruffy cohorts; performance guard rejects overlapping new-policy entries without rewriting historical receipts. Tests cover all dailyviews,combined/private tracking,exotic and scope invariance. Issue260 remains coordination register; no duplicate model research. Existing provider/independent qualification limitations are outside this policy repair.
