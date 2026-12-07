# Race Class Intelligence · IDEA-029

Cody (#561), 7 December 2026. Research checkpoint only. Work owns expanded data and feature research (#560), Cody owns validation, and Claude owns market/class investigation (#562). Related [IDEA-006](../ideas/IDEA-006-pick-battlegrounds.md), [IDEA-021](../ideas/IDEA-021-form-based-betting-systems.md), [IDEA-022](../ideas/IDEA-022-favourite-vulnerability.md), [IDEA-023](../ideas/IDEA-023-independent-form-model.md), [IDEA-025](../ideas/IDEA-025-opposition-strength.md), [IDEA-004](../ideas/IDEA-004-exotic-overlays.md) and PRICE-01. Use this as their common class crosswalk; keep their existing protocols.

## Coverage and source integrity

- Verified restored read-only SQLite is the same SHA-256 checked for the locked FORM-01 replay. January 2020–October 2026. 116,498 AU thoroughbred market IDs in source, 115,819 races and 1,123,096 starters admitted after the pinned FORM-01 complete-field/sole-winner eligibility plus additional jump-code and class-conflict checks. There were zero class-conflict runner rows in the admitted source. The 679 excluded markets are a combined count; this run did not allocate unique rejection reasons. The mapping normalises case variants such as CL1/Cl1. Unfamiliar codes like C2/C3, incomplete Group codes, and mixed labels are not promoted to exact classes.
- Plan A uses original SQLite race codes. Report Maiden, Class 1–6, Listed, Group 1–3 and generic handicap, with age restrictions as separate descriptive strata when the source supplies only age. Generic handicap is not verified open class. Distance, field size and jurisdiction are available, but this first comparison does not adjust for them. No verified dated metro/provincial/country tags, age/sex overlays, historical opposition ratings, audited going or prize-money substitute were applied.
- Plan B checked retained original publisher ZIPs because the SQLite omitted market titles. Exact market-ID joins yielded 115,223 consistent AU titles and 15,829 NZ titles. No explicit BM-number, restricted-ratings, open, set-weights or fillies/mares marker matched the documented patterns. That is a title search result, not a statement about real race conditions. Raw titles and race codes remain in the private verified backups. NZ is coverage-only and was not pooled or modelled.
- Plan C uses the narrower verified race groups below. A source check on the retained official Eagle Farm 28 October 2026 sectional race headers matched all 7 races and all 61 exchange starters by meeting/date/race number and saddlecloth plus normalised horse name. It recovered two exact labels that Betfair coded only as Hcap: R1 BM70 and R6 BM72. These are single-meeting retrospective labels; publication/revision times before decision and national coverage remain unverified. Next extend the same identity check to already held Racing Queensland declared guides and verify their publication clocks. Keep every original label and numeric value, distinguish penalty/eligibility/conditions and quarantine disagreements. Existing archive register confirms a narrow Queensland source, not nationwide clearance or coverage. Look for already-retained declared fields before any proposed acquisition. No new downloads or provider calls.
- Plan D completed the valid market comparison and carried findings into existing idea cards via this index. Counts, all published original code categories, two periods, per-price-band statistics and pooled calibration bins are in [derived aggregates](results/RACE_CLASS_INTELLIGENCE_20261207.json).

## Favourite vulnerability, roughies and calibration

Development used 2020–2023. Fixed chronological check used 2024–October 2026, which was previously examined by other research and is retrospective. The $1 flat clear-favourite and all BSP $10+ policies are diagnostics. Tied favourites are excluded only from favourite results. A/E uses expected wins under a normalised, pooled power-calibrated BSP vector. The 5% commission applies to positive net profit per race per policy, including losing runners; odds band simulations are separate policies. Verified place labels, when available, provide place counts and denominators. No bets were placed. BSP-based entry is hypothetical and no executable decision-time edge or CLV was tested.

| Class | Races | Runners | Favourite bets | Fav strike | Fav actual / expected wins | Fav net ROI | $10+ bets | $10+ actual / expected wins | $10+ net ROI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2yo (class unknown) | 1,145 | 10,048 | 1143 | 40.16% | 459 / 465.8 | -3.41% | 6326 | 234 / 225.7 | 1.68% |
| 3yo (class unknown) | 2,582 | 23,240 | 2578 | 38.63% | 996 / 991.7 | -2.86% | 14565 | 547 / 534.7 | -6.12% |
| Class 1 | 3,441 | 32,747 | 3432 | 36.22% | 1243 / 1257.3 | -3.85% | 20957 | 790 / 770.5 | 1.09% |
| Class 2 | 1,271 | 12,195 | 1265 | 35.97% | 455 / 437.5 | -0.90% | 7701 | 284 / 298.0 | -14.88% |
| Class 3 | 1,301 | 12,813 | 1298 | 32.74% | 425 / 448.2 | -7.33% | 8277 | 316 / 322.7 | -11.25% |
| Class 4 | 246 | 2,033 | 245 | 44.90% | 110 / 94.4 | 10.92% | 1180 | 41 / 47.3 | -27.89% |
| Class 5 | 350 | 3,375 | 347 | 32.28% | 112 / 120.0 | -10.18% | 2121 | 87 / 80.7 | -1.69% |
| Class 6 | 220 | 1,888 | 218 | 45.41% | 99 / 83.6 | 15.25% | 1128 | 42 / 44.3 | -20.90% |
| Group 1 | 219 | 2,724 | 219 | 33.33% | 73 / 76.6 | -13.94% | 2029 | 63 / 69.3 | -4.30% |
| Group 2 | 288 | 3,149 | 288 | 35.42% | 102 / 100.4 | 1.92% | 2181 | 65 / 78.1 | -23.67% |
| Group 3 | 494 | 5,526 | 491 | 35.64% | 175 / 160.5 | 8.00% | 3801 | 126 / 138.8 | -31.49% |
| Handicap (grade unknown) | 23,007 | 223,164 | 22927 | 32.88% | 7538 / 7384.1 | -1.15% | 139415 | 5848 / 5888.3 | -6.79% |
| Listed | 648 | 7,188 | 646 | 31.42% | 203 / 212.9 | -11.01% | 4970 | 190 / 181.0 | 20.23% |
| Maiden | 12,109 | 117,805 | 12076 | 40.06% | 4838 / 4829.1 | -2.66% | 78567 | 2522 / 2517.4 | -9.02% |
| Other or unknown | 546 | 5,808 | 545 | 31.56% | 172 / 175.7 | -6.78% | 3858 | 147 / 147.7 | -9.37% |
| All | 47,886 | 463,883 | 47737 | 35.63% | 17009 / 16844.7 | -2.09% | 297192 | 11308 / 11348.5 | -7.03% |

Clear favourites were beaten by double-figure winners in 11,275 of 47,737 later-period races. Across classes, later-period favourites returned −2.09% (95% whole-day CI −3.37% to −0.80%) and all $10+ runners returned −7.03% (−9.79% to −4.30%). Class 4 favourites were +6.82% in development and +10.92% later, with both intervals crossing zero. Listed $10+ flipped from −13.94% to +20.23% (later CI −6.61% to +52.97%). Class 4 $10+ was negative in both periods, but this descriptive subgroup does not by itself justify a production exclusion. Base rates differ and these unadjusted subgroups confound odds, field size, venue and jurisdiction. All subgroup intervals are descriptive and unadjusted; no subgroup was picked or promoted by a nominal interval.

Compared de-margined BSP, one pooled recalibration exponent and fixed class-by-market interactions partially pooled toward the common exponent (penalty 100, minimum 200 development races per named group; sparse/other groups use pooled). Same races and inputs for each arm. Later-period log loss was 1.76400290 raw, **1.76397876 pooled** and **1.76402450 class-aware**. Difference +0.00004574 nats/race (paired 95% whole-day CI −0.00004174 to +0.00012999). Multiclass Brier was 0.76978409 pooled vs 0.76979677 class-aware. Class-aware delta was −0.00000764 in 2024, +0.00001058 in 2025 and +0.00015338 in 2026 through October. No repeatable class-calibration benefit. This is a test of class-specific market calibration, not an evaluation of new form interactions, Monty selection rules, or a class index.

## Frozen engine and prior research audit

The [55-field V6 input register](../operations/audit/Monty_V6_55_Feature_Register.csv) and [frozen artifact](../monty_v6/results/frozen_model.json) describe the full input inventory. Official selected model is linear_1.0, with 43 active numeric terms and 42 available missingness terms. Current benchmark's standardized coefficient is approximately −1.25e−18 and its indicator approximately −3.78e−19. More generally for a race-normalised additive linear model any term constant across the complete field cancels. Runner-specific benchmark change is different: scaled coefficient +0.00130153, missing indicator −0.00707810. Neither coefficient establishes incremental predictive usefulness. Do not infer no class effects from cancellation when features interact with class or vary across runners. V7 wrapper assigns provisional labels per race; no authoritative V7 class attribution was verified from the available entry point. Further V7 audit requires the exact fitted candidate/feature row contract and matched replay. No V6/V7 comparison on this cohort without score/feature evidence. IDEA-006 already reported market Brier lower in its 118 benchmark and 71 maiden matched frozen-V6 races; small and previously examined. IDEA-021 and FORM-01 did not demonstrate pooled form uplift. Neither establishes that all individual form-by-class interactions are null.

## Race-class predictive intelligence matrix

“Untested” means this class-by-factor comparison has not been executed here. Form includes prior finish, margins, consistency, last-start winners/beaten favourites, starts/wins, track/trip/going, rest, first-/second-up and class/distances. Connections includes trainer intent, trainer/jockey stats and changes, combinations and travel. Context includes weights, claims, barrier, gear/gelding, sectionals, pace, interference, pedigree and bias. Ticket factors include dominance, opposition, Ruffy Score, market moves/consensus and exotics. No verified historical selection/quote/settlement join for those policies was found in this replay. The available archive contains no quinella, trifecta or first-four settlements, so the approved $4 ladder is unchanged and untested by class.

| Race classification | Later races | Class calibration | Form | Connections | Context | Ticket factors |
| --- | ---: | --- | --- | --- | --- | --- |
| Maiden | 12109 | Inconclusive | Untested | Untested | Untested | Untested |
| Class 1 | 3441 | Inconclusive | Untested | Untested | Untested | Untested |
| Class 2 | 1271 | Inconclusive | Untested | Untested | Untested | Untested |
| Class 3 | 1301 | Inconclusive | Untested | Untested | Untested | Untested |
| Class 4 | 246 | Inconclusive | Untested | Untested | Untested | Untested |
| Class 5 | 350 | Inconclusive | Untested | Untested | Untested | Untested |
| Class 6 | 220 | Inconclusive | Untested | Untested | Untested | Untested |
| Restricted ratings | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 50–55 | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 56–60 | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 61–65 | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 66–70 | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 71–78 | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 79–85 | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| BM 86+ | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| Open handicap | Unverified | Unavailable | Untested | Untested | Untested | Untested |
| Listed | 648 | Inconclusive | Untested | Untested | Untested | Untested |
| Group 3 | 494 | Inconclusive | Untested | Untested | Untested | Untested |
| Group 2 | 288 | Inconclusive | Untested | Untested | Untested | Untested |
| Group 1 | 219 | Inconclusive | Untested | Untested | Untested | Untested |
| Handicap (grade unknown) | 23007 | Inconclusive | Untested | Untested | Untested | Untested |
| 2yo (class unknown) | 1145 | Inconclusive | Untested | Untested | Untested | Untested |
| 3yo (class unknown) | 2582 | Inconclusive | Untested | Untested | Untested | Untested |

## Ranked research and blockers

1. **Class relief × beaten favourite / prior opposition, IDEA-022 and IDEA-025.** High predictive relevance. Start only where exact published prior/current class, reliable authority identity and earlier result timestamps match. Compare class interactions to common slopes controlling for market probability, odds band, field size and jurisdiction. Give old null form findings new weight only if a prespecified interaction survives chronological and untouched prospective checks.
2. **Independent connections and earlier sectionals × verified class, FORM-02.** Run an outcome-free class-admission count first. Reuse the current freeze, identical cohorts and independent market/frozen-engine comparisons. Keep the exact primary procedure unchanged unless a separately frozen amendment is authorised. Shortlist at most a few evidence-supported terms and use hierarchical/shrunk deviations, day-clustered inference and Holm adjustment across named tests before interpreting results.
3. **Frozen V6/V7 and $4 ladder by class.** Join archived pre-race forecast manifests and compatible fixed quotes on one complete field. Use authorised historical exotic dividends only for settlement; without quote evidence report ranking/settlement diagnostics only. Track win, quinella, trifecta and first-four separately, compare on equal turnover, and leave policies unchanged.
4. **PRICE-01 classes and track tiers.** Coordinate with #562 on pre-outcome verification of dated labels and odds vintage, keeping class cuts exploratory and preserving the registered tests.

This is Cody's independent first-pass market diagnostic. Work's cross-archive class reconciliation and independent replication of any discovered form interaction remain pending. Exact benchmark groups, robust confounder-adjusted factor inference, independent prospective results, and matched frozen-engine/exotic measures remain unverified. No candidate weighting or class filter recommended.

## Reproduction and cost

Run [race_class_diagnostic.py](../operations/audit/race_class_diagnostic.py) with read-only SQLite and approved pinned FORM-01 helpers from [#595](https://github.com/Spankman/Monty-Racing/tree/bde090b0b9601d4eefd596887283b4e23919d52d/operations/audit) available on `PYTHONPATH`. Run [race_class_title_coverage.py](../operations/audit/race_class_title_coverage.py) with SQLite and the verified publisher-backup directory. Offline totals checked against race/runner strata, roughie bands and calibration/winner identities. A$0, zero provider credits. Only aggregate evidence is published. No deployment or V6/V7 changes.
