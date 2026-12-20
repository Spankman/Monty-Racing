# Monty research library — initial evidence register

## 20 December 2026 • Form Momentum and Race Predictability

[Coverage and evidence](research/ASTRA_COVERAGE_20261220.md) · [preregistration](research/PREREG_ASTRA_20261220.md) · tested code af35a4995bc9a1b3948956e21b0475697adfaccd. 36 synthetic tests passed twice. Earlier 2020–22 matching had 31,779 fully linked fields of 51,016. Final eligibility unmeasured. A1, A2, B4 and B2 await independently pinned prior-start snapshots and confirmed isolated capacity. No outcome access, dispatch, spend or promotion.


## 14 December 2026 · Sweet Spot benchmark evidence

[Sweet Spot matched comparison](research/SWEET_SPOT_MATCHED_EVIDENCE_20261214.md). Existing #727 aggregates were independently reconciled. Both top-ranked arms picked 616/1,772 winners; the separately filtered price-band rows are not a paired contrast. Keep scheduled-off replay separate from published morning execution. No new model fit or holdout access.

## 13 December 2026 · Sweet Spot and SRM

[Owner directive, 13 December 2026](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7660958989). Track Sweet Spot, roughie and individual wins, and requested exotics separately from SRM finishing positions. Preserve historical records under their original policy. The [SRM finishing-position audit](https://github.com/Spankman/Monty-Racing/blob/ab52ed528997d50b5d114e7ac04cf86e3d0c869c/research/SRM_FINISHING_POSITION_AUDIT_20261213.md) remains research-only. Work continues the chronological Sweet Spot, roughie, place and independent-form studies.
25 November 2026. Research only; no profitability claim or model promotion. Access status below reflects retrieved excerpts/abstracts, not exhaustive full-paper review.

## Sources and actionable hypotheses
- Benter (1994), https://gwern.net/doc/statistics/decision/1994-benter.pdf — PDF excerpts reviewed. Fit race-normalised probabilities proportional to exp(a log(p_form) + b log(p_market)); estimate combination on out-of-fold form predictions. Compare incremental log likelihood over market alone. His reported example shows expert consensus added much less than independent form, despite similar standalone performance. Test expert signals for incremental value, not popularity.
- Bolton & Chapman (1986), https://doi.org/10.1287/mnsc.32.8.1040 — abstract reviewed; full PDF located at https://www.fsb.miamioh.edu/lij14/411_read_horse.pdf. Race-grouped multinomial logit and rank information; holdout evaluation.
- West & Kazakov (2024), https://doi.org/10.5750/jpm.v18i1.2093 — abstract reviewed in current session. Australian partial least squares approach to correlated variables and class imbalance; reproduce methodology after full-text review. Reported returns are not independently validated.
- Sung & Johnson, https://doi.org/10.5750/jpm.v1i1.419 — abstract reviewed. Compare one-stage and two-stage conditional logit.
- Lessmann, Sung & Johnson, https://doi.org/10.5750/jpm.v1i3.427 — abstract/PDF excerpts reviewed. Evaluate top-rank metrics rather than treating every finishing position equally.
- Lessmann, Sung & Johnson (2010), https://doi.org/10.1016/j.ijforecast.2009.12.013 — abstract reviewed. Compare race-aware random forests and conditional logit; model relative opponent strength.
- Outstanding: locate and verify Silverman/Suchard regularised conditional logit and Sugiura 2026 feature and uncertainty studies; complete full-text reads of all above, noting access limitations. No paid access without approval.

## Research-first workflow
Before coding, inventory existing Monty features and methods; search literature and licensed reusable libraries; record overlap, implementation/licence suitability and incremental hypothesis. Do not copy unlicensed code or redistribute papers. Reuse shared datasets and automated evaluation, and stop weak approaches early.
Benchmark ladder: uniform, margin-normalised market at identical decision timestamp, existing V6/V7, race-grouped regularised logit, Benter two-stage, PLS, then more complex race-aware ranking models only if justified. Compare adjusted speed, hidden form, recent trainer/jockey performance with shrinkage, feature redundancy, uncertainty, pedigree, gear, bias and trainer intent via ablations.
Use chronological nested validation grouped by race, identical eligible fields, untouched final holdout and frozen prospective paper forecasts. Record log loss, Brier, calibration by odds band, top-k ranking, realistic net ROI with deductions and commissions, uncertainty intervals clustered by meeting/day, drawdown, sample size and closing-price comparison (diagnostic only). Closing odds must not leak into earlier forecasts. Test rank/exotic probabilities separately and enforce coherent race probabilities. Account for multiple comparisons and selection bias; publish negative results.
Research must not block live operations. V6 official/frozen, V7 research-only. No subscriptions, merge, deployment, wagering or promotion without owner approval.

## Experiment records
Give each run a stable reference and link its reproducible evidence here, with status (successful, null, negative or blocked), research question, source access limits, exact code commit, data dates and hashes, as-of cutoff, chronological split and held-out period, baseline definitions, run instructions and reported outcomes and uncertainty. Record how a method differs from the published one and distinguish replay, retrospective validation and prospective settlement.

Existing evidence reviewed for the 26 November protocol update: [historical performance and feature ablation](https://github.com/Spankman/Monty-Racing/blob/84689048a374f2af824da77057623d20809f6baa/operations/audit/HISTORICAL_PERFORMANCE_2026-11-25.md) and the [PuntersEdge trial handover](https://github.com/Spankman/Monty-Racing/blob/84689048a374f2af824da77057623d20809f6baa/operations/audit/PUNTERSEDGE_TRIAL_HANDOVER_2026-11-26.md). The historical study found insufficient evidence of a market advantage, and the trial handover reported setup and preregistration, with acceptance pending. The protocol update produced no new modelling result.

## Second literature review — 25 November 2026
Sources reviewed to the extent accessible; not an exhaustive reading or independent replication.
- Smith & Vaughan Williams (2010), https://doi.org/10.1016/j.ijforecast.2009.12.014 — abstract and article excerpts: favourite-longshot bias varied over ten UK seasons. Test calibration by Australian decision-time odds bands, class, provider and period; report counts and uncertainty rather than importing UK coefficients.
- Clarke, Kovalchik & Ingram (2017), https://doi.org/10.11648/j.ajss.20170506.12 — PDF abstract/introduction reviewed: compare proportional, power and Shin de-vig on same complete bookmaker fields. Power solves sum((1/odds)^k)=1. Fit/compare on chronological data; separate margin-adjusted market probability from actual offered-price break-even. Low-cost experiment using existing odds.
- Spence et al. (2012), https://pmc.ncbi.nlm.nih.gov/articles/PMC3391435/ — methods/results/discussion excerpts reviewed: pacing and drafting associations across 44,803 starts, 3,357 UK races. Test sectionals, race-pace interactions and wide/no-cover indicators only where observed; do not infer drafting from finish rank. Associations are not causal proof or betting edge.
- Benter (1994), https://ryansbrill.com/pdf/statistics_in_sports_papers/Horse_Race_Betting_Benter1994.pdf — factor-development section reviewed: residual performance by distance and uncertainty adjustment. Test cross-fitted residual suitability for distance, going, course, fitness and connections with shrinkage; all historic predictions and aggregates strictly as-of. Avoid using outcome of target race.
- Lessmann et al. (2010), https://doi.org/10.1016/j.ijforecast.2009.12.013 — abstract and accessible article sections: race-aware random forest evaluated on 1,000 HK races. Audit field-relative variables and compare simple grouped logit before complex alternatives.
- Silverman & Suchard (2013), https://doi.org/10.5750/jpm.v7i1.595 — journal abstract paywalled; free dissertation chapter located and excerpt reviewed: https://escholarship.org/content/qt9tm6w0rp/qt9tm6w0rp_noSplash_490c4af635510cf20ca3a62a7156f5d4.pdf?t=n0kjxz . Test standard regularisation before profit-target tuning; avoid importing random split methodology, require temporal nested tests and untouched prospective forecasts.
- Sugiura (2026), https://doi.org/10.3389/frai.2026.1896192 — abstract/introduction reviewed: independent test 4,556 races; matched simpler model win AUC 0.7543 vs augmented 0.7293 (0.7224 is lower CI, not point estimate). Place AUC 0.7513 vs 0.7164. No proof that all domain knowledge is harmful; perform matched feature-block ablations and race-cluster uncertainty estimation. No demonstrated betting profitability from AUC.
Prioritise existing-code audit and low-cost market-calibration experiments before costly feature acquisition. Consolidate into existing benchmark programme; no new standalone pipelines unless justified. No change to V6/V7, no spend, no merge.

## Roughies 240 experiment record — 26 November 2026

Stable reference: `RUFFIES-240-20261126`. Status: null/negative predictive evidence; reporting repair tested; full original-run reconstruction and genuine fixed-win walk-forward blocked.

- Question: do frozen V6/V7 add independent longshot information, and do reporting filters hide usable research diagnostics?
- Exact code: draft241 `cd775dc07a0a716ecb47a6e4db934c5fb451a72a`, based on draft231 `0df55dccd230b69bba8e0be5f8d8ef9462f5c388`.
- Method: unchanged race-conditional market-offset V6/V7, matched normalised inverse-price market control, correction-strength/temperature sensitivities without fitting. This is not an independent form model or a replication of Benter's fitted two-stage combination. No research pickle loaded.
- Data: 584 races/6,004 runners, 1–15 June 2025, original full inputs and previously examined V7 fold3 test; 5,512 races/53,470 runners, June and August–October 2026, sparse inputs evaluated chronologically after model/calibration cutoffs. Exact source pins and frozen matrix hashes are linked below. Settlement-only place labels never enter predictors. May/July 2026 remain quarantined.
- Findings: original full-input loss improvements have day-bootstrap intervals crossing zero. Later sparse V6 equals market; V7 temperature worsens loss by 0.00192359, 95% day-block interval [+0.00068556,+0.00306872], without rank changes. Relaxed probability-floor simulations add losing/inconclusive cohorts. No new weighting or threshold activation justified.
- Current-run limitation: requests236–239 share one forecast; raw watch lists were empty before rendering. 121 V6/118 V7 scored runner records were discarded. Do not invent missing identities/probabilities or substitute another provider/time.
- Historical limits: exchange scheduled-off proxies, not verified named-bookmaker fixed-win history or fills. Original contextual publication vintage is not independently established. Earlier-fold trained records unavailable; no expanding-window refit claim. No eligible timestamped expert archive for genuine90/10 comparison.
- Validation: 200 operational checks (18 new), 158 runner and 13 frozen/replay checks passed (overlapping suites), all55V6hashes/pinnedV7 unchanged. [Exact-head operational CI](https://github.com/Spankman/Monty-Racing/actions/runs/45720854175), [runner/V7 CI](https://github.com/Spankman/Monty-Racing/actions/runs/45720854531). Zero new provider calls/credits; PE trial unchanged.
- [Reproducible report](https://github.com/Spankman/Monty-Racing/blob/cd775dc07a0a716ecb47a6e4db934c5fb451a72a/operations/audit/RUFFIE_AUDIT_2026-11-26.md) and [results/provenance](https://github.com/Spankman/Monty-Racing/tree/cd775dc07a0a716ecb47a6e4db934c5fb451a72a/operations/audit/roughies_240_results) include four odds bands, calibration, class/going/distance strata, place-label coverage, 2000 day-bootstrap intervals and rare-winner stress. Reproduction: `PYTHONPATH=monty_v6 python -m operations.audit.roughies_240 history --months PRIVATE_PINNED_MONTHS --v7 PINNED_V7_CHECKOUT --output PRIVATE_OUTPUT`, with existing runner dependencies and unchanged original artifacts restored.

This entry indexes completed work; this documentation reconciliation ran no new experiment. Do not repeat unchanged investigations without a specific new hypothesis/data/blocker. Full academic replications remain pending applicable source/data prerequisites.

## Independent fundamentals AU — 26 November 2026

`FUNDAMENTALS-AU-20261126` · Positive standalone improvement, null incremental edge, negative comparative blend results, and blocked fixed-win/independent prospective confirmation. [Draft #242](https://github.com/Spankman/Monty-Racing/pull/242), exact research head `ad47142f9b824d74d05d30cdc467a416ad987229` atop #241 `cd775dc07a0a716ecb47a6e4db934c5fb451a72a`.

- Reproduced race-grouped conditional likelihood, Benter's fitted two-stage functional form, and Harville top-two/top-three conditional marginals on Monty's Australian archive. Reproduction scope, verified research citations and deviations are in the [research report](https://github.com/Spankman/Monty-Racing/blob/ad47142f9b824d74d05d30cdc467a416ad987229/operations/audit/FUNDAMENTAL_RESEARCH_2026-11-26.md). PLS-inspired and gradient-boosted extensions are not exact replications. The West–Kazakov publisher record is available and the full PDF remains unavailable in this review.
- Four strictly chronological fit/calibration/test folds, 4,129 test races. Prior-start and role history improved standalone log loss from 2.242017 to 2.158321. The extended blend 1.760875 did not beat calibrated market 1.760747 (+0.000128, 95% day-bootstrap interval −0.000930 to +0.001177). Basic and adaptive blends and boosted combination lost to calibrated market on this sample.
- No roughie band demonstrated robust positive proxy ROI. June comparison against frozen V6/V7 reuses a previously exposed test. No named-bookmaker fixed-win or prospective evidence. Do not combine this 2025 study with the 5,512-race 2026 sparse comparison as if populations matched.
- [Full aggregate evidence](https://github.com/Spankman/Monty-Racing/blob/ad47142f9b824d74d05d30cdc467a416ad987229/operations/audit/FUNDAMENTAL_STUDY_RESULTS_2026-11-26.json) records exact input hashes, software, fold dates, calibration, market/place diagnostics, fees and rare-winner sensitivity. Four new and 18 inherited checks passed, and the report rerun was byte-identical. No live provider credits. Keep #235 isolated and V6/V7 frozen under the existing rules.

## Inference evidence engineering — 26 November 2026

`INFERENCE-EVIDENCE-20261126` · SUCCESS staged evidence mechanics and synthetic-input frozen replay; NULL historical recovery; BLOCKED licensed live activation. [Draft #243](https://github.com/Spankman/Monty-Racing/pull/243), `19f6eede08d71349484fd4594d4c18262d68a3ad` atop #241. No new fitting or performance experiment. Existing Benter/conditional-logit/calibration references and Work #242 findings were reviewed; no duplicated academic replication claimed.

The private consumer exposes complete actual inputs, frozen preprocessing, linear terms, probabilities, weighting, market/normalisation/calibration decomposition and missing-feature cancellation, with strict earlier-data research contracts. Conditional model contributions are not independent form probabilities. Success validates retention/replay mechanics only, not independent predictive uplift. The 236–239 original shared snapshot and121/118missing runner records were not recovered; archived truncated output is insufficient. [Evidence, scope and blockers](https://github.com/Spankman/Monty-Racing/blob/19f6eede08d71349484fd4594d4c18262d68a3ad/operations/audit/INFERENCE_EVIDENCE_HANDOVER_2026-11-26.md). Retention rights and durable key custody remain open; no provider credits, activation or trial changes.

### Final engineering acceptance checkpoint — 26 November 2026

Draft #243 final tested head `112703369ad8386df50801627b02b2c656092cf2`: all four CI checks green, 225 operational/158 runner/13 frozen local tests, 25 new contract checks. Native connector artifact download + authenticated private replay verified 24 files/7 declarations/12 scores/both 55-feature matrices, max probability error 1.0061396160665481e-16. [Exact receipt and CI proof](operations/audit/evidence_retention_acceptance_20261126). Synthetic inputs, genuine unchanged frozen engines; zero provider calls, not live acceptance. Historical originals remain missing and licensing/key custody/live PE wrapper approval blockers remain open. Production and trial unchanged.

## Historical source coverage and independent ablation — 26 November 2026

`AU-HISTORICAL-BLOCKS-20261126`, [draft #244](https://github.com/Spankman/Monty-Racing/pull/244) `29239357579422148091a3320401d5e0572d774c` atop #242 `ad47142f9b824d74d05d30cdc467a416ad987229`, with #243 `112703369ad8386df50801627b02b2c656092cf2` pinned for the interface. Positive historical standalone trainer/jockey signal, null incremental blend evidence, negative added context comparisons and blocked strict validation. 4,129 already-examined chronological test races. The full blend (1.761060) and adaptive variant (1.760882) did not beat calibrated market (1.760747). No single removal improved the blend with a pointwise interval excluding zero. 24 targeted local checks and byte-identical rerun.

West & Kazakov (2024) full publisher paper [recovered](https://www.ubplj.org/index.php/jpm/article/download/2093/1839/7190), DOI [10.5750/jpm.v18i1.2093](https://doi.org/10.5750/jpm.v18i1.2093). Its logistic PLSGLR, 22 inputs, winner resampling and July 2020 chronological boundary are documented. The new eight-component PLS/logistic adaptation scored 1.761048 combined; it is not exact PLSGLR reproduction. Benter/conditional-logit and Harville methods from #242 remain the earlier reproduced functional benchmarks. Exact original PLS dataset, variables, method and price/execution semantics remain open.

The [recovery handover](https://github.com/Spankman/Monty-Racing/blob/29239357579422148091a3320401d5e0572d774c/operations/audit/HISTORICAL_RECOVERY_HANDOVER_2026-11-26.md) has commands, source links, input hashes, identity/availability limits and 79 feature/identity records across 17 source categories. Preserve all negative and blocked outcomes. The 2027 Queensland test is registered with outcomes still unopened, candidate freeze and data prerequisites pending. No live API credits or production/trial changes.

## Evidence readiness integration — 26 November 2026

`EVIDENCE-READINESS-20261126`: engineering validation only, no new model experiment. Successful offline checkpoint/original-response/private-delivery contracts; live/private-iPhone acceptance blocked pending rights/key/access approvals. [Master index](MONTY_MASTER_HANDOVER.md), [integration assessment](operations/governance/INTEGRATION_READINESS_2026-11-26.md). Work #242 findings remain unchanged; use verified packet arrays and authority registration/as-of/outcome joins. No new training, threshold/weight activation, live credits or trial modification.


## Operational consolidation staging — 26 November 2026

[Evidence and task register](operations/audit/consolidation_20261126/REPORT.md): decoder/wrong-page authority failures reproduced; separate scratching-source acquisition and batch deduplication staged; settlement repeat/conflict integrity repaired. No absent scratching entry is treated as nil. NSW/WA lawful authority interfaces, independent complete books and strict as-of history remain blocked data dependencies for Work. Active trial and frozen engines unchanged; no paid provider calls, merge or deployment. Reviewed canonical PR234 at3d113582d756edb4edf193b34f308c37517168da. This engineering note supplements the canonical Plan, not a new research programme.


## P0 urgent operational recovery — 27 November 2026

Owner priority supersedes discretionary model work: reliable daily operations, PE primary explicitly authorised, no V8/refit/threshold weakening. Single register [issue260](https://github.com/Spankman/Monty-Racing/issues/260), staged [PR262](https://github.com/Spankman/Monty-Racing/pull/262). [Complete recovery evidence/checklist](operations/recovery/RECOVERY_2026-11-27.md). Production #256–259 correctly shared one Krok capture; PS each included96runner entries but misleading COMPLETED_NO_BET labels. Candidate integrates existing classification repairs, PE allowance/discovery/omissions, provider-bound reuse, one strongest existing-gate roughie and legend. Live run45922818202 at035b1858c0acdfd811605a317678a8f5a4beb323 scored9races through both frozen engines in12.27s;42/63board entries failed quote-clock tests. Detailed delivery remains blocked by public-price rights/private retrieval. Additional free RQ CairnsR4 pilot verifies8declarations/6active/2SCR after mixed-case PDF-heading repair. No matched fresh book/history/value approval, official bets or full acceptance. Code based on #250/#245, not a competing architecture. Work: permitted authority/operator/as-of evidence; Codex: runtime integration. Active trial code/protocol untouched; due11:30 marker launched once as authorised, run45922957288. No merge/deploy/purchase/model or permission change.


## Owner-private delivery integration — 27 November2026

Issue260/PR262 remain canonical. Reconciled concurrent4171885/e11f85c source updates without force pushing; retained one provider join, per-race clock and combined renderer. [Private delivery implementation/setup](operations/recovery/PRIVATE_DELIVERY.md) uses existing owner-only Monty-Private-Archive and native connector, not new infrastructure. Personal PE terms3.4/8.1/8.4 support derived private tickets; public price display/raw research retention remain distinct. Native connector receipt read passed. Hosted archive credential probe45924499300 returned404; secret-list read403. Owner was asked only to configure scoped MONTY_PRIVATE_RESULTS_TOKEN via GitHub UI; no credential requested in chat, no secret/permission mutation. Private publisher/receipt/view/model/scope/expiry/C guards are staged and tested; live authentication now gates provider consumption. No claim of full private ticket delivery until actual command receipts and iPhone retrieval pass. Published freshness contract explains slower card polls; unchanged-price archive audit24/24pairsadvancedpoll, zero new provider calls. Reused verified27-race live report rather than duplicate capture. Frozen55artifacts/V7,300seconds,$4rules and trial unchanged; no merge/deploy, subscription or wager.


## Private command acceptance — 27 November 2026

[Verified command/receipt report](operations/recovery/PRIVATE_COMMAND_ACCEPTANCE_20261127.md), tested code `ab480c4b4fb8ad5f466b26ad86e853d36e6ff1c3`, hosted run45931603064: owner-configured private writer and read-back now work. The earlier404 was an invalid trailing-slash repository endpoint, not proved token denial. Eleven real closed/namespaced staged requests264–274 completed through existing worker, two PE captures,17daily/1single races scored by both frozen engines; private ChatGPT connector retrieved hash-matching fresh slips. C: pending/completed GET-only, real expired check withheld all tickets. All55 V6 hashes unchanged; CI operational/offline passed exact code. No current prices are published in this report. Independent authority/operator/history/value approval still DATA BLOCKED, raw evidence retention NOT_CONFIGURED, full-day TAB reconciliation and ordinary production open-issue/fresh-chat/iPhone/unattended acceptance still outstanding. No merge/activation or trial change; one register remains issue260.


## Operational follow-up — 29 November 2026

[Source-bound review and acceptance limits](operations/recovery/FOLLOWUP_20261129.md): production313–316 still run623d46b because262 is draft/unmerged, not a proven PE fallback defect. Shared Krok capture scored28races; all lack independent authority/history/value/full named-book approval. Read-only C316 returned EXPIRED/no ticket using4GET/0writes/0provider calls. Current free TAB page supplies no server-rendered race data. RQ calendar distinguishes SCST turf from abandoned SCPT; post-jump SCST R7 declaration/scratching parse20/9 but unresolved emergencies, so no retrospective admission. Minimal current-header abandonment guard and regressions staged;273operational/52targeted passed,55frozen hashes unchanged. No new provider credits, ordinary Krok requests, merge/activation, model/rule or trial change. Ordinary PE issue-event and physical iPhone acceptance remain pending approved default-branch integration and genuinely fresh independent evidence. Work owns source reconciliation; Codex owns staged runtime/private delivery.

## PuntersEdge Hobby checkpoint · 30 November 2026

PuntersEdge publicly lists Hobby at 7,500 credits/month and 60 requests/minute, with live racing, results, form and racing price-history endpoints. Its freshness guide distinguishes paid response build age (up to 20 seconds) from underlying quote observation age (card typically refreshed about every 15 minutes; live tier inside three hours, varying by book). A paid response cache improvement does not establish fresh TAB quotes. Compare matched actual poll timestamps and record missing data; isolate plan, tier, time to jump, book and field identity. Sources: https://puntersedge.online/api/pricing?plan=hobby and https://puntersedge.online/developers/freshness. No measured paid improvement in this checkpoint.

## Parallel reliability and predictive research · 30 November 2026

See the [Master Handover](MONTY_MASTER_HANDOVER.md#parallel-reliability-and-predictive-research--30-november-2026) for the production coverage reconciliation, queue repair, research priorities and independent V8 evidence. The preserved V8 specimen has no working scorer, so no predictive or latency benefit is established.

Owner decision, 30 November: V8 review and development are parked and V9 architecture is deferred. V8 was removed by the owner on 17 Dec 2026 (see [ARCHIVE_REGISTER.md](ARCHIVE_REGISTER.md)). The [focused checkpoint](MONTY_MASTER_HANDOVER.md#parallel-reliability-and-predictive-research--30-november-2026) links the Trainer Intent and historical-input audit. No new predictive lift has been established.

[Production acceptance checkpoint](MONTY_MASTER_HANDOVER.md#production-acceptance--30-november-2026) records the #346/#347 deployment, real command acceptance, private delivery and resource evidence. Trainer Intent, Market Movers and exotic value remain research, with no established incremental gain. V8/V9 remain parked.

The [post-deployment checkpoint](MONTY_MASTER_HANDOVER.md#post-deployment-reliability-and-research--30-november-2026) records queue latency evidence and the current order of research: Market Movers, quinella/trifecta, Trainer Intent, and race dynamics/Ruffy Score. No predictive improvement has been established.

## Daily best roughies · owner directive

A roughie must have captured fixed-win odds of $10.00 or higher in every engine. Across all eligible races, keep the highest-ranked standard qualifier per race. Keep every qualifying race. If fewer than three races qualify, fill only the remaining places with the highest-ranked valid relaxed candidates from other races. Rank the final list globally by the original score and expected-value tiebreaker. Preserve freshness, field and named-book integrity. Mark relaxed entries lower confidence and present standalone WIN assessments separately from qualified wagers. Keep V6 as the combined source, V7 research-only, and track both settlement cohorts separately.

## Selective daily best-bet ticket · 1 December 2026

Keep every existing standard qualifying race, with at most one primary runner per race. If fewer than three qualify, use existing frozen win probabilities to rank valid provisional leaders globally and fill only the remaining positions. Standards and relaxed assessments remain separate from qualified wagers. Keep V6 as the sole combined best-bet source; V7 has its own research list. Apply the existing $4 price ladder and omit unselected races from private daily display. Keep the full private forecast for audit and preserve scoped commands and daily roughies. Private receipts track engine, tier, assessment type, original probabilities, prices and market favourite separately from actual wagers. No hypothetical ROI is presented as settlement. Dominance scoring and exotic value research remain independent, chronological research under #260; no weights enter production. White, black and gold HTML accepts only the supplied Monty-Vision-Official-Master.jpeg in operations/assets. The original master is committed byte-for-byte. SHA-256 `869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125`.

[Consolidated operational recovery](MONTY_MASTER_HANDOVER.md#consolidated-operational-recovery--2-december-2026) records scoped freeze reasons, targeted acquisition and private PNG delivery safeguards. No approval or research gate changes.


## Daily race exclusion — 2 December 2026

Owner policy implementation, not a predictive experiment: [decision7330521178](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7330521178), plus chat clarification that longshots may remain exotic legs but not separate daily roughies in best-bet races. See [selection policy](SELECTION_RULES.md#daily-best-roughies--owner-directive) and [offline archive replay](operations/recovery/DAILY_RACE_EXCLUSION_ARCHIVE_REPLAY_20261202.json). Base b84f00c25e479814d419a93219dd4698985fdef3; canonical docs8a43754925f1c042e3671d780b51bad53c68a0d3 reviewed. No duplicate modelling/research, provider acquisition, score/weight change or profitability claim. Private raw rankings and historical receipts are preserved; use original archived decision times, not current odds, for replay.

## Provisional Predictive Intelligence Register · 3 December 2026 (Claude)

Owner directives [#260 7337754277](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7337754277), [7337768451](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7337768451), [7337783540](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7337783540), [7337795036](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7337795036). Reproduction script `research/provisional_intelligence_evidence.py`; output `operations/provisional_intelligence_evidence.json`. Source: committed `operations/audit/roughies_240_results/HISTORICAL_RESULTS.json`, market-model strata, $10+ bands, both cohorts. Prices are scheduled-off exchange proxies, used only to estimate retrospective stratum miscalibration and never as a decision-time input. Weight = log((W+30)/(E+30)).

| Signal | Wins / market-expected | Ratio (≈95% CI) | Weight | Status |
| --- | --- | --- | --- | --- |
| Class 1/2 roughie ($10+) | 149 / 135.5 | 1.10 (0.92–1.28) | +0.0785 | Exploratory; CI includes no effect; enabled |
| 1200–1599m roughie ($10+) | 781 / 759.3 | 1.03 (0.96–1.10) | +0.0272 | Exploratory; CI includes no effect; enabled. Bucket approximates owner's 1201–1600m |
| Moderate favourite $2.50–3.99 | — | — | 0 | Unreproduced: no committed stratum; disabled |
| Small field | — | — | 0 | Unreproduced: no committed stratum; disabled |
| Market discrepancy | — | — | 0 | Prior evidence scheduled-off only; no timestamped pre-cutoff cross-book data; disabled |
| Beaten favourite stepping up / returning 31–59 days | — | — | 0 | No verified as-of prior starts in forecasts; disabled |

Class 2 alone is negative in the larger later cohort; Class 1 drives the combined estimate. Earlier exploratory figures could not be located in the repository and are not treated as validated. Private archive evidence was inaccessible to this session. Retire or replace signals as prospective baseline/overlay tracking accrues.

### 3 December 2026 additions (Claude)
- benchmark_class: confirmed analytically that V6 `model_math.probabilities` normalises within race with no benchmark interactions, so the race-constant input cannot change rankings (agrees with #356).
- Possible PI evidence source: #355 `HISTORICAL_PREDICTIVE_REPLAY_20261201.json` holds field-size, odds-band and distance aggregates from the 82-month exchange archive. Candidate for reproducing the moderate-favourite and small-field signals; not yet used.

### RQ 12-month Provisional Intelligence study · 3 December 2026 (Claude)
Data: 884 official RQ form guides (1 Dec 2025–2 Dec 2026, private archive `rq-open-data`), 3,748 complete settled QLD races, 33,051 runners. Benchmark: normalised starting price, which is a post-cutoff price, so these are retrospective calibration checks only. Chronological split at 6 Jun 2026. Script `research/rq_signal_study.py`.

| Condition | Result | Decision |
| --- | --- | --- |
| All $10+ runners | 545 wins / 638.8 SP-expected (0.85, favourite–longshot bias) | Baseline for roughie signals |
| Class 1/2 $10+ (vs all $10+) | 0.77 (CI 0.54–1.11), halves 0.66/0.90 | **Retired** in PI-2026-12-03.2 (contradicts exchange 1.10) |
| 1201–1600m $10+ (vs all $10+) | 1.05 (CI 0.89–1.23), halves 1.04/1.05 | Kept (+0.0272), agrees with exchange 1.03 |
| Field ≤8, $10+ (vs all $10+) | 0.94 (CI 0.79–1.14) | Stays off |
| Moderate favourite $2.50–3.99 itself | 1.06 (CI 0.97–1.16), halves 1.03/1.09 | No favourite vulnerability; stays off |
| Beaten last-start favourite stepping up ≥200m | 1.15 (CI 0.90–1.40), halves 1.17/1.13 | Promising, not established; monitor (decision-time available for QLD from RQ guides) |
| Returning 31–59 days | 0.98 (CI 0.86–1.09) | Null |

### PI-2026-12-04.1 experimental signal · 4 Dec 2026 (Claude)
`beaten_fav_step_up`: last start as favourite (RQ guide `F` marker), lost, today at least 200 m longer. RQ 12-month study: 372 runners, 80 wins vs 69.8 SP-expected (1.15×, CI includes 1). Shrunk weight +0.0971. **EXPERIMENTAL**, owner-approved 4 Dec; QLD inputs only (PuntersEdge runs carry no favourite marker, so other states are neutral). About 1.3% of QLD runners qualify (31 of 2,451 in recent guides). Baseline tracking unchanged.

## 2026-12-04 — Beaten favourite stepping up: interaction deep dive (PI-2026-12-04.1)

Script: `research/beaten_fav_deep_dive.py`; aggregates: `research/results/beaten_fav_deep_dive_2026-12-04.json`.
Data: RQ official guides 2025-12-03 → 2026-12-02, 3,748 complete QLD races, 33,051 runners. Benchmark: normalised SP (post-cutoff, retrospective only). Chronological halves split 2026-06-06.

- Base signal: 372 runners, 80 wins (21.5%), 1.15× SP-expected wins, 95% CI 0.89–1.40; halves 1.17 / 1.13 (stable, not significant). Level-stakes ROI at SP −24.7% vs −32.1% for all runners.
- Control: beaten favourite at same/shorter trip 0.97× (n=1,828) — the step up, not just "beaten favourite", carries the hint.
- Strongest hints (all CIs include 1; not proven): today's SP < $6 (1.21–1.25×, ROI −2% to −3%) while $6+ is weak (0.55–0.95×); last start beaten < 1 length (1.20×, strike 29%); 1800 m+ today (1.32×); stepping up 400 m+ (1.39×, n=26).
- No useful difference: days since last run, blinkers, sex, previous SP band, previous finish 2nd vs 4th+.
- Not testable from this data: gear *changes* (guide shows current gear only), gelding operations, trainer intent (15 trainers with ≥5 signal runners — too thin), live market support (open→SP move is post-cutoff; firmed 1.09× vs drifted 1.01×, no clear edge).
- Class change: guide classes are mostly non-benchmark text, so 289/372 are "unknown"; inconclusive.

Decision: keep weight +0.0971 EXPERIMENTAL and unchanged (no new signals activated). It currently fires only where RQ inputs exist (QLD); other states neutral. Revisit with the live scorecard (overlay vs baseline) and a possible "today < $6" restriction once out-of-sample live evidence exists.

## 2026-12-04 — Expert tipping research framework (OLBG)

Status: collection live (#434, #441), analysis pending data. Permissions: OLBG terms 7.1/9.2 personal non-commercial use; Just Horse Racing excluded until written permission (terms §8).
- Record per tip: source, course, race, horse, tip count/share, value rating, page `fetched_at` (each page's own time). A tip counts only if captured before the race's scheduled start; later captures are ignored (no retrospective leakage).
- Course pages give consensus (most-tipped runner, share of tips). Individual tipster records need race pages; add only if consensus shows value, to keep requests polite.
- Tests (chronological halves, same races): consensus top pick vs market favourite; wins vs market-expected wins and ROI by tip share, odds band, track, distance and class; agreement/disagreement with Monty's rating; best-bet and roughie overlap.
- Gate before any production use: ≥300 settled tips, CI on ratio excluding 1 in both halves, benefit beyond market and Monty, owner approval. Expert weight stays 0 until then.
- 4 Dec: all 16 captured AU pages showed "No tips found" at 12:26 Brisbane; OLBG says tips are added from field release to ~15 min before the race, so Saturday captures (19:17, 23:17, 08:17, 11:17 Brisbane) are the first real test.

## 2026-12-04 — Form-pattern "betting systems" study (selection patterns, not staking)

Script: `research/form_patterns_study.py`; aggregates: `research/results/form_patterns_2026-12-04.json`. Data: RQ guides 3 Dec 2025 → 2 Dec 2026, 3,748 complete QLD races, 33,051 runners; benchmark normalised SP (retrospective); chronological halves.

- **No form pattern beats the market convincingly.** Every pattern's ratio lies within about ±6% of SP-expected wins, with intervals including 1: second-up 0.99, third-up 1.00, 5th-up+ 1.01, 5th-up+ maidens ("due") 0.97, backing up ≤7 days 1.03, beaten <1L 1.04, placed in each of last 3 1.05, last-start winner 1.06, track winner 1.05, distance winner 1.01, 1400 m specialist 1.06 (n=210), class drop by prize 1.04, class rise 0.95.
- **Bounce-back (owner's example) is worse than the market:** 4th+ last start after a win 0.94; 6th+ after a win 0.88 (n=1,298, ROI −38%).
- **Market biases are the strongest effect:** favourites win 1.10× SP-expected (CI 1.04–1.16, both halves above 1, ROI −14%); $10+ runners 0.85× (CI 0.78–0.92, ROI −41%); third favourites $5–9.99 0.95×. This favourite–longshot bias is the bar Monty's roughies must clear.
- Two-run form figures (~100 combinations): none clears 1; apparent highs (e.g. "77" 1.37×) are expected by chance across this many tests and are not carried forward.
- Not identifiable from the guides: true 6th-up (only today's run plus four earlier starts are listed). Trainer–jockey combinations: too thin per pair.
- Not yet done: combination with Monty's own rating (needs historical V6 scores on these races).

Decision: no new signals. Keep these as context for roughie selection; revisit only patterns ≥1.05 with live out-of-sample data.

## 2026-12-04 — Refit on full Betfair horse histories (research; nothing promoted)

Script: `research/refit_full_history.py`; results: `research/results/refit_full_history_2026-12-04.json`. Data: official Betfair ANZ files Jan 2020–Nov 2026 (retained races; market = normalised best back at scheduled off). Train 2021-01→2025-06, validate 2025-07→12 (L2 choice), **test 2026-01→11 once** (15,406 races, 147,971 runners). Features: V6 formulas on name-keyed full histories — 13 horse-history, 6 fitness/distance-change, distance, field size. Barrier, going, class and jockey/trainer are not in these files and were not tested.

| Model on 2026 test | Mean winner log-loss | Gain vs market (nats/race, 95% CI) |
| --- | --- | --- |
| Betfair market | 1.75920 | — |
| Frozen V6, these inputs | 1.76013 | −0.00093 (−0.00146 … −0.00041) |
| Refit on full histories | 1.75908 | +0.00012 (−0.00001 … +0.00027) |

- The refit learned near-zero weights (largest 0.0115 per sd, year_starts_log) and is indistinguishable from the market: horse history is already in the Betfair price at the off.
- Frozen V6 is slightly **worse** than the market once these inputs are filled (fitness inputs alone: −0.00066; all 21: −0.00093). With them blank it equals the market. The effect is tiny (~0.05% of log-loss) but consistently negative.
- Calibration of the refit is good across deciles. "Value" returns at scheduled-off best-back prices are an artefact of under-round books at that instant and are not reported as evidence.
- Not tested: jockey/trainer, barrier, going, class (V6's largest weights) and the live TAB fixed-odds benchmark, which may be less efficient than Betfair at the off.

Implication: today's horse-history top-up (#446) gives V6 its intended inputs but does not by itself improve accuracy against the Betfair market. Owner decision needed on whether to keep it on. Next test: connections (jockey/trainer) and barrier/going on the races where those are known, against TAB fixed odds.

## 2026-12-04 — Form-factor combinations on full fields (QLD, research)

Script: `research/form_combinations_study.py` (results `research/results/form_combinations_{betfair,sp}_2026-12-04.json`). Races: complete QLD races from 12 months of RQ guides with barrier, rider, weight, going, class, prize, last-start details, gear, sex, Betfair horse history and the jockey/trainer ride table (69 inputs incl. missing flags). Chronological split; last 25% of days tested once.

**Against Betfair best back at the off** (3,026 races; 796 test): neither a regularised market-offset logit (−0.00016 nats/race, CI −0.0005…+0.0002) nor gradient boosting (−0.0019, CI −0.0028…−0.0008) beats the market. No single factor clears zero. Form, barrier, weight, rider and trainer information is already in the exchange price at the off.

**Against starting prices** (bookmaker market, closer to the TAB fixed odds Monty uses; 3,748 races; 1,045 test):
- The only robust effect is the **favourite–longshot bias**: a log-price correction (weight +0.145 per sd) improves on SP by +0.0089 nats/race (CI +0.0037…+0.0138). Shorter-priced runners win more often than SP implies and longshots less (matches the pattern study: favourites 1.10×, $10+ 0.85×).
- Last-start SP, margin and finish add nothing once that correction is in; jockey/trainer records make it worse out of sample.
- Returns: almost no runner clears model p × SP > 1 after the correction (9 test bets); bookmaker margins absorb the edge.

**Price movement** (981 races where the guide shows opening prices): relative to the *opening* price, the move to SP is highly informative (+0.064 nats/race, CI +0.020…+0.123); relative to SP it adds nothing. Runners that drifted >20% won 0.90× SP-expected (n=2,566; CI 0.76…1.04; both halves below 1; ROI −32% at SP); firmers 1.05× (CI 0.88…1.22; halves disagree).

Implications: (1) edge from form combinations at the off is not supported; (2) late prices matter — earlier prices miss most of the information, so near-jump requests are the right default; (3) candidate experimental signals: a favourite–longshot correction and a live drifter penalty (PuntersEdge price history). Neither is activated; both need live out-of-sample evidence and owner approval.

## 2026-12-04 — Targeted predictive modelling: consolidated report

Owner assignment "Targeted Predictive Modelling" (4 Dec). Studies: #456 (`market_movement_study.py`, `targeted_models_study.py`, `exotic_order_study.py`, Holm-corrected) and the supplementary national/BSP studies `research/p1_market_movement.py`, `p2_dominance.py`, `p3_ruffy.py`, `p4_exotics.py`, `p4_exotic_returns.py`, `p5_architectures.py` on `research/market_lab.py` (these scripts/results reached main inside #459/#460 by mistake; content is research-only aggregates). Realistic prices: Betfair BSP with 5% commission, bookmaker SP, or published tote dividends; no scheduled-off underround returns are counted.

| Rank | Strategy | Gain beyond market | Net profit (test) | Reliability | Data | Cost | Provisional deployment |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Exchange vs bookmaker disagreement (QLD) | Exchange adds +0.0061 nats/race to SP (CI +0.0023…+0.0094); SP adds nothing to exchange | Runners the exchange rates ≥25% *lower* than bookmakers: 2,550, 0.53× SP-expected, ROI −69% at SP (avoid). Rated ≥25% higher: 32 runners, ROI +148% (too few) | High for the avoid side | Needs a live exchange price beside TAB | Unknown (PuntersEdge Betfair coverage unverified) | **Candidate filter** once a live exchange price is confirmed |
| 2 | Place-market finishing order | +0.074 nats/race over Harville (CI +0.049…+0.096); Benter discount alone +0.051 | Market-ranked boxes lose about the takeout (QN −12%, TF box −19%, FF box −21%); model-vs-pool "value" picks do not help (TF −9% n.s., QN −84%) | High (order), negative (profit) | Betfair place prices | Free | Use Benter λ (0.80/0.62) for exotic probabilities; no betting change |
| 3 | Favourite–longshot correction vs bookmaker | +0.0089 nats/race vs SP (CI +0.0037…+0.0138) | Few bets clear the bookmaker margin | High | Prices only | Free | **Candidate signal** (also makes roughie selection stricter) |
| 4 | Market × form ensemble vs bookmaker | +0.015 nats/race vs SP (CI +0.005…+0.025), ~+0.006 beyond rank 3 | Not tested for profit | Medium | Full QLD fields | Free | Research next |
| 5 | Dominance Index (3 per day) | Model ≈ market | Top-3 dominance +2.0% at BSP (CI −2.6…+6.9%), top-3 shortest favourites +0.8% | Low | National | Free | No |
| 6 | Ruffy model (3 per day, $10+) | Model ≈ market | +6.1% at BSP (CI −14…+26%); all $10+ at BSP −7%, at SP −41% | Low | National | Free | No; **bet roughies at BSP, not fixed odds** |
| 7 | Late exchange movement | late support +0.0004 nats (CI +0.0001…+0.0008); sustained/false firmers ≈ market | ≈ market | Low | National | Free | No |
| 8 | Form-only and boosting architectures | Form-only far below market; boosting below market | — | High (negative) | QLD | Free | No |
| — | Drifter signal (live, #455) | Research 0.91× (CI incl. 1) | Tracked live by scorecard | Pending | Monty's own prices | Free | Already experimental |

Not testable from held data: 60/30/10/5/1-minute decision points (no timestamped history; the price-tape collector from #456 now records boards daily), trainer intent, gear changes, gelding operations, interference.

Findings in one line: form and market-movement combinations do not beat the exchange at the off; the bookmaker market (what Monty bets into) is beatable in accuracy mainly through the favourite–longshot bias and exchange information; exotic boxes return roughly the tote takeout.

## 2026-12-04 — Exotic structures from the place market (research)

Script `research/p4_exotic_structures.py`, results `research/results/p4_exotic_structures_2026-12-04.json`. 4,844 races with PuntersEdge tote dividends (Jul–Dec 2026) joined to Betfair win/place markets; $1 per combination.

| Structure | Units | Net | ROI (95% CI) | Max drawdown |
| --- | --- | --- | --- | --- |
| TF top-3 box (baseline) | 29,064 | −5,408 | −18.6% (−25.9…−10.4) | 5,685 |
| TF 1-2 standout, place-roughie 3rd | 9,688 | +349 | +3.6% (−31…+42) | 1,877 |
| TF box with "vulnerable" favourite swapped for place-roughie | 29,064 | −8,380 | −28.8% (−40…−17) | 9,382 |
| QN top pair (baseline) | 4,844 | −568 | −11.7% (−17.9…−6.1) | 587 |
| QN favourite + place-roughie | 4,844 | −1,690 | −34.9% (−53…−17) | 1,794 |

Place-roughie = the $10+ runner with the highest place-market/win-market ratio. Only the standout structure beats its baseline, and its interval is wide (76 winning races); the favourite-swap and roughie quinella are clearly worse. Improved order probabilities do not by themselves make exotics profitable. The $4 progression rule is unchanged.

## 2026-12-04 — Form ranking vs market ranking under the owner's $4 ladder (real dividends)

Owner question: rank Monty's best, next best and third best on form, not the market. Scripts `research/p6_form_value_ranking.py` (national) and `research/p6_qld_full_form_ladder.py` (QLD full form); dividends PuntersEdge 2026-07-09..12-03.

- **Short favourites (<$4, 3,749 races, market ranking):** current ladder −17% (CI −26…−7%); quinella favourite + 2nd pick −9%; "fav-out" trifecta box of picks 2–4 +3.8% (CI −13…+25%; +2.3% Jul–Sep, +4.9% Oct–Dec; 12 structures tested, unproven).
- **National, horse-history form only (4,741 races):** form adds nothing to the market (fitted form exponent −0.05); every ranking's ladder loses 14–17%; market top pick to win at BSP +0.3%.
- **QLD with full form (barrier, rider, weight, going, class, connections; 872 races):** fitted blend gives form real weight (market 0.87, form 0.48). Ladder: form-only ranking −10.7% (CI −31…+14%), blend −15%, market −25% (CI −43…−5%). Top pick to win at BSP: form-only +10.7% (CI −8…+34%), market +3%.

Reading: once full form is available, ranking on form looks better than ranking on the market for the owner's ladder, but 872 races cannot prove it. Monty now has full form nationally (4 Dec top-up), so a form-ranked ladder can be tracked live alongside the current one.

## 2026-12-06 — Ideas Lab chronological diagnostics

[Work-owned cards](ideas/README.md) contain tests, blockages and independent challenges. Reproducible offline [script and aggregates](https://github.com/Spankman/Monty-Racing/tree/065bba31a036c12db92f970010521cd0f308a5a9/operations/audit) use a known June 2025 sample, not a new independent holdout. No admissible bookmaker execution or CLV proof. No fresh acquisitions.

## 2026-12-06 — Work #560 calibration and decision-time feasibility

Review base `ccce9fa59c3f90ad676c8b50578e9d63411943aa`. [calibration replay](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/ideas_lab_next_calibration.py) and [TAB overlap audit](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/ideas_lab_tab_overlap.py); [next-stage aggregates](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/IDEAS_LAB_NEXT_STAGE_20261206.json). Three chronology blocks (169/154/261 races) from the previously used frozen June archive, descriptive only. Raw market beat validation-selected shrinkage in later log loss and Brier. Fixed EV and provisional-quota diagnostics did not establish an executable edge. September exact joins: 22/906 full TAB quote windows, 3/906 even same-second, no verified first-published decision and closing prices. Code and aggregate evidence on research branch `e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4`. Rerun the calibration script using the frozen checkpoint ZIP, pinned V7 model and 55-field register as positional inputs as documented by its parser, with audit and existing frozen V7 modules importable. No new acquisition, credentials or frozen engine changes.

**Work #560 coordinated follow-up · 6 December.** Startup main `0eb209858a5a0047d7a4e5ed8cc85231a84f55cf`. 019 earlier-day opponent-residual experiment covered 30,929 later races on already examined dates; paired incremental interval crosses zero. 015 ride table lacks horse/race and booking vintage. Exact methods, calibration and quote proxies in [019 evidence](https://github.com/Spankman/Monty-Racing/blob/42852874173d27c3c84da32a841db0e7fb32ff81/operations/audit/IDEA_019_OPPOSITION_20261206.json), plus cards 015 and staged 019. Zero provider calls. #564 empirical measurement remains independent and pending.

## Form-based betting systems · 6 December 2026

[IDEA-021 form-based betting systems](ideas/IDEA-021-form-based-betting-systems.md) records the Australian and international published approaches and the chronological archive test. Across 30,929 later AU races, form rules did not consistently improve market log loss or matched favourite returns. See the card for 2024 validation, uncertainty, selection counts, historical identity and timestamp limits, and the pinned reproducible evidence. Card results committed at `242d37f345a2516e8e71a71b254b478c4ae4702a`.

**Expanded replay, 6 December 2026.** [IDEA-021 results](https://github.com/Spankman/Monty-Racing/blob/199b1379fe382d3cc28c99917908a81f560427fa/ideas/IDEA-021-form-based-betting-systems.md#expanded-public-systems-replay--6-december-2026) cover 24 published rule screens or variants on retained Australian racing data. No repeatable positive value over a matched market. Stewart and Fine Form lost in both periods. No production proposal, provider calls or additional spend. The next gate is untouched races with verified pre-race form and decision-time prices.

## Private quote-summary retention · 6 December 2026 (Claude, #562)
Owner decision `8e71851` (conditional). Provider permission: PuntersEdge written reply 2 Dec (#260 comment 7334002237; Hobby personal licence §8.1/§3.4/§8.4) recorded in `operations/evidence/policy.puntersedge.json` (`private_retention_permitted: true`, review expires 2027-06-30). Storage: existing owner-approved private price-tape store (branch `price-tape`), path `price-tape/<day>/ops-<run>.json.gz`; no public prices. `operations/quote_archive.py`: zero provider calls (test patches the client and network to fail), content-hash de-duplication, background thread (live requests not delayed), permission gate (BLOCKED if policy withdraws permission), retention metadata per file. Base version merged earlier in #576 on the owner's chat approval wrote to `quotes/` on the results branch (one file, 6 Dec); the hardening PR moves future writes to the price-tape store and awaits owner approval.

**Work #560 · IDEA-002 verification, 6 December 2026.** [Pinned verification](https://github.com/Spankman/Monty-Racing/blob/a9988bb313475ecf0462e4ac2667bf9b58e3ad07/ideas/IDEA-002-blend-with-market.md#verification-checkpoint--6-december-2026). Read-only quote digest verified for an ordinary capture with 41 unique races, 39 with at least one complete fresh book at capture. Independent testing remains blocked on #561/#564's first-publication, receipt, decision-time quote and official settlement join. Verified CLV also requires comparable closing quotes. No older cohort rerun. $0 and zero incremental paid provider calls.

**Work #560 · IDEA-022, 6 December 2026.** [Descriptive benchmark](https://github.com/Spankman/Monty-Racing/blob/7876b782a2123338c304b87c559abdb21d2924d3/ideas/IDEA-022-favourite-vulnerability.md): 106,354 AU flat races with unique scheduled-off favourites, 35.14% won vs 34.58% expected; −2.29% retrospective BSP ROI after assumed 5% commission. No new predictive fit. Independent testing remains blocked on Cody's review and untouched decision-time evidence through #564. IDEA-002 remains blocked. No Claude assignment, provider calls, spend or production changes.

**Work #560 · IDEA-022, 7 December 2026.** [Matched roughie evidence](https://github.com/Spankman/Monty-Racing/blob/478bead89748af5aa737e97b1efbd55929c7d314/ideas/IDEA-022-favourite-vulnerability.md): 661,766 $10+ non-favourites, 25,710 actual vs 25,893.8 market-expected wins, −8.11% retrospective BSP ROI proxy. Seven exploratory matched comparisons showed no reliable positive lift. Lower recorded CL1–6 label is a sparse lead only. Independent testing remains blocked on #564 and point-in-time data. Zero spend and incremental provider calls.

**Work #560 · week of 7 December.** [Historical form feasibility](https://github.com/Spankman/Monty-Racing/blob/7a893f44b5126a6bed41260632e0ec995cc04b11/research/HISTORICAL_FORM_FEASIBILITY_2026-12-07.md) is complete. IDEA-023 **NO-GO / deferred before fitting**. Existing outcome history is deep; complete timestamped form, identity and comparable untouched evidence do not yet meet 36 months. The Grok idea has been mapped to 022 and 025. A$0 and zero paid calls.

**FORM-01 · 7 December.** FORM-01 Work — DONE: synthetic-verified as-of preparation. BLOCKED: real-data admission, fitting and frozen handoff pending §Split/access in draft #595 at a2fca32822dc19b28015e9cee20601f36f2fc11e. Need verified compliant retention and July–October-only Actions access. Prior exposed dates need Cody's independent manifest before evaluation. [Card and code](https://github.com/Spankman/Monty-Racing/blob/5e4adf9795f85ab7b74f2a190a0b7e06c693ada8/ideas/IDEA-023-independent-form-model.md). No raw archive access, hold-out outcomes, model fit, provider calls, purchases or production changes.

**FORM-01 source checkpoint · 7 December.** DONE — FORM-01 encrypted development source audit. BLOCKED — fitting and frozen handoff. Two scoped GitHub Actions runs succeeded (47716066126, 47716209693). 115 July–October files, 3,599 result records, 42,179 runner records. Among 29,965 candidate result runners, name-key proxy earlier-start depth ≥1/≥3/≥5 was 17,312/3,460/208. No confirmed pre-decision field or scratching snapshot joins, so zero races admitted under #595. [Coverage and evidence](https://github.com/Spankman/Monty-Racing/blob/528180e8513cc1bd3222ec245647e440f87ad0f8/ideas/IDEA-023-independent-form-model.md). No November-onward outcomes, fits, provider calls, spending or production changes.

**FORM-01 Betfair pivot · 7 December 2026.** [Development and frozen handoff](https://github.com/Spankman/Monty-Racing/blob/4958b7b74d24019eee0a4e2c5c8cdaaf5e7c74fd/ideas/IDEA-023-independent-form-model.md). 67,933 admitted 2020–2023 races and 659,213 runners. No fitted variant beat recalibrated BSP over 51,165 expanding-fold development races. Models frozen and handed to Cody. Untouched confirmation remains blocked; 2024 was previously exposed and was not opened in this assignment. No provider calls, spend or production changes.

## Race Class Intelligence (IDEA-029) · 7 Dec 2026 (owner directive; Claude market lane)
Betfair archive 2020–Nov 2026 (116,297 AU races): win markets show no class-, venue- or field-size-specific inefficiency (favourites A/E 0.95–1.10; $10+ lose in all classes; move effects flip between periods). Place-overlay signal (IDEA-028, +6.4%/+7.1% at final BSPs) concentrates in maidens and handicaps. Benchmark bands unavailable in Betfair data (Work Plan B). April 2025 file uses d/m/Y dates. Records: ideas/IDEA-029, IDEA-028; scripts operations/audit/betfair_race_class_market.py, betfair_market_info_place.py.

## Owner decision — Kash ratings retained as a weighted factor (IDEA-030) · 8 Dec 2026
Owner directs that Betfair Hub Kash ratings be **kept and integrated** as an individually weighted, switchable factor in the Provisional Intelligence overlay. The initial candidate weight is 5%; 0 / 2.5 / 5 / 10% will be tested. This **supersedes the earlier 'park Kash' recommendation**. The standalone negative backtest (Work, #560 7499472323: Kash adds nothing beyond BSP; BSP overlays −7% to −9%) is preserved and is not to be redone or misrepresented.

- **Roles:** Work leads research, Cody engineers and validates, Claude reviews independently.
- **Spec:** `ideas/IDEA-030-kash-weighted-factor.md`.
- **Standing rules that still apply:** V6 frozen; V7 research-only; no automatic wagering; owner approval before production activation; $0 and no PuntersEdge credits.


## Scorecard official settlement check · 8 Dec 2026 (Claude, #561)
Null/negative-control result for settlement integrity. Provider-settled legacy scorecards agreed with Racing Australia official placings on 532/543 rows. All 11 disagreements were provider/scorer handling errors (scratched selections settled as losses; a dead heat paid in full), not wrong placings. Lesson: settle scratchings and abandonments as VOID and apply dead-heat division before reporting ROI. Record: [research/PERMANENT_SCORECARD_20261208.md](research/PERMANENT_SCORECARD_20261208.md).

## Cross-meeting audit · 8 Dec 2026 (Claude, for Work)
RMA #627 put all three best bets at one meeting because ranking by raw win probability selects the shortest favourites in small fields. It is not a meeting bias. V6 ≈ market: correlation 0.996 today; over 1,125 assessments the top pick is the favourite 95.5% of the time and the mean |model − market| is 0.4 points. No weight changes. Next: a field-size-adjusted dominance view (research), PLACE-01, IDEA-030. Record: `research/CROSS_MEETING_AUDIT_20261208.md`.

## 9 Dec 2026: dominance and live-input audit (Claude)
Favourites are efficiently priced at BSP, except small fields (4–6 runners), which are overbet by about −5% in both periods. A field-size-relative best-bet ranking improves ROI by about 1.5–2 points over raw probability but is not significant. It is a research view only. Live V6 input coverage tops out at 65%, and about a third of inputs are still imputed, which explains V6 ≈ market. Next: a per-feature trace. Record: `research/DOMINANCE_AND_INPUTS_20261209.md`.

## 9 Dec 2026: PuntersEdge tier audit (Claude)
The missing V6 inputs are mainly a **Hobby credit cap and ingestion gaps**, not data access. Standard adds credits and post-Aug-2026 price history only. Plus adds horse-form backfill (Racing Australia-sourced; depth, fields and retention unpublished) and exotic dividends. Recommendation: stay on Hobby; do a per-feature trace plus weight/age fixes; get PuntersEdge's written answers on backfill depth and retention; then consider one month of Plus from 1 Jan 2027 (about A$40 extra). Record: `research/PUNTERSEDGE_TIER_AUDIT_20261209.md`.

## 13 Dec 2026: Sweet Spot intelligence (Claude, reassigned from Work/Cody)
[SWEET_SPOT_INTELLIGENCE_20261213.md](research/SWEET_SPOT_INTELLIGENCE_20261213.md). Betfair AU flat 2020–Oct 2026 (1.12M runners; 1 Nov+ hold-out untouched), exchange price at the jump less 5%. Every price band loses (−2.7% under $2 to −10.9% over $10; $4–$10 −4% to −8%). Favourites lose less (≈ −3%). The current three-a-day Sweet Spot rule breaks even: development −0.1%, validation +2.4%, CI −3.6% to +9.3%. Fewer picks did better than more in both periods. Frozen V6 top-rated = favourite in 94% of races, with no measurable edge in the 1,772-race sample. Leads to test prospectively (pre-registered in the record): $6–$7.99 favourites, maiden Sweet Spot, excluding Listed/Group and TAS. Form, connections and V6 full-history replay are not testable from Betfair files.

**Cody · 14 December.** [Sweet Spot whole-field audit checkpoint](research/SWEET_SPOT_MATCHED_EVIDENCE_20261214.md). Recovered the manifest-matched 2025 checkpoint and reconciled all 15 exclusions and 146 runner keys. The scheduled-off proxy stays separate from Work’s retained-capture weighting shadow. Sealed outcomes untouched.

## 20 December · Astra data-integrity checkpoint

[Work’s preregistered supplement](research/PREREG_ASTRA_20261220.md) preserves the four-start A1 and original A2. Cody’s code adds latest two, the fixed leader control, A2 covariates and the B4 calculation from independently verified standard three-place records. Six-start research remains separate. Synthetic checks passed. Historical finishing-rank availability reported previously was approximately 48%, 48%, 66% for 2020–22. Final same-field match rates, qualifying dates and place-source feasibility are unverified. No predictive return measured and no outcome or sealed data accessed.

## 20 December 2026 — Astra historical access (#260)

[Inventory evidence](https://github.com/Spankman/Monty-Racing/blob/00a8b685bd4ad6b04a5bf5e3bc4307c6e403343c/research/TEST_LEDGER.md) records the confirmed A$0 BASIC order and 98,648 AU PLACE market files (179 MB) listed for 2020–22. Reconcile monthly boundaries, then verify three-place terms and completed starts independently before counting B4/B2 fields. No download, outcome test, operational change or predictive claim.
