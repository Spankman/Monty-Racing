# Monty research library — initial evidence register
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

Owner decision, 30 November: V8 review and development are parked and V9 architecture is deferred. Preserve existing branches and findings. The [focused checkpoint](MONTY_MASTER_HANDOVER.md#parallel-reliability-and-predictive-research--30-november-2026) links the Trainer Intent and historical-input audit. No new predictive lift has been established.

[Priority form recovery](MONTY_MASTER_HANDOVER.md#priority-form-recovery--30-november-2026) precedes predictive expansion. Use the exact availability register and staged prior-start bridge. Frozen V6, research V7 and the existing trial remain in place. No new live availability or predictive lift has been verified.

## Queue deployment and matched form replay · 30 November 2026

[Production and archive evidence](operations/audit/FORM_RECOVERY_REPLAY_20261130.md). #353/#354 deployed; production backlog scan 43.961 → 12.166 s, all five commands completed and private hashes verified. One authoritative register. Retained 584-race replay did not demonstrate incremental benefit over sparse models; 13/43 live baseline and zero newly verified live features. Keep #355/#356 in staging and prioritise timestamped retained-history identity evidence.

[Extended form ablation](operations/audit/FORM_RECOVERY_REPLAY_20261130.md#extended-ablation--30-november-2026) tested the seven staged fields individually and all 30 missing fields in blocks. On 584 retained races, all available inputs raised historical V6 coverage to 37.39/43 per runner, without established incremental lift. Live remains 13/43. No purchase, deployment or trial change. Prioritise timestamped identity and matching data before additional fitting.

### Joint form and latency checkpoint · 30 November 2026

Three joint feature masks were tested on 584 retained races and 6,004 runners using frozen V6 and pinned V7. Every day-block interval versus the sparse model and each constituent comparison included zero. Market Movers, Trainer Intent and exotic ROI remain evidence-blocked in this archive. [Evidence and reproducible results](https://github.com/Spankman/Monty-Racing/blob/6cff5a30c73f50f51cb3130e745f2fb862710cec/operations/audit/FORM_RECOVERY_REPLAY_20261130.md).

### Daily race coverage and ruffy audit · 1 December 2026

Both engines inspected 66 captured $10+ runners and none had positive captured-price expected value. This is a one-card diagnostic. Market Movers, Trainer Intent and exotic value still require matched timestamped historical data and independent validation. Live V6 coverage remains 13/43. [Evidence and reproducible reconciliation](https://github.com/Spankman/Monty-Racing/blob/1cc0b3f29bc8a5fde640a574c93a375a3bbf9c76/operations/audit/DAILY_COVERAGE_20261201.md).

### Work overnight handover · 1 December 2026

Post-#371 #372 production receipts matched original frozen model probability and roughie score fields, existing ladders and exact master artwork. No new dominance, exotic ROI or trial acceptance finding. [Handover and acceptance cases](operations/audit/OVERNIGHT_HANDOVER_20261201.md).

### Best-bet dominance replay · 1 December 2026

Research outcome: neither frozen engine improved when ranking leaders by the probability gap on the 584-race replay. All adjusted contrasts included zero. Roughie interaction coverage and matched exotic settlement limitations are recorded. [Research report](operations/audit/DOMINANCE_REPLAY_20261201.md).

### Opposition depth and market agreement · 1 December 2026

Neither alternative improved same-engine win probability ranking in the retained 584-race replay. Agreement reproduced all or nearly all of the archived market picks. [Test, code and uncertainty](operations/audit/DOMINANCE_RANK_EXTENSION_20261201.md).

### Historical form recovery · 1 December 2026

Recovered a checksum-verified CC BY 4.0 September closing-line dataset and measured legacy 55-field coverage. Quarantined conflicting identities, identified 117 candidate market-movement races and validated one retained TAB settlement join. [Report, provenance and reproducible audits](operations/audit/HISTORICAL_FORM_RECOVERY_20261201.md).

### Historical data expansion · 1 December 2026

Official public catalogue confirms one free PuntersEdge month. September exchange reconciliation admitted 906 historical matches with 84 timestamp-screened candidate markets, sparse prior-day features and two additional exotic settlement fixtures. [Source and reproducible report](operations/audit/HISTORICAL_EXPANSION_20261201.md).

### Multi-source historical acquisition · 1 December 2026

Acquired 82 months of free Betfair exchange history with separate AU/NZ partitions and verified raw source hashes, plus licence-separated PandaVision context. The TAB extractor fails the retained scratching and synthetic dead-heat checks. [Acquisition, joins, provenance and limits](operations/audit/MULTISOURCE_HISTORICAL_ACQUISITION_20261201.md).

### Historical predictive intelligence · 1 December 2026

Broad AU chronological replay found no incremental value from the tested exchange-only horse histories. Positive apparent market roughie ROI was wholly underround-dependent. Fixed and expanding-window results include null and negative findings. [Protocol, audited results and implementation](operations/audit/HISTORICAL_PREDICTIVE_INTELLIGENCE_20261201.md).

### Work backup, provider trial and feature handover · 2 December 2026

Verified the owner-private restore of all 16 Betfair files, the PE open archive and full SQLite. Trial enrolment shortfall and verified 26 November subset recorded; remaining scheduled reconciliation pending. Live features remain 13/43. [Evidence and ranked handover](operations/audit/WORK_BACKUP_TRIAL_FEATURES_20261202.md).

### Horse identity and provider trial reconciliation · 2 December 2026

Archive identity audit found 74,687 folded names mapping to multiple exchange IDs. A strict quarantine leaves 120 three-start and 42 five-start target rows, without changing live coverage. [Verified results and Cody handover](operations/audit/FEATURE_RECOVERY_AND_TRIAL_FINAL_20261202.md).

### Seven staged form inputs · 2 December 2026

Earlier-day exchange audit found 458,820 runner rows where the previous same-ID record predates a different-ID same-name record. The 124,480 unique prior-day agreements are coverage candidates only. [Reproduction and per-feature evidence](operations/audit/SEVEN_FORM_INPUTS_ASOF_20261202.md).

### Consolidated free-source validation · 2 December 2026

[Source register, 30-feature matrix and acquisition receipt](operations/audit/CONSOLIDATED_FREE_FORM_RECOVERY_20261202.md). Official Eagle Farm sectional CSV restored with matching hash. All 61 exchange starters matched across seven races. R6's layout code differs from its declared distance. FormFav's previous jockey-change experiment was recovered without calls. No new live features or training. Live coverage remains 13/43.
