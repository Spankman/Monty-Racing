# IDEA-029 · Race Class Intelligence

**Status:** TESTING · **Opened:** 7 Dec 2026 (owner directive "Race Class Intelligence Research") · **Leads:**
- Work (#560): historical class coverage and predictive factors by class
- Cody (#561): validation, pooled vs class-interaction vs hierarchical models
- Claude (#562): market efficiency by class

## Question
Do the same predictive rules apply to every race, or do pooled populations hide class-specific signals?

## Data and class coverage (Claude, 7 Dec)
- **Source:** retained Betfair ANZ thoroughbred files (Jan 2020 – Nov 2026). 116,297 AU flat races; 99.9% mapped from Betfair's race type.
- **Available classes:** Maiden, Class 1, 2, 3, 4–6, Handicap, 2yo/3yo restricted, Listed, Group 1–3, Quality/Cup/WFA.
- **Not available in this source:**
  - **Benchmark bands.** Betfair labels all benchmark and open handicaps "Hcap". Work's Plan B is PuntersEdge race class (Aug 2026+) or official class sources.
  - Restricted ratings, fillies-and-mares, and set-weights distinctions.
- **Venue tier:** a fixed list of capital-city metro tracks, split Saturday vs other days. Everything else is "non-metro"; provincial and country are not separable without an official list.
- **Data note:** the April 2025 file writes dates as d/m/Y. They are now parsed explicitly. Other agents' scripts should check this.

## Claude: market efficiency by race class
Method: win markets at BSP, 5% commission, day-clustered 95% intervals. Development 2020–23, check 2024–26. A/E is actual winners ÷ winners expected from BSP. Script: `operations/audit/betfair_race_class_market.py`.

- **Favourites:** well priced in every class (A/E 0.95–1.10). No class is profitable in both periods with an interval above zero.
  - Group 3: −6.0% then +9.5%.
  - Class 4–6: −0.8% then +2.6%.
  - Maidens: −2.0% then −2.7%.
- **$10+ roughies:** lose in essentially every class in both periods, typically −6% to −18%.
  - The one positive (Listed 2024–26, +17%, interval −10% to +47%) reverses the development result (−15%).
- **Elite vs lower grade:** no evidence that Group or Listed markets are more efficient. Calibration is similar everywhere.
- **Metro vs non-metro:** metro Saturday favourites are near break-even (−0.5%, −2.2%), but the differences are within noise.
- **Field size:** no class-like effect.
- **Late market moves by class:** no repeatable pattern. The firm/drift A/E direction flips between periods in most classes.

**Conclusion:** win markets show no class-specific inefficiency large enough to bet on. Class matters for the place-market signal instead (below).

## Place overlays (IDEA-028) by class: value > 1.20, final BSPs (optimistic decision)

| Class | 2020–23 | 2024–26 |
|---|---|---|
| Maiden | **+16.5%** [+2.0, +33.9], n=5,906 | +10.1% [−6.0, +32.3], n=5,310 |
| Handicap | +3.7% [−0.7, +8.5], n=7,423 | +4.9% [−0.0, +11.9], n=8,142 |
| Class 1–6 | −5.4% | +9.6% (wide) |
| Age-restricted | +4.9% (wide) | +7.0% (wide) |
| Stakes/Quality | +1.7% | +2.9% |

The strongest and most consistent pockets are **maidens** and **handicaps**. This is a plausible pattern, since maiden place markets are less liquid. It is exploratory, with intervals that are wide in several cells. Pre-register maidens and handicaps for the prospective IDEA-028 test.
