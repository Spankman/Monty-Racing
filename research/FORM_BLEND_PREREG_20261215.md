# Form-factor blends by segment — pre-registration (15 Dec 2026, revision 2)

**Owner, 15 Dec 2026 09:32–09:45:** form factors (distance, track condition, jockey, trainer and whatever else the
archive holds) should play a bigger, tested role in selections. Model blends of form factors, mainly for the Sweet
Spot ($4–$10) and roughie ($10+) ranges. Allow the blend to differ by where and when horses run (metro, provincial,
country, remote; track condition; carnival season; individual tracks). Rate short-priced favourites too, so weak ones
can be opposed. The expert-tips weight (10%) and $6–$7.99 band weight (5%) may change as this matures.

Revision 2 resolves Work's independent review ([#560 comment 7718220590](https://github.com/Spankman/Monty-Racing/issues/560#issuecomment-7718220590))
and fills the field manifest from the two probes (`research/form_schema_probe.py`, `research/form_completeness_probe.py`).
**No outcome has been opened.** This text is hashed on the owner's Y; later changes go only under Amendments.

## 1. Field manifest (from the probes; counts are thoroughbred races / non-scratched runners per year)

Krok results, one page per day, 2015-01-03 → 2026-11-29. **No page was truncated or had more pages** (has_more = 0,
truncated = 0 in every year).

| Year | TB races | Runners / race | Jockey | Trainer | Weight | Barrier | Finish pos | Distance | Going | Class |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2015 | 18,423 | 9.8 | 100% | 100% | 100% | 0% | 100% | 100% | 100% | 0% |
| 2016 | 7,815 | 3.0 | 0% | 0% | 0% | 0% | 100% | 0% | 0% | 0% |
| 2017 | 16,094 | 3.0 | 0% | 0% | 0% | 0% | 100% | 0% | 0% | 29% |
| 2018 | 21,097 | 4.9 | 52% | 53% | 37% | 45% | 92% | 0% | 0% | 73% |
| 2019 | 21,525 | 4.8 | 51% | 52% | 37% | 45% | 92% | 0% | 0% | 72% |
| 2020 | 19,666 | 9.8 | 82% | 83% | 74% | 26% | 48% | 0% | 0% | 76% |
| 2021 | 20,138 | 9.4 | 80% | 80% | 73% | 26% | 48% | 0% | 0% | 75% |
| 2022 | 22,457 | 9.8 | 81% | 84% | 72% | 53% | 66% | 0% | 0% | 70% |
| 2023 | 23,571 | 10.3 | 83% | 88% | 71% | 75% | 79% | 17% | 0% | 70% |
| 2024 | 21,601 | 9.2 | 83% | 83% | 74% | 3% | 84% | 87% | 57% | 9% |
| 2025 | 22,261 | 9.6 | 74% | 74% | 69% | 28% | 79% | 84% | 54% | 7% |
| 2026* | 47,318 | 8.2 | 59% | 67% | 69% | 85% | 83% | 86% | 45% | 33% |

\*2026 includes days still being collected and appears to include more non-AU/NZ racing; filtered in §2.

Betfair ANZ thoroughbred monthly files, 2020 →: track, state, race no., distance, TAB number, win/place result for
every runner, BSP, traded prices, **best available back/lay at the scheduled off**, market % at the scheduled off.
Krok field form (last 10 runs) exists for ≈10 recent days only and is not used for fitting.

**Consequences, fixed now:**
- **2016–2017 hold only placegetters, and 2018–2019 about half of each field.** They cannot build unbiased horse
  histories and are **excluded**. 2015 is complete but separated from 2020 by that gap; it is used only for jockey
  and trainer long-run priors, with a flag (§3).
- **Going (track condition) is absent 2016–2023**, so the track-condition factor and condition-segment blends have
  **no fitting data before the holdout**. They are *late-only*: fitted and validated prospectively (§4), never claimed
  from the holdout.
- **Distance** comes from Betfair (2020 →, all races), not Krok.
- **Barrier** is ≤53% filled before 2023 and 3–28% in 2024–2025. It is *late-only* as well.
- **Finish position** is ~48% filled in 2020–2021 (unplaced runners missing). Form factors that need the full
  finishing order (average finish, beaten margin) use **margin** where present, otherwise win/place/unplaced from
  Betfair's results, which cover every runner.
- **Class, age, gear, sectionals and in-running positions** are too sparse or absent: not used.

