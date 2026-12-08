# Cross-meeting predictive intelligence audit · 8 Dec 2026 (Claude, for Work #560)

Trigger: RMA #627 had three V6 best bets, all at one meeting (Cairns), with 18 of 29 races assessed.
Data: retained private forecasts, 27 Nov – 8 Dec (1,125 race assessments), and the private scorecard (741 rows). **Aggregates only**: licensed prices and runner names stay private. No provider calls; $0.

## 1. Why one meeting dominated today
Best bets are ranked by V6 win probability, under the approved rule. Today's three highest top-runner probabilities (0.55–0.58) were all odds-on favourites in **5–7 runner fields** at the same meeting. The next best elsewhere was 0.49. The ranking is mechanical: shortest favourites in small fields rise to the top wherever they are.

Coverage was also incomplete, with 11 races unassessed. That could change *which* races qualify, but not the mechanism.

## 2. Is there a meeting bias? No. It is a market/favourite effect.
**V6 is almost entirely the market.**
- Today: model vs normalised market probability correlation **0.996**. Mean |model − market| is **0.6 points** (max 4.2). The top pick is the market favourite in **15 of 18** races.
- Over 1,125 retained race assessments: top pick = favourite **95.5%**. Mean |model − market| **0.4 points** (95th percentile 1.6).

**Concentration recurs whenever short favourites cluster.** Most best-bet races at one meeting, by day: 3/7 (2 Dec), 4/14 (4 Dec), 3/5 (7 Dec), 3/3 (8 Dec).

**Feature coverage is similar across meetings** (0.58–0.65 today). One top pick had 0.38. The form adjustments are too small to tilt rankings toward any meeting.

**Best-bet race favourites:** 25/58 won (43.1%), −15% ROI at level stakes, per the scorecard. Small sample.

## 3. Independent intelligence
Inside V6 there is essentially none beyond price. This agrees with earlier evidence: FORM-01 null, Kash adds nothing beyond BSP (#560), and IDEA-029 found no class-specific win-market inefficiency. The only retrospective edge so far is **structural**: IDEA-028 place overlays, +6–7% at BSP. It is now pre-registered as PLACE-01.

## 4. Probabilities are not comparable across field sizes
A 0.58 favourite in a 5-runner race and a 0.36 favourite in a 12-runner race are not "better" and "worse" best bets in any value sense. Ranking by raw probability systematically prefers small fields and short prices. That is the likeliest winner, not the best financial value. The owner's question separates those, and so should the ranking.

## 5. Recommendations (ranked by evidence; research only, no rule change)
1. **Keep the rule. Add a field-size and market-adjusted dominance view as research:** probability gap to second, the favourite's probability relative to the field-size baseline, and margin over the market. Report it beside the official ranking. This is the Best Bet Dominance Index work in #260.
2. **Put independent-signal effort where evidence exists:** PLACE-01 (place overlays) and Kash-vs-Monty (IDEA-030). Win-market form features have repeatedly tested null.
3. **Measure concentration prospectively.** Each day, record the meeting share of best bets vs that meeting's share of assessed races, and settle by meeting in the scorecard. **Do not spread selections artificially** (owner rule).
4. **Calibration by meeting, class, field size and odds band** needs full-field results, not just picks. Use the retained Betfair archive (IDEA-029 data) rather than new provider calls.

**No research weights or calibration changes are proposed.** The evidence shows V6 ≈ market, so recalibrating V6 means recalibrating the market. That is IDEA-028/029 territory.

## 6. Limitations
- 12 days of retained forecasts.
- Scorecard outcomes cover selections only.
- Today's coverage was partial (P0 fix in #624–#626).
- Exotic and roughie results are tracked separately in the scorecard.
