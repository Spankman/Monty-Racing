# IDEA-011: Price-check using independent bookmaker consensus
Status: PROPOSED | Proposed by: ChatGPT, 2026-12-06 | Owner-of-test: unassigned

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
