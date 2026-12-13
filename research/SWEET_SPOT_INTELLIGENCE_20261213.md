# Sweet Spot intelligence · 13 December 2026

Owner directive "Monty O'Brien presents — Sweet Spot Intelligence" (13 Dec). Assigned to Work and Cody; the owner reassigned it to Claude because both were out of credits. Research only: no production change, $0, no provider calls.

Script: `research/sweet_spot_intelligence.py`. Full aggregates: `research/results/sweet_spot_intelligence_20261213.json`.

## Data and method
* **Betfair public ANZ thoroughbred files, Jan 2020 – Oct 2026:** AU flat races only (no NZ, no jumps). 1,122,943 runners in 115,835 races. Races with dead heats or void markets are dropped.
* **Sealed hold-out respected.** Nothing from 1 Nov 2026 onwards is used.
* **Point in time.** Eligibility and ranking use the best back price at the scheduled jump. Returns are paid at that same price less 5% commission. BSP less 5% is a cross-check. No result or BSP is used to select a horse.
* **"Top-rated" means the market favourite.** Frozen V6 is the market price plus tiny adjustments (`V6_INPUT_AVAILABILITY_20261211.md`), and in the genuine V6 sample below its top-rated runner *is* the favourite in 94% of races.
* **Periods:** development 2020–2023, validation Jan 2024 – Oct 2026. The price bands come from the brief and were not tuned, so all figures are descriptive. The validation column shows whether a pattern held up; it does not confirm a tuned rule.
* **The prices are best case.** These are exchange prices at the jump. TAB fixed odds normally carry a bigger margin, so the same bets at TAB would do worse than shown.

## 1. Price bands, every runner ($1 level stakes, exchange price less 5%)

| Price band | Selections | Winners | Strike rate | Profit/Loss | ROI |
|---|---:|---:|---:|---:|---:|
| < $2 | 14,132 | 8,299 | 58.7% | −$377 | −2.7% |
| $2–$2.99 | 42,444 | 16,891 | 39.8% | −$1,344 | −3.2% |
| $3–$3.99 | 57,636 | 16,628 | 28.8% | −$2,109 | −3.7% |
| $4–$4.99 | 61,447 | 13,611 | 22.1% | −$3,527 | −5.7% |
| $5–$5.99 | 54,544 | 9,962 | 18.3% | −$2,799 | −5.1% |
| $6–$6.99 | 50,827 | 7,787 | 15.3% | −$3,264 | −6.4% |
| $7–$7.99 | 45,207 | 5,915 | 13.1% | −$3,449 | −7.6% |
| $8–$8.99 | 41,744 | 4,987 | 11.9% | −$1,791 | −4.3% |
| $9–$10 | 53,995 | 5,547 | 10.3% | −$3,181 | −5.9% |
| > $10 | 700,967 | 26,208 | 3.7% | −$76,551 | −10.9% |

**Every band loses.** Losses grow as the price gets longer, and $10+ is clearly the worst. Each band's 95% interval sits wholly below zero, and both periods agree. On its own, the $4–$10 range is not a profitable place to bet: it loses about 5–8%.

## 2. Favourites only (what Monty's top-rated pick usually is)

| Favourite's price | Selections | Strike rate | ROI | Development | Validation |
|---|---:|---:|---:|---:|---:|
| < $2 | 14,118 | 58.8% | −2.6% | −1.9% | −3.5% |
| $2–$2.99 | 39,846 | 40.1% | −3.0% | −2.9% | −3.3% |
| $3–$3.99 | 36,626 | 29.6% | −2.5% | −3.2% | −1.6% |
| $4–$4.99 | 18,266 | 23.3% | −2.6% | −4.1% | −0.5% |
| $5–$5.99 | 5,518 | 18.7% | −4.5% | −2.9% | −6.9% |
| $6–$6.99 | 1,197 | 18.7% | **+11.9%** | +6.6% | +20.4% |
| $7–$7.99 | 205 | 16.1% | +11.0% | −3.0% | +38.7% |

