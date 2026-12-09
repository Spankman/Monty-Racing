# PuntersEdge subscription and data-recovery audit · 9 Dec 2026 (Claude, #260)
Owner directive of 9 Dec. **A$0 spent; no paid calls; no subscription change.**
Sources:
- PuntersEdge [pricing](https://puntersedge.online/api/pricing), [API reference](https://puntersedge.online/developers/api-reference), [llms-full](https://puntersedge.online/llms-full.txt), [horses backfill](https://puntersedge.online/developers/api-reference/racing-horses-backfill), [markets](https://puntersedge.online/developers/api-reference/racing-markets) and [results coverage](https://puntersedge.online/developers/api-reference/racing-results-coverage) pages, read 9 Dec.
- Monty code, the frozen V6 contract and the private credit ledger.

## 1. Tiers (as published)
| | Hobby (current) | Standard | Plus |
|---|---|---|---|
| Price | US$7/mo (≈A$9 recorded in Monty docs) | US$22/mo; **A$29** in page meta | US$39/mo; **A$49** in page meta |
| Credits / month | 7,500 | 75,000 | 140,000 |
| Requests / min | 60 | 200 | 500 |
| Licence | personal | personal | display with attribution |
| Form, horse form/runs, results, acceptances, next-to-go | yes | yes | yes |
| Price history older than 24 h | 403 | yes (archive from 4 Aug 2026) | yes |
| Closing-line archive | 403 | last 90 days | full (from 4 Aug 2026) |
| Bulk price-path export, CLV scoring | – | – | yes |
| Race markets view (place, Top 2/3/4, **settled exotic dividends**) | – | – | yes |
| **Paced horse-form backfill** (`POST /v1/racing/horses/backfill`) | – | – | yes |

**GST for Australian buyers:** the page only says there's no GST for buyers outside Australia. **Billing:** checkout charges USD. Credits reset on the 1st at 00:00 UTC with no rollover. Upgrades apply immediately and you pay the difference for the rest of the period. Downgrades take effect at the next renewal. **Verify** the AUD and GST amounts at checkout; the published annual figures are inconsistent.

**What the tiers really change:**
- **Standard adds *capacity* (credits), not *form data*.** Its extra data is market history, which starts on 4 Aug 2026. That is useless for the 2020–23 development period and duplicates Monty's Betfair archive (2020 – Nov 2026).
- **Plus is the only tier that adds new *form depth* (backfill) and exotic dividends.**

## 2. Missing-input matrix (V6: 55 inputs; V6 and V7 share the same form inputs)
**Live evidence:** median input coverage per runner is 0.58–0.63 by meeting, and **never above 0.65** (6–8 Dec forecasts). So about 19 of 55 inputs are imputed even in the best case.

**Classes:**
- **A** = available on Hobby, not ingested
- **B** = available on Hobby, credit-limited
- **C** = Standard
- **D** = Plus
- **E** = not supplied by PE
- **F** = other permitted source
- **G** = needs a per-feature trace

| Inputs (count) | Live source now | PE endpoint / field | Class | Action |
|---|---|---|---|---|
| Market, field size (2) | PE next-to-go | prices | supplied | – |
| Distance, barrier, barrier derivatives (6) | PE card | distance, barrier | supplied | – |
| Going one-hot (6) | PE track condition | `track_condition` | supplied | – |
| Benchmark class (1) | PE race class | `race_class` | supplied, G | verify parsing coverage |
| Career, year, last-3/5 and track/distance/going **residuals** (14) | Betfair history (82,063 horses) | not PE; residuals need market history | **F** | already wired; coverage depends on horse matching (7/7 on Cairns R4) |
| Year starts, year win rate, last-3/5 win rate (4) | Betfair history; PE form as fallback | `/v1/racing/form` (3 cr/race) | **F / B** | PE runs only from mid-2025, so career windows are incomplete |
| Days since, resuming, quick backup, distance change, up/down 200 m, class change (7) | RQ PDFs (QLD); PE form elsewhere | `/v1/racing/form` | **B** | capped at 15 races per run (`MONTY_PE_FORM_MAX_RACES`) because Hobby credits are tight |
| Jockey/trainer changed (2) | PE form + connections | `/v1/racing/form` | **B** | same cap |
| Jockey/trainer year and 90-day residuals, jockey-trainer (5) | `connections_rides` | not PE | **F** | already wired |
| Horse-jockey residual (1) | Betfair history | – | **F** / G | – |
| Allocated weight, claim, effective weight, weight change (4) | not used live: the TAB/PE weight convention is unverified | form/card weights | **A / G** | verify the weight convention, then ingest. **Software fix, not a tier issue.** |
| Age, gelding, first after gelding (3) | partial (age) | card/form | **A / G** | needs a trace |
| Gear: blinkers first/off, tongue tie first, winkers first (4) | none live | not documented by PE | **E**, F (RQ PDFs) | RQ for QLD; elsewhere unavailable |

**The decisive gap is a credit cap plus ingestion, not data access.** Everything in class B is on Hobby already. The credit cap of 15 races per run exists because Hobby is nearly exhausted: **2,022 credits used by 8 Dec, about 250 a day**, which would reach about 7,800 by month end against a 7,500 allowance. Classes A and G need a **per-feature trace**: decrypt one day's snapshots inside Actions and count real values per input. That is a software job, **not a reason to upgrade.**

## 3. Historical depth (verified from published pages)
- **Market and price archive:** from 4 Aug 2026.
- **Results with full-field coverage:** from 15 Aug 2026 (the AU thoroughbred floor). `/results` looks back 7 days.
- **PE's own form:** held runs from about mid-2025 (Monty's `pe_form_enrichment`).
- **Plus backfill:** queues horses for "paced" collection from **Racing Australia** horse pages, at 3 credits per delivered horse and up to 500 per call. **Earliest date, fields, pace and retention are not published.** Collection presumably reflects RA career records, which would reach 2020 and earlier, but **that is unverified**.

