# Form-factor blends by segment — pre-registration (15 Dec 2026)

**Owner, 15 Dec 2026 09:32–09:37:** form factors (distance, track condition, jockey, trainer and whatever else the
archive holds) should play a bigger, tested role in selections. Rather than blindly following the market, model
blends of form factors, mainly for the Sweet Spot ($4–$10) and roughie ($10+) ranges, and allow the blend to differ
by where and when horses run (metro/provincial/country/remote, track condition, carnival season, individual tracks).
The expert-tips weight (10%) and the $6–$7.99 band weight (5%) may change as this modelling matures.

This file is written and hashed **before any outcome is opened**. Changes after locking go in a dated amendment
section; they never rewrite the locked text.

## Question
Within each target price range, does adding point-in-time form factors to the market improve the probability of
picking winners on races the model has not seen? Is the best blend different by segment?

## Data (private archive; decrypted only inside GitHub Actions; aggregates only are published)
- Krok race results and meetings, daily, Jan 2015 → present; field form (last 10 runs) for recent races.
- Betfair ANZ thoroughbred monthly files, 2020 → present: market baseline and results.
- PuntersEdge form-builder features (Jun 2025 →), FormFav name stats, expert tips (from 14 Dec 2026, prospective only).
- **Fields:** to be completed from the schema probe (`research/form_schema_probe.py`) before locking. Only fields
  the probe confirms are used; anything missing is recorded as unavailable, never imputed from outcomes.

## Point-in-time rule
Every factor for a race uses only races that finished before that race's date. No same-day or later information,
no results-derived fields of the race itself, no tuning on holdout outcomes.

## Factors (each only if the probe confirms the inputs)
1. Distance suitability: horse's win/place rate within ±10% of today's distance (shrunk to the horse's overall rate).
2. Track condition: win/place rate on today's going band (firm/good, soft, heavy).
3. Track: record at today's course.
4. Jockey: trailing 365-day win rate (shrunk to the population rate).
5. Trainer: trailing 365-day win rate (shrunk).
6. Jockey × trainer combination: trailing 2-year win rate (shrunk).
7. Class move: today's class vs the horse's last start (up / same / down), where class is recorded.
8. Spell: days since last run; first-up / second-up / third-up.
9. Barrier, relative to field size.
10. Weight carried, relative to the field.
11. Recent form: last-3 average finishing position (or margin, where recorded).
12. Gear changes, where recorded.

## Model
Conditional logit per race: log-odds = log(market probability) + Σ βₖ · factorₖ. Market probability = de-margined
Betfair price at the latest pre-race snapshot available in the file (BSP only as a sensitivity check, labelled).
β is fitted on development races only, with ridge shrinkage.

**Segments** (owner: the blend need not be one size fits all), with partial pooling so small segments borrow from
their parent: global → tier (metro / provincial / country / remote, from a fixed venue list written before fitting)
→ track condition band → season (major carnival windows vs other) → individual track (only tracks with ≥1,000
development races get their own adjustment; others use their tier).

## Split
- Development: races up to 31 Dec 2023.
- Holdout: 1 Jan 2024 → 31 Oct 2026, opened **once** for the locked blends.
- Prospective: from 16 Dec 2026, scored nightly beside live selections.
(Factors whose inputs only exist from 2025–2026 are evaluated on the prospective window only.)

## What is scored, per segment and overall
- Sweet Spot range: the race's top-rated runner when it is priced $4–$10. Roughie range: the best $10+ runner per race.
- Primary: race-level log loss vs market alone (difference with 95% day-clustered bootstrap interval).
- Secondary: top-pick strike rate, $1 level-stake return at the market price less 5% commission, calibration,
  longest losing run, drawdown, number of races. V6 is the comparison where its predictions exist.

## False favourites (owner 15 Dec 09:45)
Owner: "have a look at those short-price market favourites, some of them may not be genuine favourites. Always rate
them as well and we can go up against the weak ones."
- Every race's market favourite priced under $3.00 is rated by the locked blend (same factors, same segments).
- **Weak favourite** = the blend's win probability for the favourite is below the market's by a margin fixed on
  development data (chosen once, on development only, from the quartiles of the blend-minus-market gap).
- Questions, each with the same holdout and interval rules:
  1. Do weak favourites win less often than their price implies (is the gap real)?
  2. In races with a weak favourite, do the Sweet Spot and roughie picks win more often, or return more, than in
     races with a genuine favourite?
  3. Does skipping Sweet Spot/roughie picks in races with a genuine short favourite improve the overall return?
- If (1) and (2) hold on holdout, the owner may choose to mark races on the slip as "weak fav — go against" or
  "strong fav — caution", and to weight selections toward weak-favourite races.

## Decision rule
A factor or segment blend is recommended for live use only if, on holdout, its log-loss improvement over the
market in the target range has a 95% interval entirely above zero, and the segment blend beats its parent blend.
Otherwise it is reported as no evidence and stays out. The owner decides what goes live and at what weight.

## Cost
Zero provider calls and zero spend; uses already-archived data. Research only; no change to live selections.

## Amendments
(none)
