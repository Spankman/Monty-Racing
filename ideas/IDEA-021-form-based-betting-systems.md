# IDEA-021: Form-based betting systems
Status: TESTING | Proposed by: Owner, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Catalogue real published form-based systems, express transferable parts as explicit pre-race rules, then test whether each adds information or improves selections after price and costs. A system here is a repeatable form or selection rule. Staking is IDEA-008.

## Sources and overlap

| Published approach | What transfers and what remains to prove |
| --- | --- |
| [Don Scott-style worksheet, Racing and Sports](https://www.racingandsports.com.au/form-guide/thoroughbred/australia/orange/2026-10-08/worksheets) | Publisher's indexed worksheet describes a weight-adjusted best-of-last-three rating, form adjustments informed by Scott, and jockey adjustments. Worth comparing genuine archived, as-published ratings against Monty. Public method available; full historical rating vintages and reuse rights are not established. |
| [Practical Punting's form/fitness/class approach](https://practicalpunting.com.au/pp-online/a-z-of-betting/favourites/statistics/article/those-killer-factors-20050618) | Last-start beaten margin, recent fitness, class and favouritism are explicitly discussed. Published sample is retrospective and not an independent price-matched profit test. Prior-run margins need official, dated form data. |
| [Timeform Filter](https://www.timeform.com/horse-racing/features/guides/using-my-timeform-filter-2962016) and [Geegeez Query Tool manual](https://www.geegeez.co.uk/free/GoldUserManualv283.pdf#page=136) | Filter-style system research and saved combinations. Translate transparent rules only; UK records and outcomes cannot establish AU performance. [Geegeez pace research](https://www.geegeez.co.uk/trainers-and-run-style-part-1/) motivates testing predicted pace from earlier runs, never actual target-race running position. |
| [Bolton and Chapman](https://pubsonline.informs.org/doi/10.1287/mnsc.32.8.1040) and [Benter](https://gwern.net/doc/statistics/decision/1994-benter.pdf) | Published race-level likelihood modelling and fundamental/market comparison. Reuse existing 002 methods and market benchmark. Different jurisdictions and price bases; methods only, no copied performance claims. |

Monty's prior [RQ form-pattern study](../research/results/form_patterns_2026-12-04.json) checked 3,748 races and found no convincing standalone edge over starting prices; bounce-back patterns underperformed. Avoid another fishing expedition over finishing-position strings. Link class drops to 019, pace or interference to 020, rider upgrades to 015, probability blending to 002, and value execution to 001/011.

## Test design
Fixed first-pass interactions on existing Australian exchange runner data: previously beaten favourite stepping up at least 200 m; latest observed winner returning after 8–35 days within 100 m of that trip. These are transparent candidate rules, not replicas of named commercial systems. Use strict earlier local dates and existing historical identity checks; missing starts remain unknown. Evaluate both as a conditional market-offset model and as standalone screens that choose the highest market-ranked qualifying runner, with matched favourite stakes. Lock definitions, use chronological first/validation/later blocks, and disclose already-inspected dates. Any future integration test needs an untouched block, verified decision prices and official outcomes. Score forecasts on the same races and record calibration, net ROI, coverage, uncertainty and verified CLV where available. Preserve V6, V7 research-only and current selection and $4 progression rules.

## Success means
An incremental gain over a same-time market and frozen Monty with adequately covered trials, costs and uncertainty. Replicate on untouched races before proposing an approved selection change.

## Cost and risks
Public documentation and held archives only. Avoid paywalls, unpublished proprietary inputs, same-day leakage, and picking winners from many rules. Public access does not grant reuse rights.

## Results · 6 December 2026

Local SQLite integrity check passed. Fitted on 68,094 AU races through 2023. Two fixed rules evaluated on 17,035 races in 2024 and 30,929 in January 2025–October 2026. The later period had previously been examined in Monty research, so this is a chronological diagnostic. Market probabilities were derived from scheduled-off exchange quotes strictly before recorded actual off, with exact live quote age and decision-time availability unverified.

| Rule | 2024 bets / wins | 2024 ROI vs matched favourite | Later bets / wins | Later ROI vs matched favourite | Later paired ROI difference, 95% day bootstrap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Beaten favourite stepping up at least 200 m | 1,437 / 249 | −2.33% vs −0.64% | 2,568 / 452 | −8.06% vs −7.39% | −0.67 pp [−12.48, +11.81] |
| Last observed winner, similar trip, 8–35 days | 1,204 / 217 | −3.86% vs −3.59% | 2,112 / 396 | −1.53% vs +0.13% | −1.65 pp [−16.28, +13.81] |

One unit per qualifying race. Returns are retrospective BSP proxies with 5% assumed commission on winning profit. Standalone returns exclude underrounds and incomplete BSP fields. No actual wagers, achievable decision-time ROI or authenticated CLV. For the combined model, paired log-loss change against market was +0.000025 in 2024 and −0.000018 in the later period. Both day-bootstrap intervals span zero. Later leader strike rate was 35.61% in both cases, versus mean forecast leader probability of 34.94% for the model and 34.93% for the market. Brier scores, drawdown and losing sequences are in the aggregate linked below. The intervals are descriptive and unadjusted; neither rule advances.

Horse histories use strictly earlier local dates within the eligible exchange archive. Exchange IDs lack an official authority crosswalk. The inherited global inconsistent-name quarantine uses the whole archive to exclude suspect identities. These are last observed starts, with unknown gaps and no dated official publication proof. This does not reproduce proprietary vendor ratings. Genuine matched frozen V6/V7, earlier decision-time quotes, authenticated settlement and CLV were unavailable for this broad cohort. Keep both rules out of selections. Keep the idea open for a separate test of published-vintage class/weight-adjusted ratings, only if existing permitted data supports a clean untouched sample. No production changes or paid provider calls. Spend $0.

Reproduce from the research branch with `OPENBLAS_NUM_THREADS=1 python operations/audit/idea021_form_systems.py /path/to/private.sqlite`. [Replay script](https://github.com/Spankman/Monty-Racing/blob/03291729e5770db9855b16f8b2f413227913ca26/operations/audit/idea021_form_systems.py) · [Aggregate metrics](https://github.com/Spankman/Monty-Racing/blob/03291729e5770db9855b16f8b2f413227913ca26/operations/audit/IDEA_021_FORM_SYSTEMS_20261206.json)

## Owner-supplied PDF leads · 6 December 2026

- [Free horse racing betting systems](https://melbournecupmethod.wordpress.com/wp-content/uploads/2023/02/free-horse-racing-systems.pdf) is directly readable and publishes six rules. The associated [free downloads index](https://melbournecupmethod.wordpress.com/free-downloads/) lists documents on course form, freshness, track conditions and benchmark races. Several individual DOCX downloads were inaccessible to the verifier. The separate advertised Australian product is paid and was excluded.
- [Bet Selector's 189-system e-book](https://www.capitalinfo.com.au/horse-racing-system.html) is advertised as free by email. Full rules and ongoing data entitlement were not acquired. The public documentation illustrates rules but distinguishes the free e-book from paid form downloads.
- [50 Pro Horse Racing Systems](https://www.scribd.com/doc/79149481/50-Pro-Horse-Racing-Systems) has readable sections on Scribd. Fine Form combines last-two finishing positions with course/distance evidence. The Australian Dream as printed relies on UK course groups, newspaper forecasts, and recent form, weight and track suitability. It requires an explicit Australian analogue and a genuinely new test cohort. Neither system was backtested. The uploader's licence label is not confirmation of rightsholder permission or independently audited performance. No document downloaded or republished. Skip UK jumps, newspaper-specific systems lacking inputs, and staking progressions.

### Published rule screen

For the free PDF's System Six, screen runners whose last observed run was a defeat as the clear scheduled-off favourite and who had an observed earlier win at today's exact venue and distance. Rule eligibility uses earlier local dates only. To match one flat stake on the favourite per race, pick the shortest-priced qualifier if there are several. That tie policy, exchange entries and the use of last *observed* starts make this an archive proxy. Use complete BSP fields, full pre-off books excluding underrounds, and the same 5% assumed winning commission as above.

| Period | Eligible races | Stakes / wins | Rule BSP net ROI | Matched favourite | Paired difference 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2024 | 16,346 | 127 / 28 | +25.49% | −12.84% | [−28.57, +112.80] pp |
| 2025–Oct 2026 | 29,845 | 213 / 34 | −11.08% | +6.84% | [−67.98, +51.84] pp |

Data integrity passed. Both intervals span zero, and returns reversed. This is a rare screen on previously examined periods, with incomplete race histories and no official identity crosswalk, authenticated CLV or executable pricing claim. No change to selections. No incremental cost or provider credits. [Code](https://github.com/Spankman/Monty-Racing/blob/6455aebb4a2be759e8c2da5626624d9bd01804d5/operations/audit/idea021_published_course_distance.py) · [Aggregates](https://github.com/Spankman/Monty-Racing/blob/6455aebb4a2be759e8c2da5626624d9bd01804d5/operations/audit/IDEA_021_PUBLISHED_COURSE_DISTANCE_20261206.json)