## 2. Decision time and admissible information (Work point 1)
- **Decision horizon H1 (primary): the morning slip.** Prices = Betfair *best available back at the scheduled
  off*, de-margined. This is the only point-in-time price the files carry. It is later than 08:10, so it is labelled
  **"scheduled-off horizon"**: an upper bound on what the morning slip could know. BSP and traded prices are a
  sensitivity check only.
- Brisbane-time local race date. A race is admitted only if: complete Betfair field with prices for every
  non-scratched runner; market % at the scheduled off between 100% and 125%; a Krok race matched on date + venue +
  race number with ≥80% of Betfair runners matched on TAB number + normalised name; AU or NZ.
- **Declared on race day and known before the jump:** jockey, weight carried, distance, venue, race number, field
  size, and TAB number. These are used as declared in that race's own row.
- **Histories:** every horse, jockey and trainer statistic is built only from races on **earlier local dates**,
  replayed day by day in date order. Settled earlier days update histories; nothing is refitted during replay.
  Lifetime or "last-10" summaries supplied by providers are **not** used, because they cannot be shown to be as-of.
- **Entity joins:** horse = normalised name + country, with a collision guard. A name appearing in two races on the
  same date is set to missing for that date. Jockey and trainer are matched by normalised name.
- Unverifiable values are missing, never imputed from outcomes. Missing gets its own indicator and a zero
  contribution.

## 3. Split and replay (Work point 2)
- **History-only burn-in:** 2020-01-01 → 2020-12-31 (plus 2015 for jockey and trainer priors only, flagged).
- **Development (fitting):** 2021-01-01 → 2023-12-31, as three chronological folds (2021, 2022, 2023) for choosing
  penalties: fit on earlier folds, validate on the next. All preprocessing, penalties, cutoffs and thresholds are
  frozen from development and recorded with SHA-256 before the holdout is opened.
- **Holdout:** 2024-01-01 → 2026-10-31 inclusive, opened **once**, after the owner's Y and the frozen-settings hash.
- **Excluded from fitting and scoring:** 2026-11-01 → 2026-12-15. Used only as history for the prospective run.
- **Prospective:** from 2026-12-16, scored nightly. It is the only validation for late-only factors (going, barrier,
  expert tips): those are fitted on the first 90 prospective days, then judged on the next untouched 90 days.
