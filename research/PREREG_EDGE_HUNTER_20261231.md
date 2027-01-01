# Pre-registration — Monty edge hunter (always-on background modelling)

Owner request, 31 Dec 2026: keep GitHub modelling in the background all the time — combinations of form
factors, weighting levels, tracks, metro/provincial/country, seasons and carnivals, race quality from Group 1
down to restricted class — flag edges, and the owner pulls them into V7 when he says "check".

## Data
- Form Ledger history at private commit `389217b56db527668fbbbbd184e04106c2db5475`, years 2021–2023 only
  (2020 is lag history). **2024 → 31 Oct 2026 stays sealed and is never read.**
- Baseline = market (Betfair proxy, temperature fitted on 2021) + live V7 Human Astra Candidate A (#929).
  Every edge must add to what V7 already does.

## Search space
- 18 lagged ledger factors (`research/human_astra_sweep_20261230.NAMES`).
- Cells: season (4), spring/autumn carnival (Flemington, Caulfield, Moonee Valley, Randwick, Rosehill),
  region (metro / provincial / country), class tier (group1, group2_3, listed, bm78plus, bm64_77, bm63_down,
  class_restricted, maiden, open_handicap, other), going, distance band (sprint ≤1100, short ≤1400, mile ≤1700,
  middle ≤2100, staying), field size (≤7, 8–11, 12+), Saturday / midweek, single track, and every two-way cross
  of different dimensions. A cell is eligible only with ≥400 races in 2021 and in 2022.
- Mixes per cell: every single factor and every pair at 6 levels, plus 10,000 random 3–4 factor mixes.
  Level grids alternate each pass: ±0.025/0.05/0.1 and ±0.0125/0.0375/0.075 per SD. Random mixes are reseeded
  per pass and cell, so each pass tries new combinations.
- Schedule: the whole catalogue every night, a new pass (new grid/seed) each night. Amendment 31 Dec, before any
  edge was seen: the first night took ~1 minute for 34 of 201 cells, so weekly slicing was wasting the runner.

## Test (fixed before any run)
- Best mix chosen on 2021 only. Tested on 2022: mean ΔLL per race with day-clustered z.
- **EDGE**: 2022 one-sided p < 0.05 / (cells in the catalogue), 2023 ΔLL < 0, and ≥6 of 2021's top-10 mixes also
  improve 2022.
- **WATCH**: 2022 p < 0.05 and 2023 ΔLL < 0. Shortlist only — not multiple-test safe.
- Board also shows all EDGE cells applied together on 2022/2023, and tip ROI (top / sweet / roughie) vs V7.

## Amendment, 2 January 2027 (owner approved; no EDGE or WATCH item existed when this was written)
- 2015 is never added to the nightly search. An EDGE item sits the one-off [2015 practice exam](PRACTICE_EXAM_2015.md) before
  anyone asks the owner to open the sealed years. The search space, years and test above are unchanged.

## Amendment 2, 2 January 2027: what every form guide shows (written before any result with these factors was seen)
No EDGE or WATCH item existed. Ledger pin moves to `8129dded4e7781d6ea0d8ee26f35a435376da71a`, the same rows with new columns (#952).
- **Eight factors join the 18:** weight up and weight down since the last start (kg); class up and class down (per 10 points of the
  fixed class scale); and the horse's own earlier record against the market at this track, within 100 m of this trip, and on wet
  ground; plus first time onto a wet track after a good or firm one.
- Every mix, grid, seed rule, year and pass mark above is unchanged. More factors mean more mixes per cell, but the best is still
  chosen on 2021 only, and the 2022 pass mark still tightens with the number of cells.
- **Track condition is Queensland only, without Eagle Farm**, and the rating comes from a report written after the meeting. Any
  "going" cell or wet-track factor is therefore a Queensland result, and needs a live check on the rating known before the race.
- Weight and class changes are known for about half of runners. The rest count as average, not as "no change".
- First, second and third-up were already in. Gear is not: there is no history for it.

## Honest limits
- Re-running the same 2021–23 history does not create new evidence. Later passes add new combinations, not
  new races; an edge found on pass 9 is weaker than one found on pass 1. Live races since 1 Nov 2026 are the only
  fresh test; a live check is the next stage before trusting any WATCH item.
- 2023 was already used in earlier studies, so it is a check, not a clean holdout.

## Going live
Nothing is applied automatically. On "check", Claude re-tests the EDGE list together, proposes a versioned V7
overlay with an off switch, and it goes live on the owner's OK (like #929, #937). Removal if live evidence
deteriorates.
