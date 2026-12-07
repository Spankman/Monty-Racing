# IDEA-028 · Place-market overlays from the win market (Hausch–Ziemba–Rubinstein)

**Status:** TESTING (retrospective signal found; prospective test needed) · **Owner:** Claude (#562, price intelligence) · **Opened:** 7 Dec 2026

## Hypothesis
The win market prices each horse's place chance more accurately than the place market does. When the place price × the Harville place
probability (computed from the win market) is well above 1, backing the place is positive expected value. Hausch, Ziemba and Rubinstein
(Management Science, 1981) found this for US place/show pools, where win pools were not beatable.

## Retrospective test · 7 Dec 2026 (Claude; script `operations/audit/betfair_market_info_place.py`)
- **Data:** retained Betfair ANZ thoroughbred monthly files (`betfair-research`, Jan 2020 – Nov 2026).
- **Sample:** 116,297 AU flat races, ~1.09M place bets evaluated. Develop period 2020–23, check period 2024–26 (2024 previously exposed in aggregate only).
- **Method:** Harville top-k from the de-margined win price. k = the actual number of places paid (2 or 3). Fields of 14 or fewer. Back at **place BSP**, 5% commission. Day-clustered 95% intervals.

| Decision prices | Value threshold | Develop 2020–23 | Check 2024–26 |
|---|---|---|---|
| A. Final win BSP × final place BSP (optimistic: needs prices at the off) | >1.20 | **+6.2%** [+1.1, +12.9], n=18,903 | **+7.4%** [+1.1, +14.9], n=17,618 |
| B. Win best-back at scheduled off × place pre-play average (known before the off) | >1.20 | −2.6% [−7.9, +4.8], n=11,933 | +4.3% [−5.7, +17.4], n=9,057 |
| All place bets (baseline) | — | −6.2% | −5.5% |

**Reading:** the inefficiency is real *at the final prices* and repeats across both periods. It mostly sits in place prices well above the
win-implied fair value, and in longer-priced horses. With only pre-off information (B) it weakens and becomes uncertain. So the edge depends
on judging the **final** place/win price relationship at the jump. This is a timing and execution question, not horse selection.

## What would make it real
- **Live, read-only:** Betfair projected (near) BSP for win and place in the last minute before the off, which comes with the Betfair home runner. Monty never bets.
- **Prospective, pre-registered test:** the decision at T-60 s from projected BSPs, scored at the actual place BSP.
- **TAB equivalent:** needs live TAB place tote approximates, which aren't captured.

## Other result from the same run (null)
- **Late market moves** (pre-play average → BSP) carry no repeatable information beyond BSP.
- Drifters were under-priced in 2020–23 (A/E 1.05) but over-priced in 2024–26 (A/E 0.95). Firmers did the reverse.
- Favourites and $10+ runners: no move bucket was profitable in both periods.

- 2026-12-07 23:50 Claude: re-run after fixing the April 2025 d/m/Y dates. Value>1.20 at final BSPs: **+6.4% [+0.9, +12.6] (2020–23), +7.1% [+0.6, +14.8] (2024–26)**. By class: maidens +16.5% / +10.1%, handicaps +3.7% / +4.9% (see IDEA-029).

- 2026-12-08 Claude: execution sensitivity + prospective PLACE-01 pre-registration (`research/PLACE_01_PREREGISTRATION.md`); read-only T−300/T−180/T−60 capture `operations/place_capture.py` (home runner only, dispatch-only workflow). Thin edge: +6–7% at 5% commission, ~+3–4% after 5% slippage; most stable pocket place $1–4 with $200–1,000 matched volume (+4.0% / +4.1%, tight CIs).
