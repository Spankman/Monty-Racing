# PRICE-01 — Price intelligence pre-registration

**Registered:** 7 December 2026, before any post-registration data is analysed. Claude, #562; owner-approved reset (#559 comment 7455864929).
**Consolidates:** IDEA-003 (closing-line value), IDEA-009 (price robustness), IDEA-011 (independent consensus), IDEA-012 (timing by band). The cards remain as history; this file is the single test.
**Question:** do the best available price and the timing of the bet create measurable value *on market-level selections*? This is kept strictly separate from predictive edge (Work/Cody).
**Prior evidence is exploratory only** (tape of 4–5 Dec, audit of 4–6 Dec). Those dates are excluded from the confirmatory sample.

## 1. Data (no new collectors)
- **Price tape:** next-to-go, AU horse races, 20 races per read, every 15 minutes for 6 hours a day (`operations/price_tape.py`, budget ≤48 credits/day, already approved). Stored encrypted; decrypted only inside GitHub Actions with the owner's recovery secrets. Only derived numbers are published.
- **Operational quote summaries** (`operations/quote_archive.py`): a supplementary source of decision-time quotes.
- **Outcomes (secondary metric only):** the existing PuntersEdge results collector under its 4 Dec approval, ≤20 credits a week. If that isn't available, ROI is not reported and the test runs on CLV alone.
- **Sample window:** 8 Dec 2026 → stop date (§6). AU only.

## 2. Definitions (fixed now)
- **Fresh quote:** a book's win price with an observation age of 300 s or less (the existing 5-minute gate).
- **Independent families:** mirrored feeds count once (`ladbrokes_au` = `neds` = entain; the list is kept in `quote_archive.MIRROR_FAMILIES`).
- **Consensus fair probability (IDEA-011):**
  - For each family with a complete, fresh field, remove its margin by proportional normalisation.
  - Average the families' probabilities and renormalise across the field.
  - When evaluating a quote, exclude that book's own family.
  - Require at least 3 independent families, otherwise exclude the race.
- **Decision read D:** the first tape read with 20–60 minutes to the advertised start.
- **Close read C:** the last tape read with 0–15 minutes to the advertised start, made before any closure or in-play status.
- **Market top pick (MTP):** the runner with the highest consensus probability at D. Ties exclude the race.
- **Roughie set (R10):** every runner whose consensus fair price at D is $10 or more. Analysed as its own family, never mixed with MTP.
- **Best quote:** the highest fresh price among the named books at D. The book names are fixed at D as those quoting; no book is added after it is seen.

## 3. Exclusions (applied before outcomes are looked at)
A race is excluded if any of the following holds:
- it has no valid D or C;
- it has fewer than 3 independent families at D or at C;
- a runner is scratched between D and C (deductions would distort prices);
- it is a duplicate or shadow listing that can't be merged by the adapter's identity rule;
- its race identity is ambiguous;
- it is abandoned.

Every exclusion is counted and reported, with its reason.

## 4. Hypotheses and metrics

| ID | Hypothesis | Primary metric |
|---|---|---|
| **H1 (primary)** | Backing MTP at the **best quote at D** beats the close. | CLV = best_quote_D × consensus_prob_C − 1 |
| H2 | Same as H1 for R10 runners at the best quote at D. | Same CLV definition |
| H3 (timing) | MTP shortens and R10 drifts between D and C (IDEA-012). | Paired log(price_C / price_D) for the same book |
| H4 (outliers) | Quotes >10% above the leave-one-out consensus at D are followed by consensus moving toward them by C. | Share moving toward them, plus the CLV of backing them |

Secondary measures, reported separately for each hypothesis and never merged with CLV:
1. **Hypothetical ROI** at the best quote D, level 1-unit stakes (only if outcomes are available).
2. **Executability:** the share of best quotes still offered at the same price or better by the same book at the next read. Also reported: CLV restricted to quotes that survived.
3. **Concentration:** the share of the best quotes that came from each book. Bookmaker limits are noted per book, not modelled.
4. **Uncertainty:** 95% bootstrap intervals clustered by race day, with Holm adjustment across H1–H4.

## 5. Success and failure (fixed now)
- **H1 supported:** mean CLV > 0 with a day-clustered 95% lower bound > 0, **and** executable CLV (survived quotes only) also > 0.
- **Futility at the interim (21 Dec):** if H1's mean CLV ≤ 0 and its 95% upper bound is below +1%, stop H1 and report it as null.
- **Value claim:** none, whatever the result, until executability and bookmaker concentration are reviewed. A positive result means a *price-shopping rule is worth a live trial*. It does not show that Monty predicts winners.

## 6. Sample and stopping
- **Minimum:** 300 eligible races for H1, or 4 weeks, whichever comes later.
- **Interim read:** 21 Dec (futility check only; no tuning).
- **Final decision:** 4 Jan 2027.
- **No changes** to the definitions, thresholds or exclusions after registration. If an amendment is unavoidable, it is dated, explained and applied only to data collected after the amendment.

## 7. Execution and cost
- Analysis code is committed and reviewed **before** its first run on post-registration data.
- It runs as a GitHub Actions job: decrypt, then compute, then publish aggregate numbers only.
- **Cost:** $0 beyond the approved tape budget (≤48 credits/day) and, optionally, ≤20 results credits a week. No new collector.
- **Reporting:** one report a week on #562/#559.

## 8. Known limitations
- **Coverage:** the tape covers about 6 hours a day (from 12:04 AEST) and the next 20 races per read, so night meetings and early races are under-sampled.
- **Close proxy:** C is the last 15-minute read, not the official starting price, so it understates very late moves.
- **Collector reliability:** GitHub cron has been unreliable. Missed days are reported, not back-filled.

## Amendment 1 · 7 December 2026, 21:55 AEST (before any confirmatory data exists)
The first confirmatory tape read is due 8 Dec 12:04 AEST, so this amendment precedes all post-registration data. It
**adds secondary hypotheses only**. H1–H4, the definitions, the exclusions, the success and futility rules, and the
stopping rules are unchanged. H5–H6 never affect the H1 decision.

**Consolidates IDEA-014 (late scratchings) and IDEA-013 (same-day track condition changes).**

| ID | Hypothesis | Metric |
|---|---|---|
| H5 (IDEA-014) | After a scratching appears between two consecutive reads, some books lag in re-pricing the remaining runners. | The share of fresh quotes more than 10% above the leave-one-out consensus at the first read after the scratching, compared with the same share in read pairs without a scratching. Also the CLV of those quotes against the race's C read where one exists. |
| H6 (IDEA-013) | After a meeting's track condition changes, later races at that meeting re-price more between D and C, and lagging books offer more >10% outliers. | Mean absolute log drift of MTP (D→C) and the outlier share, for races starting after the change compared with races at the same meeting before the change. |

**Rules**
- H5 uses race read pairs directly. The H1 scratching exclusion still applies to H1–H4.
- H6 uses races whose meeting reports a `track_condition_changed_at` within the sample.
- Day-clustered intervals apply. These hypotheses are descriptive and exploratory, with no value claim.
