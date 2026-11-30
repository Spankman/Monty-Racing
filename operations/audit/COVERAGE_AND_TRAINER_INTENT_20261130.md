# Capture reconciliation and Trainer Intent evidence · 30 November 2026

## Production receipt comparison

Requests #342–344 shared run 46335252975-1-342. #345 used a second capture 96.84 seconds later, outside the existing 90-second capture reuse limit. Both runs scored frozen V6 and research V7. Each acquisition recorded seven measured credits and one unknown-cost attempt. The review made zero provider calls.

| Outcome on the 24-race dated card | 11:30:56 Brisbane | 11:32:33 Brisbane |
| --- | ---: | ---: |
| Fresh live-tier fields | 12 | 12 |
| Fresh card-tier fields | 5 | 10 |
| Expired card-tier fields | 5 | 0 |
| Runner identity conflict | 1 | 1 |
| Dated race absent from board | 1 | 1 |
| Race-type exclusion after pricing | 8 | 9 |
| Scored per engine | 9 | 13 |

The five recovered fields were Kyneton R8/R10, Tamworth R7 and Sapphire Coast R6/R7. Sapphire Coast R6 was then excluded by an existing race-type rule. Kyneton R9 retained the runner conflict and the dated Bet365 Park Kyneton R1 remained absent. Globe Derby R1/R2 were outside the 24-race card and quarantined. Both partitions reconcile: 9+8+5+1+1 and 13+9+0+1+1. The second capture's four additional scores demonstrate a coverage benefit that widening reuse could have suppressed. Preserve the 90-second reuse and 300-second quote gates pending broader paired replay. The archive has no plan-attributed evidence for a paid-tier benefit.

[Hosted run](https://github.com/Spankman/Monty-Racing/actions/runs/46335252975). Persistent conflicts require source-time, number-and-name runner vectors and authority scratchings. A display-name alias alone cannot establish a race match. No verified independent field/price repair, live queue performance improvement or new wagering approval is claimed.

## Predictive feature audit

The pinned [historical feature report](https://github.com/Spankman/Monty-Racing/blob/84689048a374f2af824da77057623d20809f6baa/operations/audit/HISTORICAL_PERFORMANCE_2026-11-25.md) distinguishes feature weights from populated live values. On its live-scored sample, 30 active columns were missing in each engine, including trainer residuals, recency, distance move and benchmark change. Gelding, first after gelding, and selected gear indicators were inactive in both. Current market is already part of the models. Last-start favourite status, timestamped gear/gelding announcements and price movements require a complete as-of source audit before attributing independent information to them.

The historical June 2025 rich-versus-minimal V6 log-loss delta was -0.003018, with a day-block interval spanning zero. The V7 delta also spanned zero. Preserve these null results. Betfair archives can support historical outcomes and exchange market proxies, but do not establish named bookmaker execution or authority publication times. Racing authority historical results can corroborate outcomes; require separate publication-time evidence for gear, conditions, sectionals and changes. No matched new feature cohort or incremental model fit was available here.

First experiment: restore recency, distance move and trainer residuals on dated, complete fields and measure coverage before fitting. Compare on identical races against favourite and margin-normalised decision-time market, then frozen V6 and V7. Fit transformations only on earlier race days, hold out whole race days, and report strike rate, log loss/calibration and day-block uncertainty. Separately report win ROI and exotic ROI only with verified prices/dividends and costs. Keep unknown features missing, with no same-day outcome or late odds fed into earlier decisions. Race dynamics and Ruffy Score require independent timestamped pace, interference and condition sources before candidate promotion.

The existing isolated [V8 review](https://github.com/Spankman/Monty-Racing/blob/39dd36cdc96ebbcbe730c28efb34784ce813d680/research/v8/INDEPENDENT_REVIEW.md) covers the preserved transcription. Its unedited original remains unverified. V9 consideration is limited to verified components and a thin V6-only profile if same-input parity and latency tests justify it. No production change, new inference run or trial alteration.