- **Previous exposure:** Plan C (#751) and the Sweet Spot price-band studies (#727, #746) used 2020–2026 Betfair
  outcomes in aggregate. No form coefficient here was tuned on them. That exposure is recorded, not hidden.

## 4. Factors
Distance suitability (±10% of today's distance), track (this course), jockey (365-day win rate), trainer (365-day),
jockey × trainer (2-year), days since last run (first-up, second-up, third-up), recent form (last-3 win/place/unplaced,
margin where present), weight carried relative to the field, class move (where class is present). Each rate is
shrunk toward the population rate by an empirical-Bayes prior fitted on burn-in. *Late-only:* going record, barrier
(relative to field), expert-tip share, $6–$7.99 band.

## 5. Model and pooling (Work point 3)
Conditional logit per race: log-odds = log(de-margined market probability) + Σₖ βₖ·xₖ. Race-constant terms cancel.
Slopes vary by segment: βₖ(s) = βₖ(global) + δₖ(tier) + δₖ(track). Each δ is ridge-penalised toward its parent,
with the penalty chosen on the development folds. The tier is fixed now, from a written venue list
(`research/form_blend_venues.json`, committed with this file before lock): metro, provincial, country, remote.
**Carnival** windows are fixed dates per state (Sydney autumn and spring, Melbourne spring, Brisbane winter,
Adelaide autumn, Perth summer) in that file. Carnival is a slope modifier crossed with tier, not nested in track.
A **track** gets its own δ only with ≥1,000 *eligible development races* (admitted under §2). Otherwise it falls
back to its tier and keeps every parent adjustment. No going × season × track cell is fitted. Condition segments
are late-only (§3).

## 6. What is scored (Work point 5)
- **Common race set, fixed before ranking:** all races admitted under §2. Every model (market, V6 where present,
  each blend and segment) is scored on exactly this set, so no selector chooses its own races.
- **Sweet Spot selector:** the highest-rated runner priced $4.00–$10.00 at the scheduled off (one per race, none if
  none). **Roughie selector:** the highest-rated runner priced >$10.00 (so the $10.00 boundary belongs to Sweet
  Spot). If both pick the same race, both are scored separately. No same-race exclusion in research scoring; the
  live slip keeps its own precedence rules.
- **Primary metric:** race-level log loss of the full field (the actual winner, wherever it is priced). Gain =
  market loss − candidate loss, paired by race.
- **Selected-runner check (required):** for each selector, calibration of the selected runners' blended probability
  versus their market probability on the *same runners*. This stops a "better" full-field loss coming only from
  rating favourites better.
- **Secondary (reported, not decisive):** top-pick strike rate, $1 level-stakes net return at the scheduled-off back
  price less 5% commission, turnover, ROI, longest losing run, maximum drawdown, races, days.
- Intervals: 95% paired bootstrap, resampling **race days**, 5,000 replicates, seed 20261215.

## 7. False favourites (owner 09:45; Work point 4)
- **Eligible:** races whose single market favourite is priced strictly under $3.00 at the scheduled off. Races with
  co-favourites (equal shortest price) are excluded from this test.
- **Weak** = gap (blend probability − market probability for the favourite) is **strictly negative and in the bottom
  quartile** of the out-of-fold development gaps. The cutoff is frozen. Everything else is **unflagged**, not "strong".
- **Q1 (is the gap real):** in flagged holdout races, the upper 95% bound of mean(win − market probability) for the
  favourite must be below zero.
- **Q2 (do our picks benefit):** primary endpoint per band = paired difference in selected-runner log loss gain,
  flagged vs unflagged races, stratified by favourite price (2 bins), field size (≤9, ≥10) and pick odds band.
- **Q3 (skip policy):** compare keep-all versus skip-unflagged-short-favourite races on identical days. Skipped stakes
  earn zero. Report turnover, net profit and ROI separately.
- A slip **flag** needs Q1 and Q2. A **skip policy** needs Q1, Q2 and Q3 with positive net profit.

## 8. Decision rule and multiplicity
- **Confirmatory family:** (a) the global blend, (b) each of the 4 tiers, (c) each eligible track, (d) Q1–Q3.
  Holm correction across the family at α = 0.05.
- A blend or segment is recommended only if, on holdout and on the common race set: its lower bound of gain versus
  market > 0; for a child segment, its lower bound of gain versus its parent > 0 on the same races; and its
  selected-runner check passes. Minimums: ≥2,000 races and ≥200 race days (tier), ≥500 races (track).
- **Factor claims** need a drop-one comparison: the gain from removing factor k, paired, lower bound > 0.
- Sparse or inconclusive cells → **insufficient evidence**, reported as such, nothing promoted.
- Better log loss alone is not a betting edge. Any staking or weighting change needs the separate net-return
  evidence above **and the owner's approval**. The owner decides what goes live and at what weight.

## 9. Cost and scope
Zero provider calls and zero spend; already-archived data only. Research only; live selections unchanged until the
owner approves a specific change.

## Lock
Owner Y, 15 Dec 2026 10:33 Brisbane. Locked text (this file before this section was added) SHA-256
`1933a7e47a0f9d8d919ea38f991b4786ad8bb19eec525e7aafdb07b5876fa199`; venue file `research/form_blend_venues.json` SHA-256 `eaf02631ac3a19bf2eb35044774e8228e8cff496cdb6fe4385eeeb51cf02d831`. No outcome opened before lock.

## Amendments
**1 (15 Dec 2026 13:10, before the holdout was opened).** Development fits showed Krok fills jockey and weight more
often for placegetters, so whether they are missing *in the current race* tracks the result (weight-missing
coefficient −3.05). Fitting and scoring now admit only races where every runner has both, and the jockey-missing and
weight-missing indicators are removed. Rows built by dataset run 49438779018 are unchanged; the filter is in
`research/form_blend_fit.py`. Development penalty grid widened to 1e3–1e6 (tier) and 1e4–1e6 (track) after the first
choice sat on the grid edge.

**Development result after Amendment 1 (fit run 49451992757):** full-field log-loss gain vs market 2022 −0.0012
(95% CI −0.0020 to −0.0004), 2023 +0.0028 (+0.0016 to +0.0038). Sweet Spot picks lose about 5c and roughies 7–8c per
$1 after 5% commission at the scheduled-off price. Frozen settings `research/form_blend_frozen.json`.
