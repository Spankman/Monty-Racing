# Priority form recovery · 30 November 2026

## Baseline and staged result

The authoritative [55-row register](https://github.com/Spankman/Monty-Racing/blob/4f6f07fd0c08da63ce953477d0a9d29ded498a42/operations/audit/FORM_FEATURE_AVAILABILITY_20261130.csv) retains the prior exact definitions, lookbacks, sparse ablation statistics and historical source notes, and adds both engines' frozen standardized coefficients (value and missingness), live provenance status and acquisition constraints. Model source: frozen V6 linear_1.0 on main and pinned V7 efc51abb1595ef1eb8417e2d4e0d591f6d3c9378. The current market log probability is a separate offset in both engines. Coefficients are model terms, not evidence of feature benefit.

Verified V6 audit denominator: 55 inputs, 43 active, 13 observed (30.2%), 30 missing. V7: 42 active numerical correction inputs, 12 observed, the same 30 missing; market offset is separate. The restored June 2025 feature matrix already exists and is historical, with 6,004 runners and only 492 complete active vectors per engine. It does not establish observed live coverage.

| Missing block | Count | Evidence needed for exact reconstruction |
| --- | ---: | --- |
| Retained starts, win rates and market residuals (all retained, trailing 365d, last 3, last 5) | 10 | Retained starts and results, matched full-market normalized probabilities for residuals |
| Track, distance band, track × distance, going residuals | 4 | Stable venue identity, official distance and going as published, complete settled markets |
| Jockey/trainer year and 90d, jockey × trainer, horse × jockey residuals | 6 | Stable dated identities and complete eligible populations and prior markets |
| Recency and distance movement | 6 | Exact prior retained start, prior distance, strictly prior local date |
| Benchmark, benchmark change, jockey and trainer changes | 4 | Explicit race class (not individual rating); compatible previous class and retained connections |

Staging maps only benchmark_class, using the frozen parser after the existing within-race number/name checks, matching explicit BM from both PuntersEdge views and ensuring the declaration's source timestamp is no later than capture. Conflicting, non-benchmark, missing or future data leave the feature missing. It neither asserts independent form verification nor increases provider calls. Tests verify the value reaches the normalized runner packet and preserves missing cases. One mapping is staged; zero of the 30 are newly live-verified. Potential completeness on a fully matched BM field rises from 13/43 to 14/43 (32.6%); race-level coverage on real live fields was not measured here.

Identical-race synthetic calculation with actual pinned coefficients showed zero probability change in each frozen engine: benchmark value and missingness are constant across a complete race and their logit shifts cancel. This mapping is useful for provenance and eventual benchmark change, not evidence of ranking uplift. Frozen artifacts were not modified. No new historic matched performance, strike, finishing-order, calibration, log-loss, win ROI, quinella ROI, trifecta ROI or ruffy estimate. Existing full-versus-sparse historical intervals do not establish market uplift.

## Compatible sources and boundaries

- Already acquired: use the pinned retained exchange/form archive and existing feature audit before new requests. Sparse later offers can reconstruct some market baselines but lack historical contextual provenance. The frozen retained-run definition is not the same as whole-career published totals.
- [PuntersEdge dated acceptances](https://puntersedge.online/developers/api-reference/racing-acceptances) is already acquired per board for 2 credits. Its prior official start date excludes trials, but cannot be substituted for the last retained start used in training until matched. The provider horse_ref is folded name; runner_ref is nomination-scoped. Require a reliable crosswalk; do not treat either as independently verified lifetime identity.
- [PuntersEdge horse form](https://puntersedge.online/developers/api-reference/racing-horses-form) and [horse runs](https://puntersedge.online/developers/api-reference/racing-horses-runs) are candidate 3-credit per-query sources, with incomplete dated trainer coverage and no guarantee of compatible market histories. Prefer cached/retained evidence; one per-horse query per card is not presumed economical. Full-field normalized market expectations cannot be recreated from isolated horse SPs.
- [Racing NSW](https://racing.racingnsw.com.au/FreeFields/Acceptances.aspx?Key=2026Nov30,NSW,Tamworth) and Racing Australia can independently corroborate exact fields, class and official histories where published. Public view access does not establish automated bulk-use/retention rights. Preserve publication as-of including race-time revisions and use explicit registration identity when available.
- [Betfair Basic](https://historicdata.betfair.com.au/) provides personal-use exchange history with coarse timing; test retained cohort completeness before new retrieval. It is neither named fixed-win book evidence nor a substitute for checkout and data-rights checks.

Next evidenced integration candidate is recency and distance from pinned as-of retained starts, using join-specific identity checks and exact frozen formulas. Report feature coverage per runner/race on matched records, compare the same races across market and sparse/restored V6/V7, and measure incremental results before considering deployment. No provider calls in this checkpoint. No changes to deployed engines, betting rules, #353/#354 or 2 December trial reconciliation.
