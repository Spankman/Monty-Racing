# Automatic daily settlement and running scorecard: independent review · 9 Dec 2026 (Claude)
Owner directive of 9 Dec. **Cody builds; Claude reviews.** This page maps each requirement to what exists on main (`e9ab093`) and to the private archive. It lists the gaps and sets the acceptance conditions Claude will check. No code was changed by this review.

| Requirement | Exists now | Gap / risk | Acceptance condition |
|---|---|---|---|
| **Selection memory** | Every run writes an immutable receipt (`runs/<day>/<run>/receipt.json`, `forecast.json`) plus an append-only race index (`index/<day>.json`, #634) | No single **selection register**. A revised day board and a genuinely new recommendation look alike. | `register/<day>.json`: one immutable *original* per (engine, race, kind), with later *revisions* listed separately with timestamps. Settlement counts the **original only**, unless the owner rules otherwise. |
| **No double counting** | The scorecard dedupes identical picks across runs | **Revisions are counted twice.** On 8 Dec, V7 Cairns R1 and R2 each have two settled rows from different runs with different bets. | 0 race-level repeats per (engine, kind, race) in the daily scorecard; a test on 8 Dec's retained receipts. |
| **Individual races** | Single-race scorecard (`scorecard_simple`, `single_race_assessment`) | The automatic near-jump single-race checks (#632) are dispatched runs, not owner requests. They must not inflate "individual race selections". | Owner-requested and automatic near-jump checks are separate categories. |
| **Black Book** | **Not implemented**; nothing in operations | Undefined source | The owner defines the Black Book list (a file in the private archive); rows are tagged; reported as "unverified" until then. |
| **Nightly settlement** | `monty-scorecard.yml`: 19:00 provider run plus 23:00 cached run; 7-day lookback revisits pending races; nothing invented (UNSETTLED) | **Crons fire hours late** (8 Dec: 19:00 ran at 07:13 the next day). **WA races finish after 19:00.** | The planner fallback (#638) dispatches at about 19:45 once; verified tonight. Plus a **second provider pass at about 22:30** for WA, or the next evening's pass via the 7-day lookback (document which). |
| **Exotic dividends** | PE results dividends; 61 rows unsettled on 8 Dec | Owner is on **Plus until 1 Jan**: `/v1/racing/markets` gives settled exotic dividends | A dividend fetcher for UNSETTLED / HIT_NO_DIVIDEND rows (about 2 credits a race) during the Plus month; free Racing Australia pages after. |
| **Scorecards** | Daily/individual × V6/V7; daily, ISO-week, month, year, lifetime; win/exotic split; favourite benchmark; hypothetical vs actual | Yearly view and the market benchmark in the mobile SC need checking | SC (`scorecard_readback`) shows all periods with no provider call; verified from ChatGPT by the owner. |
| **Safe cleanup** | **None** | Deleting the only copy of pre-race evidence breaks audit and research | Cleanup may only remove *derived working files* (for example duplicate PNG/TXT of superseded boards) **after** the register and settlement for that day are verified. Never receipts, forecasts or snapshots. No history rewrite. Cleanup runs as dry-run for 7 days first, with a manifest of what it would delete. |
| **Idempotence** | `--rescore`, pending-only revisit | No unique selection id | `selection_id = sha256(engine, kind, race, original run, legs)`; settlement keyed on it. |
| **Recovery after a missed workflow** | Planner fallbacks for daily RM6 (#646) and nightly scorecard (#638) | Untested end-to-end | A forced skip test: no 19:00 run → planner dispatch → settled. |
| **Nightly learning** | Research reads scorecards | — | Read-only; no retraining (frozen engines). |

**Security:** private archive only; licensed prices and runner details never in public issues. SC is a read-only GitHub read with no provider call.

**Ruling needed from the owner:**
1. When a later run revises a race's pick, is the *first* published pick the one that counts? Claude recommends **yes**: settle the first published pick and record revisions for research.
2. The Black Book source.