**For the 2020–23 development and 2024 evaluation periods, no Hobby or Standard data helps. Only Plus backfill might**, and its depth, fields and retention are undocumented.

## 4. Exotic dividends
- Plus `/v1/racing/markets` (2 credits per race) returns settled tote dividends for quinella, exacta, trifecta and first four. History only exists for races inside PE's minute-capture store (start date not published). The bulk `exotic_dividends` file starts on 15 Aug 2026 and needs Business.
- **One month of Plus could settle Monty's unsettled exotics from August onward**, at about 2 credits per race. Today about 61 rows are unsettled.
- Back on Hobby, the gap returns for future races.
- **Free alternative:** official Racing Australia / state results pages (the RA snapshot producer is planned and not yet automated).

## 5. Research value (ranked)
1. **Per-feature trace plus weight/age ingestion fixes** (Hobby, A$0). Unlocks up to about 7 inputs live.
2. **More PE form calls per day.** Standard's 75k credits remove the 15-race cap, giving form on every race (about 45 races × 3 credits ≈ 4k per month). This helps live V6 inputs, but **not historical validation**.
3. **Plus backfill**, *if* PE confirms depth to 2020, the fields and the retention. It would allow an independent form model with chronological testing (IDEA-023 reopening criteria).
4. Exotic dividends (Plus): settlement only, no prediction value.
5. Price archives (Standard/Plus): **duplicate** the Betfair archive. Low value.

## 6. Scenarios (approximate; verify GST/AUD at checkout)
| | A: stay on Hobby | B: one month Standard | C: one month Plus |
|---|---|---|---|
| Cost | ≈A$9 | ≈A$29 (+≈A$20) | ≈A$49 (+≈A$40) |
| Credits | 7,500 (fully used by operations) | 75,000; operations about 8k, **about 65k research** | 140,000; operations about 8k, **about 130k research** |
| Recoverable | inputs in class A/G via fixes | full PE form on every live race; no 2020–24 history | up to **about 43,000 horses** backfilled (130k ÷ 3), *if* depth and terms check out; exotic dividends from Aug 2026 |
| Missing inputs recovered | about 4–7 (fixes) | plus the 13 PE-form inputs on all races (live only) | plus historical form for the training and evaluation periods (unverified) |
| Storage | – | small | about 43k horse careers, likely under 1 GB compressed, encrypted |
| Limits | credit-starved | no history before mid-2025 | undocumented depth, retention and pace; RA-sourced data |

**Recommendation: A now, then decide.** Run the per-feature trace and the weight/age fixes this week at A$0. **Before any upgrade, get PuntersEdge's written answers to three questions:**
1. How far back does backfill go, and with which fields?
2. What is the pace per day?
3. May backfilled data be kept for private research after returning to Hobby? Terms 8.4 only covers display and redistribution copies, which must be deleted within 30 days.

If the answers are good, **one month of Plus starting 1 Jan 2027 00:00 UTC** (credits reset that instant, so a full window) at about **A$40 above Hobby** is the cheapest way to test independent form. If backfill doesn't reach 2020–23, Plus isn't justified; consider Standard only for live form coverage.

## 7. Readiness (to finish *before* paying)
**Not yet built:**
- the backfill client: submit, poll, collect, with resume checkpoints and dedupe by horse reference
- the credit meter with a hard stop at a reserve
- the identity crosswalk to the Betfair store
- an encrypted store on a private branch
- an acceptance test on fixtures

About 2 days of work; target 22 Dec. The existing PE client, ledger and encryption are reused.

## 8. Downgrade checklist
- **Remove the 6-hourly schedule** from `monty-pe-backfill.yml` (it refuses on Hobby anyway, at 0 credits).
- **Restore `MONTY_PE_FORM_MAX_RACES` to '15'** in `monty-operations.yml` (raised to 80 for the Plus month, 9 Dec).
- Acquisitions complete and counted.
- SHA-256 manifest.
- Encrypted archive read-back.
- PuntersEdge's written retention answer filed.
- Balance recorded.
- No live dependency on Plus-only endpoints (markets, backfill). Operations must run on Hobby.
- Downgrade emailed before renewal.

## 9. Plus month result: day-1 probe (9 Dec)
20 horses, 175 runs, 60 credits. **Earliest run 1 Jun 2025; none before 2024.** So backfill can't support 2020–23 validation.

**Fields returned:** barrier, weight, jockey, **trainer**, **race class**, position, margin, SP, time, going (and rating), distance, field size, prize, comment fields, trial flag.

**Owner decision (12:29):**
- Backfill every store horse raced since 1 Jun 2025 (about 31,900, about 96k credits), today's runners first.
- Run a **smaller chronological test** on Jun 2025 – Dec 2026.
