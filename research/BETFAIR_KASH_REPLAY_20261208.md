# Betfair Hub Kash ratings · 8 December 2026

## Result

Kash alone trailed recalibrated BSP. Adding Kash to BSP made no material difference. On 46,918 Australian races and 454,998 runners from 2024 through October 2026, log loss was **1.76501448** (market), **1.82818892** (Kash) and **1.76501166** (blend). Kash minus market +0.06317444 (paired 95% CI +0.06013420 to +0.06626245); blend minus market −0.00000282 (−0.00002033 to +0.00001476). Multiclass Brier was 0.76983130, 0.78743105 and 0.76982921 respectively. The blend's log-loss difference crossed zero in each individual later year. The older pre-February 2021 dump separately covered 17,405 complete races and showed the same pattern. No evidence supports using these ratings to improve Monty selections.

## Coverage and provenance

Source: [Betfair publisher catalogue](https://betfair-datascientists.github.io/data/dataListing/#aus-nz-thoroughbred-predictions-model) and [older dump](https://betfair-datascientists.github.io/tutorials/backtestingRatingsTutorial/), under [written permission recorded in #559](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7499309168). All 16 sources (older 7z, 2021–25 annual files, January–October 2026 monthly files) and their manifest were stored and hash-read back in Monty-Private-Archive, branch `betfair-kash-research`, at `864583ef412cb27a419403dfef5606638defda32`. [Archive job](https://github.com/Spankman/Monty-Racing/actions/runs/47944269144) succeeded. Replayed source bytes matched all 16 manifest hashes. CSV files are gzip-compressed byte-for-byte for storage. No raw ratings or prices are included here.

| Year/source era | Valid publisher runners, all countries | Eligible AU archive runners | Matched AU runners | Complete matched / eligible AU races |
| --- | ---: | ---: | ---: | ---: |
| 2020/older dump | 164948 | 166058 | 158595 | 15885 / 16768 |
| 2021/annual monthly | 137098 | 162007 | 135407 | 13935 / 16802 |
| 2021/older dump | 15203 | 162007 | 14584 | 1520 / 16802 |
| 2022/annual monthly | 161159 | 162689 | 159873 | 16620 / 16993 |
| 2023/annual monthly | 171077 | 168459 | 165174 | 16949 / 17370 |
| 2024/annual monthly | 188950 | 166800 | 164299 | 16704 / 16992 |
| 2025/annual monthly | 185023 | 162830 | 160339 | 16639 / 16936 |
| 2026/annual monthly | 148484 | 134253 | 130901 | 13575 / 13958 |

Exact market and selection identities and exact race dates required. AU runner match rates across the two later calendar years and 2026 to October are about 99% on the corresponding archive cohort; 46,918 of 47,886 races were complete (98.0%). Conflicting source rows were excluded (238); 553,961 invalid rows include predominantly blank padding in 2021–22. The older dump ended 3 February 2021, and the annual file began 18 February. The intervening gap was not filled via daily requests. Dates in the 2025 annual file, including April, used explicit day/month/year parsing; ISO dates used a separate parser. The exchange archive had 13,766 eligible April 2025 runners. Analysis starts at the archive's January 2020 boundary.

## Fixed comparison

Same complete eligible AU starter fields, same settlement from Monty's retained read-only Betfair database. Kash probabilities are normalized inverse rated prices. Cody's normalized-power BSP calibration and one Benter-style log-probability blend were fitted on the 2021–2023 series only, with market exponent 1.00555541 and incremental Kash exponent 0.00272960. The older dump is a separate era diagnostic using the later coefficients, not a forward test. 2024 onwards is retrospective, with parameters fixed by earlier data. Market and model differences use 10,000 paired whole-day bootstrap resamples (seed 23007). Source-rated prices alone were used from the publisher result files; publisher BSP, outcome and value columns were excluded. Exact historical publication clocks and model revision dates cannot be verified from these files, and the use of settled starter fields and final BSP precludes a decision-time or executable claim.

## Hypothetical BSP win overlays · 2024 to October 2026

One unit per qualifying runner. Overlay is BSP / original rated price − 1. Zero means strictly positive; all higher cutoffs are inclusive. $10+ means BSP ≥$10. Commission is 5% on positive net return by market, separately per rule and stratum. CIs are whole racing day bootstraps. No wagers placed.

| Overlay / odds stratum | Stakes | Wins | Net ROI | 95% CI |
| --- | ---: | ---: | ---: | ---: |
| 0%/all | 269037 | 17461 | -7.12% | -9.93% to -4.30% |
| 0%/10+ | 209934 | 6955 | -8.64% | -12.24% to -4.99% |
| 5%/all | 248349 | 14868 | -7.28% | -10.28% to -4.26% |
| 5%/10+ | 199220 | 6432 | -8.59% | -12.34% to -4.77% |
| 10%/all | 228679 | 12526 | -7.70% | -10.99% to -4.41% |
| 10%/10+ | 188563 | 5914 | -8.74% | -12.69% to -4.76% |
| 20%/all | 194390 | 9016 | -8.37% | -12.14% to -4.57% |
| 20%/10+ | 168034 | 4912 | -9.16% | -13.55% to -4.77% |

[Per-year results, coverage and contrasts](results/BETFAIR_KASH_REPLAY_20261208.json) and [replay code](../operations/audit/betfair_kash_replay.py). Use the pinned FORM-01 field helper at `bde090b0b9601d4eefd596887283b4e23919d52d` on PYTHONPATH. Restore original files privately and unpack the legacy 7z before running. Development totals, later period totals and all eight fixed overlay strata verified. A$0, no PuntersEdge credits, no production or engine changes.
