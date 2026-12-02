# Monty Racing — Living Development Plan
Owner direction, 25 November 2026. Read before planning Work or Codex sessions. Supplements existing betting and integrity policies; does not override them.

## Mandatory development and research protocol — 26 November 2026
- Apply the startup and completion requirements in [AGENTS.md](AGENTS.md) to current and future development. Keep governing documents, prior findings and workstream commits pinned in the shared handover.
- Review applicable research before implementation and reproduce relevant academic baselines wherever practical. Compare modern alternatives against matched academic, frozen-engine and independent market baselines using chronological leakage-free evaluation. Record negative and blocked runs along with successful ones.
- Keep the [research library](MONTY_RESEARCH_LIBRARY.md), this plan and the shared handover current. The [baseline handover](MONTY_BASELINE_HANDOVER_2026-11-26.md) records this protocol update and identifies the missing master handover.

## Permanent resource rules
- Use ordinary ChatGPT for planning and routine reviews; reserve Work credits for substantial integration and independent audits, Codex for targeted code work. Use conventional scripts and GitHub Actions for repeatable processing.
- Batch related tasks, avoid re-auditing unchanged components, cache and share data, checkpoint long jobs, bound retries and stop on genuine blockers. Report measurable progress, costs where observable, and concise handovers. Never guess remaining credits.
- Maximise existing paid Krok entitlement first; reserve operational credits, verify expiry, retention rights and overage settings. No extra spending, renewal or subscription change without owner approval. Store licensed data privately.
- Efficiency never overrides source integrity, freshness, NO BET, frozen artifacts or approval safeguards.

