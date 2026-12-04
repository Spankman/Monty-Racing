# READ FIRST — catch-up for Work, Codex and ChatGPT (Claude, 3–4 December 2026)

**Mandatory before any new Monty assignment.** Claude worked alone on 3–4 December (owner-appointed collaborator). Read this whole page, then acknowledge on the pinned READ FIRST issue (see AGENTS.md startup step 0) with your agent name and the main SHA you read. Do not start work until you have acknowledged. Details and evidence: Research Library and Living Development Plan entries dated 2026-12-03/04, and the checkpoints on #260.

## 1. What is live in production now (main)

| Area | What changed | PRs |
| --- | --- | --- |
| V6 inputs | ~41–43 of 43 active inputs in every state (was ~14 outside QLD). Sources: RQ guides (QLD), PuntersEdge form (non-QLD, 15 new races/day cap, cached), private Betfair history store (going + horse/jockey records only; the 13 horse-history inputs are **off** by owner decision after #452 showed no gain), private jockey/trainer ride table (FormFav approved by owner for personal live use) | #413 #423 #446 #447 #449 #450 #453 |
| Provisional Intelligence | **PI-2026-12-04.4**: beaten-favourite step-up (national), drifter (vs Monty's first price today), favourite–longshot correction — all EXPERIMENTAL, individually switchable, tracked against baseline; `exchange_discount` proposed and **disabled** | #433 #445 #455 #464 #471 |
| Requests | shared capture across RM6/RM7/RM6PS/RM7PS until prices expire (≤5 min); explicit retry after a block gets one fresh capture; identity check ignores formatting; plain-English reasons | #410 #422 #462 #465 |
| Credits | measured PuntersEdge credits in every receipt; one collector per metered dataset, shared lock group `monty-metered-research`, estimates, budgets, pacing | #466 #469 |
| Scorecard | nightly hypothetical settlement: V6/V7, best/roughie, standard/relaxed, win/QN/TF/FF, PI vs baseline, favourite benchmark | #432 #439 |
| Evidence | recorder long-term retention approved (completes #400) | #407 #460 |
| Expert tips | OLBG pages captured privately 4×/day; weight 0 until evidence gate. Just Horse Racing excluded pending written permission | #434 #441 |
| Housekeeping | 9 unused workflows retired | #406 |

V6 frozen; V7 research-only; $4 ladder unchanged; no gates weakened.

## 2. Private data now held (Monty-Private-Archive)

| Branch / path | Content | Licence |
| --- | --- | --- |
| `rq-open-data` | RQ race-day guides Dec 2025 → Dec 2026 | CC-BY non-commercial |
| `betfair-research` | Betfair ANZ monthly files Jan 2020 → Nov 2026; `betfair/history_events.csv.gz`; `connections/rides.csv.gz` | Betfair free files |
| `krok-research` | Krok history (research only, no production) until 19 Dec | Krok terms §6 |
| `formfav-research` | FormFav form/results (30-day window) until 24 Dec | personal use |
| `pe-results-research` | PuntersEdge results + exotic dividends Jul → Dec 2026 | licensed, private |
| `price-tape` | next-to-go boards (12 bookmakers; **no Betfair** — PuntersEdge withholds exchange prices on every plan) | licensed, private |
| `expert-research` | OLBG tip pages | personal use |
| `monty-operational-private-results` | runs, PE form cache, price references, scorecards | private |

## 3. Research results (do not repeat; build on them)

- Form patterns, combinations, boosting and full-history refits **do not beat Betfair at the off** (#444 #452 #454 #456 #463).
- Against bookmaker prices: favourite–longshot bias is real (+0.009 nats/race); exchange price adds +0.006; runners the exchange rates ≥25% below bookmakers lose ~69% (#454 #463).
- Exotics: market-ranked boxes lose ≈ takeout (QN −12%, TF box −19%, FF box −21%); place-market order model beats Harville (+0.074 nats/race); in short-favourite races the current ladder −17%, "fav-out" trifecta box +3.8% (unproven) (#463 #470 #472).
- With full QLD form, ranking selections on form beat ranking on the market under the owner's ladder (−11% vs −25%; top pick +11% vs +3% at BSP; 872 races, unproven) (#472).
- Credits: a duplicate dividend collector wasted ≈200–250 PuntersEdge credits on 4 Dec (estimated); safeguards now in #466.

## 4. Open work for next week (owner: Claude, Work and Codex take separate items, coordinate on #260)

1. Track tiers and class (metro → provincial → country; Group/Listed/prize) and droppers.
2. Form-ranked ladder tracked live alongside the current ladder.
3. Exotic value by combination type (dividends vs place-market fair prices).
4. Same-race multi fair-price calculator.
5. Betfair exchange live input — waiting on owner secrets; signal stays disabled until approved.

Claim an item on #260 before starting it, so no two agents duplicate work.

## 5. Merged PRs 3–4 December (in order)

#394 #401 #402 #403 #406 #407 #410 #413 #422 #423 #424 #425 #426 #427 #432 #433 #434 #439 #440 #441 #442 #443 #444 #445 #446 #447 #449 #450 #452 #453 #454 #455 #456 #459 #460 #461 #462 #463 #464 #465 #466 #469 #470 #471 #472
