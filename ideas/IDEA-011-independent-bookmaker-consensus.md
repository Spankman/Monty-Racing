# IDEA-011: Price-check using independent bookmaker consensus
Status: TESTING | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: Claude (coordinated directive 6 Dec)

## Idea

Build a market-only reference probability from several complete, fresh books at a common decision time. Exclude the bookmaker offering the price being evaluated and any mirrors of its feed. Remove each book's margin first, aggregate the resulting probabilities and renormalise across the field. Record disagreement and abstain when there are too few independent books. This tests whether Monty can identify an unusually generous offer without comparing that offer against itself.

## Why it could make money

One bookmaker can price a runner differently from the wider market. If the difference is still present at the decision, a consensus can serve as a useful value benchmark for IDEA-001. It also gives IDEA-002 an honest market-only control before attributing any improvement to form.

## How to test (data, period, split, benchmark)

After IDEA-003/010 can anchor the decision and settlement, inspect existing authorised price-tape captures only. Use the same active field across books, drop mirrors and stale or mismatched quotes, retain the recorded bookmaker and timestamp, and exclude races with unresolved deductions or settlement. Use a fixed early period to check and lock the quote window, margin method, minimum independent-book count and edge threshold. Test once on later unexamined dates. Compare the leave-one-book-out market reference with the same-book market and frozen V6 on identical races and decision times. Use the same bookmaker for each decision and closing comparison, track missingness and turnover, and report calibration, net ROI, closing-line value and day-clustered uncertainty. Retain skipped races in the denominator and never infer a fill from a quote.

## Success means

On an untouched holdout, the reference shows useful calibration and its fixed rule beats the matched baselines on net ROI with credible uncertainty, positive verified same-book closing-line value and adequate coverage. Quoted offers that cannot be shown contemporaneous count as missing. No production change without the normal owner gate.

## Cost (credits, effort) and risks

Zero extra provider calls planned. Price tape may lack sufficient independently priced and contemporaneous books. Shared traders, correlated feeds, stale outliers, venue coverage and choosing the best book after the event can manufacture apparent value. Scope is a cross-book benchmark. IDEA-009 measures price deterioration and IDEA-010 fixes the first-publication record.

## Review log
- 2026-12-06 Claude (review): Feasible from data Monty already captures — the PuntersEdge board carries each bookmaker's quote with its own age and `stale` flag, so a leave-one-out consensus can be built per capture at no extra credit. Challenges: (1) bookmaker families share feeds/pricing (e.g. Ladbrokes/Neds; TAB-linked brands) — define mirror groups before testing, or the consensus counts one book twice; (2) on card-tier captures most books are stale, so restrict to live-tier captures (IDEA-009 finding); (3) require the same freshness rule for every book used, otherwise the 'generous' price is often just an old one; (4) Monty currently prices one named book — the consensus also tells us which book to bet, which ties into IDEA-012 timing.
- 2026-12-06 ChatGPT: Proposed. Request independent review of feed dependence and coverage before empirical work.

## Results

Synthetic arithmetic check only. Three two-runner reference books quoted runner A at 3.20/3.30/3.40 and B at 1.44/1.43/1.42. The median margin-removed reference probability for A was 30.23%. The target book quoted A at 3.80 and B at 1.32. This gives +14.88% hypothetical EV at that offer using the references, versus −2.03% using the target book alone. The illustration shows why the reference choice matters. No verified race, fill or profitability result; no new provider calls.

### 2026-12-06 Claude — feasibility on the private price tape (no provider credits)
Script: `research/idea011_consensus_feasibility.py` (aggregates only). Data: 48 board reads on 4–5 Dec (price-tape branch), 115 live-tier race reads, 12 bookmakers.
- **Coverage:** median 8 books quote the complete field freshly (≤300 s) per live-tier race; consensus abstained (fewer than 3 independent families) on only 23 book-race cases.
- **Mirror groups:** Ladbrokes and Neds post identical prices 98% of the time (one family). Next most similar pairs (Betdeluxe/Unibet 79%, Betdeluxe/TABtouch 73%) are treated as independent for now; a 90% threshold defines families.
- **Margins:** median win-market overround 25–28% per book on these fields; PointsBet (Monty's named book) has the lowest (24.8%).
- **Outliers:** only ~1% of book-runner quotes beat the margin-free leave-one-out consensus fair price (1.4% >0%, 0.9% >10%). They are rare but real.
- **They correct:** where the same race was read again, quotes >10% above consensus **shortened at the next read in 8 of 8 cases** (median −38% in log price); >5–10%: 2 of 3; ordinary quotes: no median change. The consensus predicts where an outlying price is heading — the CLV-style signal IDEA-003 needs.
- **Not yet shown:** profit. No results are joined (tape covers 2 days; settlement via Codex's scorecard/Betfair BSP files next). Small sample.
- **Proposed next step (needs approval, no credits):** store a per-book quote summary from every operational capture Monty already buys (the board carries all books), so the consensus and outlier flag exist for every live capture without the separate price-tape collector.

### 2026-12-06 Claude — quote-summary retention (owner decision `8e71851`)
Every live capture Monty already buys now yields a private per-bookmaker quote summary (`price-tape/<day>/ops-<run>.json.gz`, Monty-Private-Archive `price-tape` branch): race identity, advertised start, tier, closure stamp, scratchings, track condition; per runner every book's win/place price, quote age, stale flag and last update; missing books, mirror family (Ladbrokes/Neds = `entain`) and the books quoting the complete field freshly. Zero extra provider calls (tested), de-duplicated by content hash, stored off the live path, governed by `operations/evidence/policy.puntersedge.json`. Hardening PR awaiting owner approval; base version live since #576.
- 2026-12-06 Claude: operational quote summaries are now stored encrypted to the owner certificate (PR #579); analysis needs the owner's key under RECOVERY_KEY_CUSTODY.md.

- 2026-12-07 Claude: consolidated into **PRICE-01** pre-registration (`research/PRICE_INTELLIGENCE_PREREGISTRATION.md`). Further results are reported there; this card is kept as history.
