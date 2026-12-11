# Critical operational recovery · 11 December 2026

## Retained ordinary production RMA #676

Run 48676070567-1-676 used one PuntersEdge capture. The provider inventory, private coverage record and private race index each have 73 unique race identities across nine meetings. No race in this production evidence has independent national authority verification. Two next-day rolling-board rows were omitted. This validates reconciliation against the provider inventory only.

Scoring produced 18 per engine, including 5 fresh at capture and 13 indicative. Every one of the 55 blocked races had a known quote observed less than 300 seconds before capture. All 55 quote clocks were at least 300 seconds old by finalisation, none of their advertised jumps had passed, and each model recorded the pre-inference timing block. Earlier fixes handled missing schedules and quotes already stale at capture. They did not handle quotes ageing out between capture and inference. This occurred after a run fetched historical form for 65 races.

The patch admits aged quotes to the existing indicative lane only while the original capture is still under 300 seconds old and the advertised jump is still ahead. Original timestamps remain unmodified. A closed, expired-capture or invalid-clock race fails this new route. Current-price delivery still checks original quote time. Replaying the timing gate on the 55 retained records admitted 55/55 to the indicative timing stage. This is a gate replay, not frozen-engine rescoring or a claim of 73 publishable selections. The underlying pre-imputation matrices were not present in the derived forecast.

The original private receipt verified four RM text views and the combined PNG bytes. Private index and early board were read successfully. The early board retained three best bets and three relaxed roughies; the combined day board retained three best bets and two relaxed roughies. Both boards passed checks for one primary and one standalone roughie per race, zero overlap between the best-bet and roughie race sets, and the $10 inclusive roughie floor. This does not validate edge. Fixture CI covers tied fill, ladder, and false-current-price scenarios. Existing #660 is needed for receipt-hashing the separate day-board PNG.

## Predictive quality

V6 observed 36 of 43 active numeric columns at least once, and 16 on every one of 188 input runner records. Across all active numeric field-runner cells, 70.2% were observed. Seven columns were missing on all 188 runners, chiefly career, recent-run and course/distance market-relative residuals. Days since run was observed for 175, benchmark class for 20 and benchmark class change for 15. Observed counts can include encoded or defaulted values; their correctness or predictive contribution requires separate validation. V7 availability was not derived from these V6 counts.

In this run, the V6 top-ranked runner was also the market's top-ranked runner in 18 of 18 scored races. Earlier 1,125-assessment cross-meeting analysis found 95.5% agreement. Neither this small live sample nor the staged fix demonstrates a predictive advantage. Existing frozen V6/V7 and market comparators remain the research baselines. Work owns chronological evaluation of win and place accuracy, calibration, net ROI and exotic performance. Provisional candidates, including negative-EV roughies, are not validated value wagers.

## Acceptance and costs

Original #676 measured 202 credits: 7 board and 195 historical form. The original provider usage snapshot reported 93,239 remaining. This engineering replay made no provider calls, changed no frozen engines and did not re-render or replace original selections. #667 remains staged for hosted checks and independent Work acceptance. No second paid RMA before that gate.

Before calling morning operation reliable, require seven consecutive Brisbane dates with validated 08:10 execution, 08:25 watchdog inspection, no duplicate acquisition, dated provider/authority coverage reconciliation, private outputs and indistinguishable integrity gates across primary and recovery. Reset the count on any failure. No mornings are certified on this branch yet.