## Development register
- [ ] Stabilise V6 daily/single-race execution, results settlement and Black Book.
- [ ] Complete PuntersEdge acceptance (PR #231); measure credits and verify coverage, freshness, scratchings, results, entitlements and rollback. Free then Hobby if sufficient; retire paid Krok/FormFav only after demonstrated replacement and owner approval.
- [ ] Harvest existing paid Krok history (issue #233): results, timestamped odds, form, sectionals, running positions, gear, pedigree, conditions and connections where available. Verify remaining allowance and rights first; no public raw data.
- [ ] Build shared private historical database with provenance, timestamps, hashes, deduplication, incremental updates and resumable ingestion. AU/NZ separate.
- [ ] Prepare one coordinated historical modelling campaign; notify owner when operational stability, historical depth, retention rights, scripts, storage and credit budget justify one month of PuntersEdge Standard. No purchase without approval; downgrade to Hobby if sufficient afterward.
- [ ] V7 dynamic market/form weighting and calibration; test incremental predictive value beyond market, including expert consensus under existing policy.
- [ ] Dedicated experimental Ruffy Score: odds bands $8–12, $12–20, $20–30, $30+ (non-overlapping boundaries); win/place hit rates, separate research win/place/each-way ROI, losing streaks and drawdown, metro/country, hidden form, class/distance, wet tracks and market moves. Existing official ruffies WIN ONLY rule remains.
- [ ] Track bias: historical and race-day positional/lane bias, speed maps, tempo, rail/weather, sectionals, bias-adjusted form and Black Book candidates; distinguish pace and market expectations from bias, update with uncertainty and detect reversals.
- [ ] Gear changes: audit existing features; model additions/removals/reapplication, combinations and trainer-specific effects, gelding separately.
- [ ] Trainer Intent Index: last-start winners or favourites subsequently gelded, gear changed or distance changed; interactions with class, time between starts, trainer history and market support. Observable decisions, not proof of inside knowledge.
- [ ] Breeding/Pedigree Index: sire/dam/damsire and as-of progeny statistics, distance/surface, maturity, lightly raced/debut runners and interactions with trainer intent and gear. Test declining influence with exposed form.
- [ ] Validate all research with chronological leakage-free comparisons, matched fields, adequate samples, calibration, best-bet and ruffy results separately, exotic accuracy and risk. No promotion until robust prospective improvement and owner approval.

Research modules are non-blocking: include reliable pre-race variables in experimental modelling, omit unavailable inputs rather than delay operations; no arbitrary weights. V6 remains frozen and official, V7 research-only. No fabricated data, after-race backfill or deployment without approval. Keep this register current as new owner-approved ideas arise; mark completion only with evidence.

## Research-first programme
- [ ] Complete source reading and existing-feature/code/licence audit using [research library](MONTY_RESEARCH_LIBRARY.md).
- [ ] Reproduce simple market, conditional logit, Benter combination and Australian PLS benchmarks on common historical data before advanced models.
- [ ] Test incremental feature groups, adjusted speed, hidden form, uncertainty, race-relative rankings and coherent finishing-order probabilities; record negative findings and prospective results.

## Optimise before expanding — owner-approved priority
- [ ] Audit existing features for data quality, redundancy and incremental predictive value; test removal as well as addition.
- [ ] Prioritise existing-feature interpretation, weighting, calibration, market benchmark and race/value selection before new feature acquisition.
- [ ] Gate each proposed feature on repeatable unseen-race improvement, uncertainty, net ROI/risk, data and maintenance costs, and operational reliability. Record rejected features and reasons; do not adopt complexity for marginal or statistically inconclusive gains. Use shared ablation tests and existing benchmark pipeline to conserve credits.

## Delegated feature pruning — owner approval 25 November 2026
ChatGPT, Work and Codex may independently remove or disable redundant, ineffective or unjustifiably costly predictive factors and research features in development candidates without seeking prior owner approval. Use proportionate evidence (existing tests, ablations, redundancy or documented cost/benefit); retain reproducible baseline and rollback, record rationale and uncertainty, and notify owner afterwards in the next handover with affected features, evidence and impact. Do not treat inconclusive evidence as proof of harm. This authority does not permit changing frozen V6 artifacts, saved baselines, betting rules, safety/data-integrity controls, production deployment, model promotion, billing or merging without existing approvals. No separate approval needed for individual research pruning decisions.

## Shared baseline reconciliation — 26 November 2026

- [x] Reviewed the mandatory protocol at PR234 `6b205a5cab7e79a237d9fd1903a203c72d1bf8f1`; retain its startup/completion rules for current and future development.
- [x] Index completed issue240 workstream `cd775dc07a0a716ecb47a6e4db934c5fb451a72a` as `RUFFIES-240-20261126` in the shared Research Library, including null/negative and blocked findings.
- [x] Update the shared baseline handover with governing, production, trial and audit refs.
- [ ] Identify the separately designated master handover; the current baseline handover is an interim index, not an invented replacement.
- [ ] Complete relevant full-method reviews and academic replications before dependent modelling claims; Australian PLS full text remains an explicit access gap.
- [ ] Require genuinely later prospective improvement and owner approval before model/weight/threshold activation.

PR241 carries an older copied plan plus its additive issue240 section; reconcile it with this newer shared PR234 register before any eventual merge, retaining the substantive audit findings. Both remain unmerged. Keep both test_ruffies and test_pe_trial when eventually integrating their parallel CI additions. The six-day PE trial is untouched. Explicit owner instructions, including the $4 fixed-win progression, supersede older unresolved-cutoff wording. No betting policy change is made here.

## Independent predictive development — 26 November 2026

- [x] P0: Restore and verify the original AU archive, inventory matched context and recheck the pinned place sources, Queensland sectional captures and public PuntersEdge closing lines. Coverage and availability gaps are recorded.
- [ ] P0: Build registration-level, timestamped form and settlement joins, starting with permitted Australian authority data. Source independently complete named-bookmaker snapshots before testing fixed-win value. Keep missing source vintage and unresolved identities explicit.
- [x] P1: Test market, conditional logit, Benter-style combination, maintenance of market-calibration control, completeness-adaptive combination, PLS-inspired control and boosted challenger in four historical folds. Independent history helps standalone form but incremental market benefit is unproven. Exact Australian PLS replication remains open.
- [x] P2: Test a partial prior-start and connection block and four roughie bands. Record insufficient incremental edge and rare-winner sensitivity. No thresholds changed.
- [ ] P2: Isolate trainer-intent contributions on later authority-linked data. Gear/gelding, pedigree, speed/pace and hidden form require verified dated inputs and a separate ablation. Validate named-bookmaker and prospective outcomes on separate cohorts.
- [ ] Obtain genuinely later paired confirmation before considering any promotion or weight change. Existing official approval and all integrity rules apply.

[Draft #242 and evidence](https://github.com/Spankman/Monty-Racing/pull/242), research head `ad47142f9b824d74d05d30cdc467a416ad987229`. Codex data and engineering requirements are in the linked research handover. The six-day PuntersEdge trial remains a separate workstream.

## P0 inference evidence engineering — 26 November 2026

- [x] Staged full private runner/features/contribution evidence with licence gates, encrypted receipt binding and bounded recovery. [Draft #243](https://github.com/Spankman/Monty-Racing/pull/243), engineering head `19f6eede08d71349484fd4594d4c18262d68a3ad`, stacked on #241.
- [x] Historical #236–239 recovery searched existing artifacts, authorised workspace and backup. Original snapshot not recovered; 121 V6/118 V7 omitted runner records remain unavailable. No new provider calls.
- [x] Research-only consumer and diagnostic contracts expose market offsets, calibration, missingness/cancellation and market-normalisation effects without pretending conditional corrections are independent form predictions. Work's #242 remains separate and authoritative for its historical study.
- [x] Local 224 operational, 158 runner and 13 frozen integrity tests passed; all55V6hashes and17,987-runner/1,787-race replay verified. Synthetic-input genuine frozen V6/V7 evidence round-trip verified complete7declarations/12scores,55features and numerical replay <=1.1e-16. Exact-head CI evidence is tracked in #243.
- [ ] Provider-specific private-retention and separate public-display permission, durable owner recovery-key custody, original PE HTTP wrapper wiring and separately approved live acceptance before activation. Public metadata-only delivery when rights absent is explicit, not model NO BET.

[Engineering handover](https://github.com/Spankman/Monty-Racing/blob/19f6eede08d71349484fd4594d4c18262d68a3ad/operations/audit/INFERENCE_EVIDENCE_HANDOVER_2026-11-26.md) and [consumer contract](https://github.com/Spankman/Monty-Racing/blob/19f6eede08d71349484fd4594d4c18262d68a3ad/operations/RESEARCH_INTERFACE.md). No merge/deploy, model/threshold/weight change or interference with trial #235.

### Final engineering acceptance checkpoint — 26 November 2026

Draft #243 final tested head `112703369ad8386df50801627b02b2c656092cf2`: all four CI checks green, 225 operational/158 runner/13 frozen local tests, 25 new contract checks. Native connector artifact download + authenticated private replay verified 24 files/7 declarations/12 scores/both 55-feature matrices, max probability error 1.0061396160665481e-16. [Exact receipt and CI proof](operations/audit/evidence_retention_acceptance_20261126). Synthetic inputs, genuine unchanged frozen engines; zero provider calls, not live acceptance. Historical originals remain missing and licensing/key custody/live PE wrapper approval blockers remain open. Production and trial unchanged.

## Historical evidence and independent validation — 26 November 2026

- [x] Established [MONTY_MASTER_HANDOVER.md](MONTY_MASTER_HANDOVER.md) as the shared startup reference on draft #234.
- [x] Published historical source and feature coverage registers, eight disjoint chronological ablations and the #243 negative check showing the old archive fails verified availability.
- [x] Recovered the full West–Kazakov paper and evaluated a paper-informed eight-component comparison. No market edge demonstrated. Exact PLSGLR replication remains open.
- [x] Registered future Queensland test dates and evaluation rules before outcomes. Test capture and final candidate freeze not yet ready.
- [ ] Secure lawful official identity crosswalks, confirmed publication-time revisions, complete bookmaker vectors and independently settled results. Isolate additional feature blocks after verified acquisition.
- [ ] Freeze candidate manifest or mark 2027 window blocked. No production action without independent evidence and owner approval.

[Draft #244](https://github.com/Spankman/Monty-Racing/pull/244), `29239357579422148091a3320401d5e0572d774c`.

## Engineering readiness integration — 26 November 2026

- [x] Permanent master handover and mandatory startup/update protocol.
- [x] Reconcile #234 shared docs with #241/#243 evidence code; keep #242 research isolated.
- [x] Staged PE original-success-response acquisition wrapper, single-use guard and explicit field/provenance diagnostics; no new live calls.
- [x] Encrypted bounded progress checkpoints, interruption receipt/recovery and cleanup; hard runner-loss limitation explicit.
- [x] Explicit private-delivery blocked outcome preserves genuine inference classification.
- [x] Provider terms review and owner key/private-sink procedures documented.
- [ ] Owner source/cloud-processing confirmation, durable key backup, private sink authentication/access approval and genuinely live/mobile acceptance before deployment.

Current branch `integration/evidence-readiness-20261126` atop #243. [Assessment and rollback](operations/governance/INTEGRATION_READINESS_2026-11-26.md). Exact tests/CI are recorded in the draft PR. Zero provider API credits; trial #235 untouched.


## Operational consolidation staging — 26 November 2026

[Evidence and task register](operations/audit/consolidation_20261126/REPORT.md): decoder/wrong-page authority failures reproduced; separate scratching-source acquisition and batch deduplication staged; settlement repeat/conflict integrity repaired. No absent scratching entry is treated as nil. NSW/WA lawful authority interfaces, independent complete books and strict as-of history remain blocked data dependencies for Work. Active trial and frozen engines unchanged; no paid provider calls, merge or deployment. Reviewed canonical PR234 at3d113582d756edb4edf193b34f308c37517168da. This engineering note supplements the canonical Plan, not a new research programme.


## P0 urgent operational recovery — 27 November 2026

Owner priority supersedes discretionary model work: reliable daily operations, PE primary explicitly authorised, no V8/refit/threshold weakening. Single register [issue260](https://github.com/Spankman/Monty-Racing/issues/260), staged [PR262](https://github.com/Spankman/Monty-Racing/pull/262). [Complete recovery evidence/checklist](operations/recovery/RECOVERY_2026-11-27.md). Production #256–259 correctly shared one Krok capture; PS each included96runner entries but misleading COMPLETED_NO_BET labels. Candidate integrates existing classification repairs, PE allowance/discovery/omissions, provider-bound reuse, one strongest existing-gate roughie and legend. Live run45922818202 at035b1858c0acdfd811605a317678a8f5a4beb323 scored9races through both frozen engines in12.27s;42/63board entries failed quote-clock tests. Detailed delivery remains blocked by public-price rights/private retrieval. Additional free RQ CairnsR4 pilot verifies8declarations/6active/2SCR after mixed-case PDF-heading repair. No matched fresh book/history/value approval, official bets or full acceptance. Code based on #250/#245, not a competing architecture. Work: permitted authority/operator/as-of evidence; Codex: runtime integration. Active trial code/protocol untouched; due11:30 marker launched once as authorised, run45922957288. No merge/deploy/purchase/model or permission change.

### Operational closeout · 27 November 2026

The [final-directive checkpoint](operations/recovery/RECOVERY_2026-11-27.md#final-directive-checkpoint--27-november-2026-brisbane) records dated coverage, TAB poll clocks, live staging results and the private connector/hosted writer split. Use [#260](https://github.com/Spankman/Monty-Racing/issues/260) for remaining acceptance. Predictive model development remains suspended.


## Owner-private delivery integration — 27 November2026

Issue260/PR262 remain canonical. Reconciled concurrent4171885/e11f85c source updates without force pushing; retained one provider join, per-race clock and combined renderer. [Private delivery implementation/setup](operations/recovery/PRIVATE_DELIVERY.md) uses existing owner-only Monty-Private-Archive and native connector, not new infrastructure. Personal PE terms3.4/8.1/8.4 support derived private tickets; public price display/raw research retention remain distinct. Native connector receipt read passed. Hosted archive credential probe45924499300 returned404; secret-list read403. Owner was asked only to configure scoped MONTY_PRIVATE_RESULTS_TOKEN via GitHub UI; no credential requested in chat, no secret/permission mutation. Private publisher/receipt/view/model/scope/expiry/C guards are staged and tested; live authentication now gates provider consumption. No claim of full private ticket delivery until actual command receipts and iPhone retrieval pass. Published freshness contract explains slower card polls; unchanged-price archive audit24/24pairsadvancedpoll, zero new provider calls. Reused verified27-race live report rather than duplicate capture. Frozen55artifacts/V7,300seconds,$4rules and trial unchanged; no merge/deploy, subscription or wager.


## Private command acceptance — 27 November 2026

[Verified command/receipt report](operations/recovery/PRIVATE_COMMAND_ACCEPTANCE_20261127.md), tested code `ab480c4b4fb8ad5f466b26ad86e853d36e6ff1c3`, hosted run45931603064: owner-configured private writer and read-back now work. The earlier404 was an invalid trailing-slash repository endpoint, not proved token denial. Eleven real closed/namespaced staged requests264–274 completed through existing worker, two PE captures,17daily/1single races scored by both frozen engines; private ChatGPT connector retrieved hash-matching fresh slips. C: pending/completed GET-only, real expired check withheld all tickets. All55 V6 hashes unchanged; CI operational/offline passed exact code. No current prices are published in this report. Independent authority/operator/history/value approval still DATA BLOCKED, raw evidence retention NOT_CONFIGURED, full-day TAB reconciliation and ordinary production open-issue/fresh-chat/iPhone/unattended acceptance still outstanding. No merge/activation or trial change; one register remains issue260.


## Operational follow-up — 29 November 2026

[Source-bound review and acceptance limits](operations/recovery/FOLLOWUP_20261129.md): production313–316 still run623d46b because262 is draft/unmerged, not a proven PE fallback defect. Shared Krok capture scored28races; all lack independent authority/history/value/full named-book approval. Read-only C316 returned EXPIRED/no ticket using4GET/0writes/0provider calls. Current free TAB page supplies no server-rendered race data. RQ calendar distinguishes SCST turf from abandoned SCPT; post-jump SCST R7 declaration/scratching parse20/9 but unresolved emergencies, so no retrospective admission. Minimal current-header abandonment guard and regressions staged;273operational/52targeted passed,55frozen hashes unchanged. No new provider credits, ordinary Krok requests, merge/activation, model/rule or trial change. Ordinary PE issue-event and physical iPhone acceptance remain pending approved default-branch integration and genuinely fresh independent evidence. Work owns source reconciliation; Codex owns staged runtime/private delivery.

## PuntersEdge Hobby checkpoint · 30 November 2026

Priority: verify hosted Hobby entitlement from the next existing usage receipt, then compare matched free/paid TAB observation ages by refresh tier and time to jump. Keep the 300-second limit and 500-credit reserve. Published 7,500 monthly credits imply a provisional shared cap of 225 credits/day over 31 days (6,975 used; 525 left), including trial, reconciliation, and single-race costs. Reuse shared board captures and test batched live-window coverage against the official card. Ruffies, blackbook and reconciliation require production evidence before declaring acceptance. After reliability, follow owner order: Trainer Intent, pace/track bias, Enhanced Ruffy Score, gear/gelding, trainer/jockey, distance/class/pedigree, regional patterns, dirt/turf, then V9.

## Parallel reliability and predictive research · 30 November 2026

See the [Master Handover](MONTY_MASTER_HANDOVER.md#parallel-reliability-and-predictive-research--30-november-2026) for the production coverage reconciliation, queue repair, research priorities and independent V8 evidence. The preserved V8 specimen has no working scorer, so no predictive or latency benefit is established.

Owner decision, 30 November: V8 review and development are parked and V9 architecture is deferred. Preserve existing branches and findings. The [focused checkpoint](MONTY_MASTER_HANDOVER.md#parallel-reliability-and-predictive-research--30-november-2026) links the Trainer Intent and historical-input audit. No new predictive lift has been established.

[Priority form recovery](MONTY_MASTER_HANDOVER.md#priority-form-recovery--30-november-2026) precedes predictive expansion. Use the exact availability register and staged prior-start bridge. Frozen V6, research V7 and the existing trial remain in place. No new live availability or predictive lift has been verified.

## Queue deployment and matched form replay · 30 November 2026

[Production and archive evidence](operations/audit/FORM_RECOVERY_REPLAY_20261130.md). #353/#354 deployed; production backlog scan 43.961 → 12.166 s, all five commands completed and private hashes verified. One authoritative register. Retained 584-race replay did not demonstrate incremental benefit over sparse models; 13/43 live baseline and zero newly verified live features. Keep #355/#356 in staging and prioritise timestamped retained-history identity evidence.

[Extended form ablation](operations/audit/FORM_RECOVERY_REPLAY_20261130.md#extended-ablation--30-november-2026) tested the seven staged fields individually and all 30 missing fields in blocks. On 584 retained races, all available inputs raised historical V6 coverage to 37.39/43 per runner, without established incremental lift. Live remains 13/43. No purchase, deployment or trial change. Prioritise timestamped identity and matching data before additional fitting.

### Joint form and latency checkpoint · 30 November 2026

Prioritise a permitted timestamped live form sample with canonical horse identities and frozen-feature compatibility. Keep the single-race latency comparison within an existing acquisition window and retain the 2 December trial reconciliation. [Evidence and reproducible results](https://github.com/Spankman/Monty-Racing/blob/6cff5a30c73f50f51cb3130e745f2fb862710cec/operations/audit/FORM_RECOVERY_REPLAY_20261130.md).

### Daily race coverage and ruffy audit · 1 December 2026

Use the preregistered trial windows to seek permitted as-of field and form evidence, prioritising Bendigo R5 identity and the seven staged features. Reuse an isolated existing-budget single-race window for startup measurement. Preserve 2 December reconciliation. [Evidence and reproducible reconciliation](https://github.com/Spankman/Monty-Racing/blob/1cc0b3f29bc8a5fde640a574c93a375a3bbf9c76/operations/audit/DAILY_COVERAGE_20261201.md).

### Work overnight handover · 1 December 2026

The daily best-bet target is a minimum of three when enough valid candidates exist. Retain all further standard qualifiers. Preserve T−1, independent approval and existing trial schedule. [Handover and acceptance cases](operations/audit/OVERNIGHT_HANDOVER_20261201.md).

### Best-bet dominance replay · 1 December 2026

Use frozen probability ordering while the dominance evidence is inconclusive. Require a fresh timestamped cohort for opposition/form interactions, and complete finishing order and product dividends for exotic validation. [Research report](operations/audit/DOMINANCE_REPLAY_20261201.md).

### Opposition depth and market agreement · 1 December 2026

Keep the production ranking. Reserve additional depth and agreement testing for an independent timestamped cohort. [Test, code and uncertainty](operations/audit/DOMINANCE_RANK_EXTENSION_20261201.md).

### Historical form recovery · 1 December 2026

Prioritise dated authoritative field verification and a stable prior-start join for the recovered market cohort. No additional live features are verified. Keep model promotion and exotic ROI pending suitable chronological evidence. [Report, provenance and reproducible audits](operations/audit/HISTORICAL_FORM_RECOVERY_20261201.md).

### Historical data expansion · 1 December 2026

Validate the 84 candidate markets and extend exchange-only history using the existing Betfair pins; leave 12-month named-book history, genuine form and exotic ROI pending permissions and independent settlement coverage. Do not purchase or deploy. [Source and reproducible report](operations/audit/HISTORICAL_EXPANSION_20261201.md).

### Multi-source historical acquisition · 1 December 2026

Keep the existing $9 PuntersEdge subscription and all other sources free. Prioritise authority joins and genuinely timestamped form on the existing 84 named markets; no full-day weather, inferred finishing order or new predictors admitted. [Acquisition, joins, provenance and limits](operations/audit/MULTISOURCE_HISTORICAL_ACQUISITION_20261201.md).

### Historical predictive intelligence · 1 December 2026

Do not promote the exchange-only index. Verify authoritative dates, fields and offers on the 84 timestamped candidate races, and reserve a genuinely new cohort for compatible form, movement and settlement testing. Free data only; existing $9 PuntersEdge subscription. [Protocol, audited results and implementation](operations/audit/HISTORICAL_PREDICTIVE_INTELLIGENCE_20261201.md).

### Work backup, provider trial and feature handover · 2 December 2026

Verified the owner-private restore of all 16 Betfair files, the PE open archive and full SQLite. Trial enrolment shortfall and verified 26 November subset recorded; remaining scheduled reconciliation pending. Live features remain 13/43. [Evidence and ranked handover](operations/audit/WORK_BACKUP_TRIAL_FEATURES_20261202.md).

### Horse identity and provider trial reconciliation · 2 December 2026

Retain 13/43 live until the seven staged fields pass independent as-of checks. Trial closed incomplete, with 9/12 races and zero independently admitted forecasts. Prioritise canonical identities and timestamped operator/authority evidence without duplicate acquisitions. [Verified results and Cody handover](operations/audit/FEATURE_RECOVERY_AND_TRIAL_FINAL_20261202.md).


### Seven staged form inputs · Cody checkpoint, 2 December

The staging bridge now rejects result-bearing history dated at or before its scheduled start and inconsistent historical market clocks. The frozen builder and weights are preserved. All 13 history-bridge tests passed locally. Seven inputs remain staged, with 13/43 production coverage and zero new live-verified inputs. The [source and trial handover](operations/audit/FEATURE_RECOVERY_AND_TRIAL_FINAL_20261202.md) records the missing durable horse crosswalk and same-snapshot class pair, and the [matched frozen replay](operations/audit/FORM_RECOVERY_REPLAY_20261130.md) records no established incremental lift. Use the existing approved capture budget for the first attested field and prior-start pair. Keep production activation gated on genuine source evidence and validation. Coordinate through #260 and #355.

### Seven staged form inputs · 2 December 2026

Keep 13/43 verified live until the seven staged inputs pass. Start with the explicit benchmark and dated prior-start evidence from an already-budgeted capture. [Acceptance criteria and comparisons](operations/audit/SEVEN_FORM_INPUTS_ASOF_20261202.md).


### Official prior-start integration checkpoint · 2 December

The existing staged bridge quarantines all six prior-start features for a runner when a decision-time official last-start date disagrees with the retained series. The Tipped Off regression leaves six inputs missing for the affected runner and preserves six for the matched runner. Fourteen targeted tests passed. [Official-form handover](operations/audit/OFFICIAL_PRIOR_START_SAMPLE_20261202.md). Historical benchmark corroboration is recorded there. Keep 13/43 live until a retained decision-time capture supports identity and publication gates. Coordinate through #260 and #355.
