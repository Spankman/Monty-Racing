# Owner-approved production upgrades · 30 November 2026 Brisbane

Merged #346 as cf6dd488ee538ffb355fe0862b9149b868f774f7, then retargeted #347 to main. The potential merge tree matched tested head c108bc1467f93a613ac4c72eedc1a81ae13314de file-for-file. Merged #347 as c7f174709ebeacade1e7614210eae64c7cbaab01. The deployed tree matched the tested head. Hosted CI: #346 runs [46339908337](https://github.com/Spankman/Monty-Racing/actions/runs/46339908337), [46339908361](https://github.com/Spankman/Monty-Racing/actions/runs/46339908361); #347 runs [46354274355](https://github.com/Spankman/Monty-Racing/actions/runs/46354274355), [46354274288](https://github.com/Spankman/Monty-Racing/actions/runs/46354274288).

[Ordinary issue-event production workflow](https://github.com/Spankman/Monty-Racing/actions/runs/46356006591) completed #348 RM6, #349 RM7, #350 RM6PS, #351 RM7PS and #352 RM6 Kyneton 9. One shared daily capture and one separate exact-scope capture. Both receipts and all 11 files in each private bundle independently matched SHA-256 from exact commit readback, including combined and per-model tickets. V6 model digest and pinned V7 digest match prior production. Provisional/research only, zero approved wagers. Live transient failure injection was not performed; recovery exercised in hosted regressions.

| Measure | Earlier #345 benchmark | Post-deploy #348 | #352 single race |
| --- | --- | --- | --- |
| Scope | Full-day, late morning | Full-day command at 14:53 with rolling board | Kyneton R9 at 14:54 |
| Dated races / scored per engine | 24 / 13 | 24 / 7 | 1 scored in scope |
| Freshness | 14–137s, zero expired fields | 25.9–26.3s at capture, zero expired fields | 12.5s at capture |
| Coverage dispositions | Nine maiden exclusions, two data deficiencies | 14 dated rows absent from rolling board, two runner identity conflicts (Tamworth R5/R6), one priced maiden excluded | Scope scored |
| Measured credits | 7 plus one unknown cost | 7 plus one unknown cost | 7 plus one unknown cost |

The later rolling board had 16 next-date rows outside scope. Do not compare daily denominators as equivalent live opportunities; repeat the comparison in a matched morning window. Request-to-generated timestamp was about 46 seconds for #348 and 123 seconds for #352, including queue and scope handling; exact terminal comment timestamps were unavailable. Daily provider acquisition took 5.11 seconds versus 4.38 in #345; no speedup inferred. Of the 24 daily dated races, eight were freshly priced and seven scored. R1 remained absent and is a verified maiden under existing rules.

Kyneton R9 recovered in both captures. Separately matched 11 active runner numbers/names, three scratches and advertised jump against [Racing Australia Fields](https://www.racingaustralia.horse/FreeFields/Acceptances.aspx?Key=2026Nov30,VIC,bet365+Park+Kyneton) and [Scratchings](https://www.racingaustralia.horse/FreeFields/Scratchings.aspx?Key=2026Nov30,VIC,bet365+Park+Kyneton). This is independent corroboration after capture; it does not retrofit the production attestation or identify the cause of the earlier conflict. Track, named operator prices, compatible pre-race history and prospective value remain approval blockers. Tamworth conflicts need capture-time runner vectors for comparison.

[Exotic method and checks](BOXED_EXOTIC_BASELINE_20261130.md) are research-only. Trainer Intent evidence remains insufficient to establish market uplift. Existing #283 Market Movers remains the movement research register; test incremental signal against identical current-odds controls. No provider acquisitions were made for research. Keep the 300-second limit, trial schedule and 2 December reconciliation, frozen official V6, research V7, parked V8/V9 and the $4 progression.