Favourites lose much less than the field (about −3% against −6%). Favourites at **$6–$6.99**, meaning wide-open races, made money in both periods. They are rare, though: about one every two days. With this many bands tested, a positive cell like that is quite likely to be chance. The 2020–2021 figures (−14%, −12%) and the wide interval (−1% to +24%) say treat it as a lead to test, not a rule.

## 3. Monty's Sweet Spot rule, replayed (favourites $4–$10, ranked nationally each day)

| Picks per day | Development ROI | Validation ROI | Validation strike rate |
|---|---:|---:|---:|
| Current rule (tied groups, ≥3) | −0.1% | **+2.4%** | 25.0% |
| Top 3 | −0.1% | +2.6% | 25.0% |
| Top 5 | −3.8% | −0.2% | 24.0% |
| Top 10 | −3.3% | −0.7% | 23.2% |
| All qualifiers | −3.2% | −0.7% | 22.4% |

* **Fewer is better, in both periods.** The current three-a-day rule beats five, ten and all. The top three are each day's shortest-priced favourites inside $4–$10, mostly around $4–$5.
* **It breaks even at exchange prices and is not a proven profit.** The validation interval is −3.6% to +9.3%. Longest losing run: 27. Worst drawdown: $103 at $1 a bet. At TAB fixed odds the margin would likely tip it into a small loss.

## 4. Segments (Sweet Spot favourites, 2020–Oct 2026)

* **Maidens** came out best at +2.6% (3,219 bets) and **metropolitan** meetings at +0.2%. Neither is significant.
* **Avoid Listed/Group races** (−9.5%) and **Tasmania** (−16.4%, the only segment clearly below zero).
* Field size and distance make little difference. Fields of 12–14 and races of 1200m or less were the least bad.

## 5. Genuine frozen V6 vs the market (1,772 races, May–Jun 2025)
* V6's top-rated runner is the favourite in **94%** of races.
* V6 top-rated in $4–$10: 379 bets, −5.5%. The favourite in $4–$10 in the same races: 373 bets, −10.2%. All V6 top-rated runners: −4.8%; all favourites: −5.4%.
* That's a slight lean to V6, but the sample is small and the intervals (about ±20%) cover zero. **No evidence Monty beats the market** within the Sweet Spot.

## 6. What this could not test
* **Methods C, D and G (expected value, model edge over the market, form-enhanced) and the winning-characteristics list** (form, trainer intent, jockey/trainer, class/distance change, barrier/weight, going, gear, sectionals, breeding, Kash). These need historical form and connections data matched to each race. The Betfair files don't have it, and V6's live inputs for most of these are empty. Work's FORM test (PuntersEdge backfill, under FORM_TEST_PREREG) is the route for these.
* **A full V6 replay over 2020–2026.** V6 needs jockey, trainer, barrier and going for every runner, which these files don't carry. The 94% agreement means the favourite replay above is a close stand-in.

## Answers to the brief
* **Strongest Sweet Spot range:** none is profitable across all runners. Among favourites, $4–$4.99 loses least of the common bands. **$6–$6.99 favourites were positive in both periods but are rare and unproven.**
* **Best selection method:** the current rule (three a day, shortest $4–$10 favourites). Taking more picks lowered returns in both periods.
* **Profitable on unseen races?** Validation +2.4% at exchange prices, with an interval spanning zero. Not proven, and likely slightly negative at TAB prices.
* **Does Monty beat comparable market picks?** Not on the evidence: V6 ≈ market, and the small genuine sample doesn't show an edge.
* **Most promising leads (unproven, to test going forward only):** (1) favourites priced $6–$7.99, (2) Sweet Spot in maidens, (3) dropping Listed/Group and Tasmanian races from the Sweet Spot.

## Proposed prospective check (pre-registered now, before any future result is seen)
From the first race after this record is merged, without opening the sealed 1 Nov 2026+ hold-out: track the three leads above as labelled research columns on the existing scorecard. Settle at the published TAB slip price and at BSP less 5%. Review after 300 qualifying bets per lead, or on 31 Mar 2027, whichever comes first. A lead passes only if ROI at TAB prices is above zero and its 95% day-bootstrap interval excludes −5%. No production change without owner approval.
