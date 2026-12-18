# Predictive intelligence • 18 December 2026

Work and Cody only. Branch base f7a8d36ae0b9c1907e019073ecfd02ded6235033 on main for AGENTS, master handover, plan, research library, README, operations README, selection and betting rules. Owner directive governs. Work owns the two statistical contrasts. Cody's existing source checks remain upstream. No new collection, Actions, live hooks or engine changes. Local synthetic checks only during operational protection. Stop if production capacity or reserve is at risk.

## Priority 1 • Form Momentum (IDEA-023 extension)

Does recent improvement add information over a horse's recent average and the market? Use confirmed Australian thoroughbred starters with a unique stable identity, complete chronological start history and a pre-race active roster. Use the latest four starts within 365 days strictly before race day, no skipping missing finishes. Require verified result availability strictly before target day. Exclude ambiguous days, dead heats without exact rank, incomplete histories and unknown field sizes. Use local calendar dates. Score each finish as (starters − finish)/(starters − 1). Level L is the four-run mean. M is mean of latest two minus mean of earlier two, from −1 to +1. This is relative finishing position, with no market or class adjustment. Compare a fixed probability forecast proportional to p × exp(L + M) to p × exp(L), with p the normalised inverse win BSP. BSP is an evaluation benchmark only. Also compare both to p. No penalty fitting or revival of the parked blend.

## Priority 2 • Race Predictability

Does separation in recent form improve the estimated probability that the form leader wins? Rank by (L + M)/2. Index R = 100 × (first − second), clipped to [0,100]. Pre-test scale correction on 18 Dec — the score is 0.75 × recent mean minus 0.25 × earlier mean, so the maximum gap is one. Ties score zero and receive no adjustment. This measures separation, not a calibrated percentage. At evaluation only, multiply the unique leader's market weight by exp(R/100) and renormalise the field. Compare full-field winner log loss to p. Show form leader actual vs expected wins by fixed R bands [0,10), [10,25), [25,100] and market favourite probability below/above 0.40. Report tied fields separately. A high hit rate alone is insufficient.

## Shared evaluation lock

No real test yet. Use only permitted retained development data, 2020–22, including history within that window. No validation, sealed or live dates. Confirm race/runner links, scratches, history completeness and availability before any evaluation. Count exclusions by reason, annual runner and complete-field coverage, differential missingness by winner status after feature freeze. Use identical complete fields with positive finite BSP above 1 and one official winner for all comparisons. Never infer unplaced ranks. Krok missingness may rule this out. Report coverage before considering inference. No inference under 500 races or 60 distinct race dates.

Primary differences are paired mean race log loss (challenger minus comparator), 10,000 Brisbane race-day bootstrap replicates, seed 20261218. Require upper two-sided 97.5% interval below zero per comparison (Bonferroni for two) and improvement over market for further research only. Report Brier, top-pick strike, A/E, level-stake win ROI net of 7% on profits, cumulative peak-to-trough drawdown, descriptive 95% day intervals, field size, class and going. No betting recommendation or production eligibility from development. No tuning on 2023. Require a separate owner decision for confirmation.

## Existing programmes • no parallel tests

3. Favourite Failure → IDEA-022. Describe failure by separation and favourite momentum only after a separate ledger entry. Preserve F3 standalone KILL. No rerun of 2023.
4. Pace Conflict → existing speed-map/track-bias work. Count likely leaders using only archived pre-start maps or prior calls. Missing maps are unknown. Await coverage and timing evidence from existing sectional work.
5. Stewards → existing Study 7 S1–S7 on research/trainer-intent-20261216. Seven-day primary gap, three and fourteen descriptive only. Victim or qualifying own action only. Exclude cause and unclear. No joins before coverage clearance.
6. Consensus → IDEA-007 and Astra pilot. Count distinct timely independent panels, deduplicate syndicated picks, distinguish missing feed from disagreement and measure incremental information conditional on market. Await verified archived tips and timestamps. Leave operational weighting unchanged.
