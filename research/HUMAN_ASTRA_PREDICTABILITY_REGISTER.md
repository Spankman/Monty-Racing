# Human Astra Predictability Register

Permanent register under the owner's Human Astra Predictability Programme (Peter Ferguson, 30 Dec 2026). Maintained by Claude.
Public file: summaries and aggregates only. Licensed and runner-level detail stays in the private archive.

**Rules:**
- Development 2020–22. 2023 is already exposed: it is confirmation, not fresh validation.
- 2024 to 31 Oct 2026 is SEALED. Live holdout runs from 1 Nov 2026.
- Missing inputs stay neutral. A$0.
- A hypothesis marked NO_GO is not retested without materially new evidence or method.

## 1. Factor inventory and V7 status (30 Dec 2026)

| Factor family | Historical source (2020–23) | Live source | In V7 now | Weight / form | Status |
|---|---|---|---|---|---|
| Market price | Betfair scheduled-off back proxy; BSP for settlement only | PuntersEdge odds | Base | — | Baseline |
| **Candidate A: class rise + relative barrier + relative weight** | Ledger `class_change`, `barrier`, `weight_kg` | PE benchmark_class_change, barrier, weight | **Yes (#929, live 30 Dec 11am)** | +0.124 class rise; +0.078 per barrier_rel; +0.0117 per kg vs field mean; supplants native barrier/class/weight families; ±15% cap | **GO** (Stage 2): 2022 −0.00103 (−0.00147, −0.00060); 2023 −0.00076 |
| Favourite–longshot correction | Normalised SP | PE odds | Yes (PI) | +0.1342 | Experimental, evidence +0.0089 nats/race |
| Days since last run | Ledger `days_since_last` | PE form cache | Yes (native `days_since_run_log`) | Frozen V7 term + portable overlay | Live, CIs include 0 |
| Recent wins (last 3) | Ledger `last5_positions` | PE form cache | Yes (native `last3_win_rate`) | Frozen V7 term + portable overlay | Live; pooled accuracy negative |
| Prep stage (1st/2nd/3rd-up) | Ledger `prep_stage` | PE form cache | Yes (#920, live 28 Dec) | +0.0064 second-up, −0.0055 third-up, −0.0016 first-up (log) | Owner go-live; pass 2 NO_GO on log loss |
| Distance change | Ledger `distance_change_m` | PE form cache | Yes (#920) | +0.0163 down ≥200 m, −0.0041 up ≥200 m | Owner go-live; pass 2 NO_GO |
| Class (benchmark) change | Ledger `class_change` (explicit BM only) | PE/RQ | No | 0 | Weakest; off |
| Beaten favourite stepping up ≥200 m | QLD study | PE/RQ history | Yes (PI) | +0.0971 | 1.15× (CI includes 1) |
| Distance 1200–1599 m (roughies) | Exchange and RQ studies | Race distance | Yes (PI) | +0.0272 | Exploratory |
| Track/distance win residuals (negative factors) | 2,187 matrix ablation | Native V7 terms | Yes (selection overlay: track zeroed, distance zeroed for roughies) | Counterfactual zero | Transfer hypothesis |
| Drifter | Scheduled-off price path | PE price tape | Configured | −0.0834 | Needs comparable clocked quotes; rarely fires |
| Exchange discount vs bookmaker | Exchange vs book | Betfair + PE | Disabled | 0 | Needs verified live pair |
| Expert tips | Retained feeds since Dec 2026 | Tip capture | Yes (10% blend) | Owner policy | Monitor only; −20.9% pooled on matched tips |
| Roughie open-race factor | V7 roughie score | PE odds | Yes (#875) | Open-race weighting | Live |
| $6–7.99 nudge | Selection policy | — | Yes (5%) | Owner policy | Selection rule, not a probability term |
| Form filter (top-4 in last 5, prep exemptions) | Ledger form | PE form cache | Selection gate (#898/#904) | Gate | Kept; pass 2 found no evidence against |
| Barrier, weight, apprentice claim | Ledger `barrier`, `weight_kg`, `claim_kg` | PE fields | Native V6/V7 terms | Frozen | Not re-tested in ledger yet |
| Jockey / trainer | Ledger names | PE fields | Native V6/V7 terms | Frozen | Jockey helped roughies in 536/729 matrix backgrounds |
| Wet-track form | Krok going 2015 only | PE prior going, today's rating | V6 `going_win_residual` (low weight) | Frozen | DATA BLOCKED historically; prospective via ledger |
| Speed map / pace / settling | QLD sectionals to 2023 (partial) | None verified | No | 0 | BLOCKED: no verified positional schema or coverage |
| Stewards excuses | QLD reports 2020–23 (2,389; 1,686 linked) | RQ reports (no live collector yet) | No | 0 | Study 7 run 30 Dec: all seven arms NEEDS DATA; S3 wide-without-cover strongest |
| Gear, gelding, pedigree | Stewards mentions only; no pedigree source | — | No | 0 | Data gap |
| Market-adjusted Form Momentum (MAR) | Ledger prior starts + prior scheduled-off market | PE form cache positions; prior prices to verify | No | 0 | **NO_GO 30 Dec** (Stage 1) |

## 2. Tested hypotheses and verdicts

| Test | Data / design | Result | Verdict |
|---|---|---|---|
| Form Ledger pass 1: raw position/margin level and trend | 760k rows, 2020–22 dev, 2023 | No LL/Brier gain beyond price+level | NO_GO (4/4) |
| Form Ledger pass 2: prep stage, distance ±200 m, BM class change | Same, categorical L2 | No 2023 LL gain | NO_GO (owner put prep/distance live anyway) |
| Preparation own-stage record (first/second/third-up form, trainer first-up) | 18,450 fit / 3,324 validation races | Worse than market on LL/Brier | NO_GO |
| Astra 1 original Form Momentum (rank percentile level + recent change) | Prereg 18 Dec | No eligible complete fields | BLOCKED (superseded by MAR) |
| Astra 2 Race Predictability | Prereg 18 Dec; ledger proxy | Favourite/top-3 event loss worsened | NO_GO |
| Astra 3 Favourite Failure (wide favourite, jockey upgrade) | 3,938 and 22,795 bets | A/E 1.015, ROI −5.6% / −4.6% | KILL standalone |
| Hidden form (traded short in running and lost) | 8,452 | −8% | KILL |
| Trainer intent | Study 3 | Nothing passes | KILL |
| W2 odds/category/size/class/going/distance strata | Frozen pass 2 | Recorded; no tuning | MONITOR |
| 2,187 factor matrix (7 groups × 3 levels) | 37,956 dev races | 1,686 pooled-positive cells, 146 both years, none with positive pooled ROI | Exploratory; portable factors live |
| Negative factor ablation (track win/place, distance groups) | 729 backgrounds | Track group harmed LL in all 729 | Selection overlay live |
| Expert tipsters | 353/792 matched tips | 106 wins vs 129 expected, −20.9% | MONITOR |
| Wet-track model | Source gate | Zero certified pre-off ratings 2016–23 | DATA BLOCKED |
| Speed map / pace conflict | QLD sectionals, Krok in-running | No verified positions or coverage | BLOCKED |
| **Study 7 stewards excuses (30 Dec, prereg 17 Dec + Amendments 1–2, true BSP)** | 20,746 incident / 42,794 control next starts; dev 2020–22, val 2023 | S1 checked/held up 1.01; S2 slow away dev 1.06 → val 1.015; **S3 wide no cover dev 1.09 → val 1.32 (Bonf 0.92–1.75), net ROI +31% on 385, holds at 3/14-day gaps**; S5 excuse + same/lower grade 1.09 → 1.11; S6 vet 0.83 (188 bets, under minimum); S7 matches its control (price band, not excuse) | **NEEDS DATA** (none KEEP/KILL). S3, then S5, are prospective candidates |
| **Stage 2 sweep (30 Dec): 18 factors × 7 levels, 37,712 mixes, tips replay, 29 condition cells** | 2021 select → 2022 → 2023 | Candidate A GO; luck check 26/50; condition GOs: autumn, provincial/country, winter country (all weight/class-led); wet tracks untestable (no ratings 2020–23) | **GO → live #929** |
| **Stage 3 (30 Dec): 8 season×venue cells on top of Candidate A** | Same | No cell holds in 2022 once A is in (best: autumn country −0.00013, CI to +0.0016); metro cells <1,000 races | **NO_GO** — condition edges were A's signal |
| **MAR Stage 1 (30 Dec): won-vs-market and finish-vs-market-rank residuals, trend, improved-losing, faded favourite** | ~17k races per fold, 2021↔2022, 2023 exposed | ΔLL +0.00012 / +0.00006 / +0.00026; 6 interactions and all categories null; best cell field 12+ −0.00029±0.00020 | **NO_GO** — do not retest |

## 3. Running and next (ranked)

1. **Live scoring of #929:** the Monday report (#934) scores V7 with vs without Human Astra on every disagreement race.
2. **Study 7 prospective:** S3 (raced wide without cover last start) and S5 need live stewards reports to accumulate a
   fresh sample. Requires a daily RQ collector and a pre-registered live test. No V7 weight under the locked rule.
3. **Joint regularised model** of the live-available factors (barrier, weight/claim, jockey/trainer form, MAR if positive),
   staged: singles, then pre-specified pairs and triples, then an L1/L2 joint model. Category-specific weights only where
   each cell has enough races and survives both folds.
4. **Wet track, prospective:** accumulate the PE form cache going history through the live ledger from Dec 2026 and test on
   the live holdout. No historical retest without new data.
5. **#920 prospective check:** score V7 with and without the prep/distance factors on the races where they disagree
   (Cody's weekly tracker logs both).

## 4. Outstanding data requirements

- Prior-start market prices in the live PE form cache, needed to make MAR live.
- A verified positional or settling schema (speed maps): none admissible yet.
- Certified pre-off track ratings for 2016–23: none.
- Pedigree and gear sources: none licensed.
- Bookmaker SP history: Krok `starting_price` semantics unverified. BSP is settlement only.

## 5. Change log

- 30 Dec 2026: Register created (Claude). MAR Stage 0/1 pre-registered (5dca2a7), run 52643656799: NO_GO.
- 30 Dec 2026: Stage 2 sweep pre-registered with owner's racing-condition cells. Candidate A GO → live in V7 (#929).
- 30 Dec 2026: Study 7 (run 52718563146): all arms NEEDS DATA; S3 strongest (val A/E 1.32).
- 30 Dec 2026: Stage 3 condition weights on top of A: NO_GO (run 52708707653). Weekly with/without scoring of #929 added (#934).
