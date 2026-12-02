# Monty Racing — Living Development Plan
Owner direction, 25 November 2026. Read before planning Work or Codex sessions. Supplements existing betting and integrity policies; does not override them.

## Mandatory development and research protocol — 26 November 2026
- Apply the startup and completion requirements in [AGENTS.md](AGENTS.md) to current and future development. Keep governing documents, prior findings and workstream commits pinned in the shared handover.
- Review applicable research before implementation and reproduce relevant academic baselines wherever practical. Compare modern alternatives against matched academic, frozen-engine and independent market baselines using chronological leakage-free evaluation. Record negative and blocked runs along with successful ones.
- Keep the [research library](MONTY_RESEARCH_LIBRARY.md), this plan and the shared handover current. The [master handover](MONTY_MASTER_HANDOVER.md) is the permanent entry point; the baseline handover preserves earlier review history.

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
- [x] Permanent master handover established and reconciled with Work; the dated baseline remains historical evidence.
- [ ] Complete dependent exact academic replications on compatible data; Work #244 recovered the full Australian PLS paper, superseding the former access gap.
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

## Final readiness engineering checkpoint — 26 November 2026

Draft [#245](https://github.com/Spankman/Monty-Racing/pull/245), exact tested head `fd901172448f0197b5adb69d8c196660a416f1f6`: allfourCIchecks green;239operational/158runner/13frozenlocaltests;39evidencecontracts. Native connector download+independent private decryption/replay verified base24files and syntheticPE26files,7declarations/12scores each,both55features,allmodelpins,and checkpoint salvage. Maxprobabilitydifference1.0061396160665481e-16. [Receipts/CI/aggregate proof](operations/governance/readiness_acceptance_20261126). Synthetic transport, genuine frozen engines;zero liveproviderAPIcredits,no live/iPhone acceptance. Source/cloudprocessing/private-display scope,keybackup,approvedprivate-deliveryauthentication and separatelyauthorisedlivevalidation remain deployment blockers. [Work input/identity handoff](operations/governance/WORK_INPUT_CONTRACT.md). Production/trial unchanged;no merge/deploy.

## Final operational readiness planning — 26 November 2026

- [x] Review current master/owner rules, #245 dependencies and Work #244 without repeating model experiments or live probes.
- [x] One [owner approval checklist](operations/readiness/OWNER_APPROVAL_CHECKLIST.md), unsent provider drafts, private sink/history conditions, iPhone custody steps, genuine live acceptance matrix, costs and rollback prepared.
- [x] Confirm current #226 head is already an ancestor of tested #245; no duplicate integration required.
- [x] Identify real remaining boundaries: private routing, paired-ticket publication, PNG/approved assets and unverified monitor activity. No new source-code defect demonstrated or speculative runtime change made.
- [ ] Obtain provider/cloud/archival confirmation and owner-approved private access/key backup; then scoped routing/presentation work and separately authorised live/iPhone/schedule acceptance.

[Consolidated report](operations/readiness/FINAL_OPERATIONAL_READINESS.md). No provider API credits, permission/secret changes, trial changes, merge or deployment. Existing #245 exact-head CI/replay evidence reused honestly.

## Historical data acquisition and December preparation — 26 November 2026

- [x] Verify free Racing Queensland historical meeting/race and horse/role endpoints. Publish 23-source and 79-feature coverage register, tested aggregate and bounded parser. Recover 68/97 issuer-scoped identity links across nine races and record 29 unresolved rows.
- [x] Check West–Kazakov appendix/input mismatch and record data and PLSGLR requirements. Do not fit again without compatible new data.
- [ ] Obtain dated declared/changed/final revisions and repeat identity observations, then build verified separate prior-start, trainer and jockey performance histories. Obtain rights before any wider collection.
- [ ] Add documented earlier gear/gelding, pedigree, grade, distance, speed, pace and interference only where source timing and identity pass.
- [ ] Authenticate independently published official outcomes and complete named fixed-win books. Exercise authorised shadow preparation only within existing permissions. Document the candidate freeze and fit-through-29-November/December calibration gates or mark the January–March cohort BLOCKED. No test-cohort tuning.

[Draft #246 at 49d9676](https://github.com/Spankman/Monty-Racing/pull/246). No refit or market-edge claim, paid product recommendation, new live API credits, merge, deployment or trial modification.

## Data quality and independent predictive science — owner alignment, 26 November 2026

Use the [audit disposition register](operations/audit/GROK_AUDIT_RESPONSE_2026-11-26.md) for evidence, responsibilities, dependencies and acceptance. Indicative effort: **45%** data verification, **20%** independent form modelling, **15%** academic replication, **10%** operational reliability/simplification, **10%** validation/statistics. Actual sequencing follows admissible data and readiness.

- [ ] Work P0: prospectively dated authority captures, scoped identities, repeated horse/role histories and independently settled results. Exhaust lawful free/current archives. Count admissible records and exclusion reasons ahead of download totals. Preserve #246 pilot limits.
- [ ] Work P1: odds-free race probabilities, followed by strictly earlier-fitted Benter and calibrated-market comparison. Keep frozen V6/V7 as references. Use new meaningful evidence or registered research gaps before additional builds.
- [ ] Work P1/P2: stage shrinkage, Plackett–Luce, explicit favourite–longshot stability and exact West–Kazakov research as data permits. Preserve all existing research indices and transparent no-quota roughie diagnostics.
- [ ] Codex: improve as-of quality and existing private delivery/one-capture workflow with measured end-to-end acceptance. Reuse evidence and result routing, avoid duplicate queues and preserve guards. Keep [one owner checklist](operations/readiness/OWNER_APPROVAL_CHECKLIST.md). Major redevelopment requires an evidenced blocker.
- [x] Assess preliminary [Queensland sample size and statistical power](operations/audit/QLD_VALIDATION_POWER_2026-11-26.md). Unmet readiness remains open. Record BLOCKED if gates fail and preregister any distinct follow-up before its outcomes. No change to dates, endpoints, safeguards or the separate six-day trial.

### Codex independent arithmetic verification — 26 November2026

[Draft #249](https://github.com/Spankman/Monty-Racing/pull/249), branch `research/audit-alignment-20261126`, supplements Work’s canonical audit register/power study; it does not introduce a competing register, prospective cohort or model variant. Reviewed/reconciled shared6921bf47ed48401175762fff25100e860ff70865. Independent SciPy/NormalDist checks match primary sample counts, with maximum log-loss-power difference5.91e-6 and binomial probability difference4.67e-7 attributable to rounded published output. SD/design/alpha/rare-event sensitivities are hypothetical; actual eligibility/variance/power remain unverified. Six mathematical regressions and byte-identical local reruns passed; exact final-head CI tracked in the draft.

Verified55originalV6hashes and pinnedV7 unchanged;no refit,newprediction,providercredits,spending,credential/permission changes,trial mutation,merge or deployment. Work owns verified-data/science;Codex owns supporting contracts/minimal reliability. The already-authorised data-first scientific sequence and indicative45/20/15/10/10priorities remain in the existing Plan. Existing owner checklist remains the only operational approval list.


## Owner-approved provider investigation — 26 November 2026

- [ ] Work P0: reconcile the existing canonical source register (no duplicate register) with Punting Form, RacingZone, Racing and Sports, Everyrace (Wizard/Superform), Australian Stud Book, Form Focus, Racenet, Punters.com.au, Racing Australia and state authorities. Retain existing Betfair, Krok and PuntersEdge entries. Investigate historical depth, machine-readable/bulk/API access, individual sectionals and positions, weights/claims, gear/gelding, pedigree, regional coverage, identities, publication/revision times, private modelling/backtesting/cloud retention rights, cost and strictly admitted rows. Free lawful sources first; no purchases or additional provider credits. Codex supports existing contracts only. Report verified findings and gaps in the next handover. [Owner instruction](https://github.com/Spankman/Monty-Racing/pull/234#issuecomment-7186406139). No trial or model changes.


## Operational consolidation — owner approval 26 November 2026

Day 1 trial report: 12/12 captures, both frozen engines scored, zero admitted forecasts and zero settlements. [Run 45736491530](https://github.com/Spankman/Monty-Racing/actions/runs/45736491530). Owner priority: make Monty reliable, economical and demonstrate net financial performance; defer discretionary redevelopment.

- [ ] Codex P0: diagnose Rockhampton authority FileNotFoundError from existing evidence; repair existing interfaces on separate staging branch, with regression proof. Support NSW/WA authority integration, field/emergency status and named complete fixed-win book verification; reuse existing contracts.
- [ ] Work P0: identify lawful independent NSW/WA/QLD authority and operator evidence, historical as-of compatibility and verified settlement sources. Compare PE/Krok matched freshness, completeness and actual credit cost using existing trial receipts. Distinguish missing evidence from provider failure.
- [ ] ChatGPT: track verified selections, settlements, win/exotic ROI separately, actual versus paper results, and operating costs; review exact repair evidence and maintain shared handover.

Preserve six-day trial protocol and branch, frozen models, selection rules and verification gates. No extra provider calls, purchases, merge, deployment or permission changes authorised. No forced bets or stake increases to recover costs. Repairs staged only; report blockers and measured acceptance, not assumed profitability.


## Operational consolidation repair handoff — 26 November 2026

Codex draft [#250](https://github.com/Spankman/Monty-Racing/pull/250), tested staging head `d005d711d1237c63ba3a5f72e98fa108336db4e8`, based on #245. [Report/register](https://github.com/Spankman/Monty-Racing/blob/d005d711d1237c63ba3a5f72e98fa108336db4e8/operations/audit/consolidation_20261126/REPORT.md). Day1 RQ failure has two causes: missing pdftotext runtime and missing scratching panel on race-detail HTML. Separate meeting-page acquisition, actionable decoder diagnostic, Rockhampton mapping and batch dedup staged; a trial runtime patch is review-only and not applied. Post-jump free RQ meeting page200 still has no explicit race2 nil-scratching state, correctly blocked. Settlement now preserves repeated results, rejects conflicts/tampering and retains all admission gates. Local244operational/33targeted/13frozen passed;55originalhashes unchanged. Exact-head CI green: [244 operational](https://github.com/Spankman/Monty-Racing/actions/runs/45812143753), [158 runner and6V7](https://github.com/Spankman/Monty-Racing/actions/runs/45812143742), all atd005d711d1237c63ba3a5f72e98fa108336db4e8. Runtime patch applies cleanly to trial8468904 but remains unapplied. Work owns lawful NSW/WA/source-status and independent named-book evidence plus strict as-of history; no duplicate source acquisition programme. Zero paid APIcredits;one free authority HTML investigation. Active trial, production, models, thresholds and existing future preregistrations untouched. No retrospective Day1 admission or profitability claim;merge/deploy/trial patch require owner approval.

### Day 1 consolidated status — 26 November 2026

- [x] Work: independently review 12 capture receipts plus plan and results receipts, reconcile all eight blockers and compare matched quote timing/completeness and metered credits. [Evidence and financial handover](operations/audit/DAY1_DATA_QUALITY_AND_FINANCE_2026-11-26.md).
- [x] Work: initial owner provider review and update of the [existing source register](https://github.com/Spankman/Monty-Racing/blob/3082454a61f0cee1f905eed740c748256aea34a1/operations/audit/HISTORICAL_SOURCE_COVERAGE_2026-11-26.csv) (#246). Remaining archive depth, rights, acquisition costs, timestamp semantics and true coverage stay open on that register.
- [ ] Work and Codex: establish independently verified named-book price and Queensland final authority field/changes/history first; confirm exact NSW and WA authorised authority routes and Australian operator pool settlement. Six-runner Rockhampton GPS and one Geraldton operator sample verified retrospectively. Zero new as-of model rows, zero admitted forecasts and zero independent settlements. Codex stages via #250 and #245. Leave the six-day trial alone.
- [ ] ChatGPT and Work: reconcile verifiable account costs and actual stakes/returns once accessible. Continue using the existing prospective evidence ledger. Report actual, paper and exchange proxy separately; separate win/quinella/trifecta/first-four returns and exposure, retain uncertainty and costs. A$0 incremental data target. Resume model testing only with newly admitted independent form coverage. January gates and cohort remain unchanged.


## Owner-approved market benchmark requirement — 26 November 2026
Monty must demonstrate incremental predictive and financial value beyond following market favourites. Extend existing evaluation (not a new plan): compare market favourite win, market-ranked boxes under identical $4 progression, odds-free form rankings (exclude current and lagged odds), separate market-history arm, combined form/market rankings and value-filtered selections on matched eligible races. Measure top-pick agreement, rank correlation, top-k overlap, divergence outcomes, coverage, paired race-level log loss/calibration and verified win/exotic ROI with uncertainty and operating costs. Test existing $4 progression against comparable fixed win and box strategies using actual combination costs, matched verified prices/dividends and no lookahead. Apply progression to model rankings, not market rank; do not force divergence or roughies. Retain existing preregistered primary endpoint and sealed cohort; additional comparisons secondary or separately preregistered. No frozen engine/rule/trial changes, purchases or deployment authorised.


## P0 urgent operational recovery — 27 November2026

Owner primary-provider switch and genuine tests are authorised; discretionary model development suspended, no V8. Single authoritative [recovery register260](https://github.com/Spankman/Monty-Racing/issues/260), [draft262](https://github.com/Spankman/Monty-Racing/pull/262), tested candidate `3912b5021e94af3f3d9090e12ed4d01baca370b6`. [Complete evidence, acceptance checklist and rollback](https://github.com/Spankman/Monty-Racing/blob/3912b5021e94af3f3d9090e12ed4d01baca370b6/operations/recovery/RECOVERY_2026-11-27.md). Reuses #255 provider routing and #250/#245 staged engine/evidence repairs. #256–259 truly shared one Krok input; PS slips each contained96runner entries, obscured by COMPLETED_NO_BET headings. New runtime classifies genuine assessments separately from approval, selects PE explicitly, prevents Krok cache reuse on cutover and records per-race omissions. Existing-gate roughie shortlist limited to strongest per race; no lower thresholds or forced selections. Frozen55hashes/V7unchanged.

Genuine live [45922818202](https://github.com/Spankman/Monty-Racing/actions/runs/45922818202) at035b1858c0acdfd811605a317678a8f5a4beb323:12.27s,PEdiscovery62same-dayraces/9venues;63boardrows,19freshcompleteTABfields/5venues,9eligiblepairedscores/4venues.42boardrowsfailobservationclocks;no retimestamping or extendedfreshness. Allfourcommands/twoscopedprojections generated transiently;aggregatehashes retrieved via nativeconnector.5measuredcredits,onecostheaderunknown,lastbalance1356. **Not production issue-to-private-slip acceptance**;source rights/private detailed retrieval remain blocked, no qualifiedbet/value/history admission. Additional three freeRQdocuments verify CairnsR4eightdeclared/sixactive/twoSCR after mixed-case/numeric PDF-heading fix;nomatchedfreshPEvector or officialbet claimed. Local251operational/13frozen tests;initialruntimeCI250/158/6passed;finalheadCIinPR.

Work: lawful authority/operator/as-of historical inputs via existing source register; no duplicatedruntime implementation or paidacquisition. Codex: minimal integration/private-delivery and source contracts. Already-authorisedPEchoice needs no repeated approval; production activation remains blocked by actual coverage, independent evidence and lawful private ticket delivery, not a proposal to buy more infrastructure. Do not disable licence guards or manufacture permission references. Master/Plan/Library remain canonical;issue260isits execution checklist.

Separate due11:30trial phase executed once: exactplan21e180c58f1e17886d576a16f5da8b3764a39a3763e61cb1f679676f0e7644e8,launch65b5531797f0d54ddccff684a5420c591c5f0c20,[run45922957288](https://github.com/Spankman/Monty-Racing/actions/runs/45922957288),earliestT6012:24Brisbane. Hostedjobwaitingforwindows;no completedcapture claim. No trialcode/protocol/races/budgetchanges. Production remains623d46b449e46cfc5fa63b633c3f19b404bba41a;no merge/deploy,purchase,permission/secretchange,wager orprofitabilityclaim.


### Private operational delivery checkpoint — 27 November2026

- [x] Codex: integrate existing #263 improvements into canonical #262 without duplicate provider/combined architecture; stage owner-private derived publisher, receipt/expiry/model/scope checks and read-only C. Tested head3166d9bf8ef8bf186367d29f9db7ab534c4b5c4b;265operational/158runner/6V7CIpassed,13frozenlocal;55originalhashes unchanged.
- [x] Verify existing private repository/native connector text read and personally permitted derived-ticket licence scope. Preserve separate raw-retention/public-display restrictions.
- [ ] Owner: configure only MONTY_PRIVATE_RESULTS_TOKEN through GitHub UI, fine-grained ContentsRW/MetadataR restricted to existing Monty-Private-Archive. Owner will seek ChatGPT setup guidance; credential not yet configured. Hosted final preflight45927694180 failed closed before provider calls. No secret/permission mutation by agents.
- [ ] Codex after authentication: actual request-to-private-receipt/slip acceptance for all commands, C and combined ticket; final production activation/iPhone check. No projection-only success claim. Work retains authoritative operator/history/value evidence obligations through the existing source register.
- [ ] Official qualification remains blocked until those evidence/value requirements pass; do not invent daily confidence thresholds, substitute market favourites or force roughies.

See [one recovery register260](https://github.com/Spankman/Monty-Racing/issues/260) and [private setup/evidence](https://github.com/Spankman/Monty-Racing/blob/3166d9bf8ef8bf186367d29f9db7ab534c4b5c4b/operations/recovery/PRIVATE_DELIVERY.md). PE primary already authorised;no repeat provider-choice approval,paid plan or new infrastructure proposed. Trial unchanged.


## Verified private command milestone — 27 November 2026

Codex evidence: [full command matrix/receipt hashes](https://github.com/Spankman/Monty-Racing/blob/cd294cf/operations/recovery/PRIVATE_COMMAND_ACCEPTANCE_20261127.md). Tested runtime `ab480c4b4fb8ad5f466b26ad86e853d36e6ff1c3`; documentation `cd294cf` in draft PR262. New owner-configured private token works: hosted write/read-back and native ChatGPT retrieval of genuine fresh derived slips passed. The earlier404 was a repository-root trailing-slash code defect, corrected with route regressions. Requests264–274 (11daily/PS/alias/single variants) all reached COMPLETED_ASSESSMENTS using two PE captures;17daily races and Cairns4 scored through both frozen engines, private hashes verified. C remained GET-only and real expiry withheld selections. No additional secret/permission action is requested.

This is isolated closed/staging issue→existing worker→private delivery proof, not ordinary production open-issue/iPhone acceptance. Queued-to-terminal69–102seconds; actual submission510–555seconds included staging setup, so the ordinary1–2minute target remains unproved. Independent authority/operator/history/value approval remain DATA BLOCKED; full-day schedule reconciliation and complete raw evidence sealing remain incomplete. Work owns those evidence joins/coverage; Codex owns integration/private delivery; ChatGPT/owner must validate ordinary fresh-conversation/iPhone operation after explicit activation approval. All55frozen V6hashes unchanged, V7research-only, no model/rule/trial changes, merge or activation. One recovery register remains issue260.


## Ordinary-command routing follow-up — 29 November 2026

[Codex verified source/routing evidence](https://github.com/Spankman/Monty-Racing/blob/f75d8b8/operations/recovery/FOLLOWUP_20261129.md) in canonical draft262: production313–316 used unchanged main623d46b/Krok because PE integration remains unmerged. No claim that staged PE silently fell back. All4shared one capture/28pairedscores; independent field/history/value/named-book approval missing. Real C316 returned EXPIRED/no ticket,4GET/0writes/0provider calls. At19:42Brisbane no future race was established in the retrieved scored set; no post-jump acceptance or extra paid capture manufactured. Free TAB HTTP200 contained only a JavaScript shell. Official RQ distinguishes SCST turf from abandoned SCPT; post-jump R7 field parse20declarations/9scratchings still has unresolved emergencies. Work: retain these source/status distinctions and provide current independent operator/history/all-day reconciliation evidence.

Only new code is a current-authority-header abandonment rejection (not historical mentions);273operational/52targeted tests passed and55original V6hashes unchanged. Exact-head CI recorded in262. No production/model/rule/trial change. Ordinary PE issue-event requires approved default-branch integration; physical iPhone/fresh-conversation acceptance remains genuinely unperformed. No new provider-choice, token or infrastructure approval is requested. Private delivery proof27Nov stands; do not rerun closed staging matrix as ordinary production proof.


## ACTIVE PuntersEdge production cutover — 30 November 2026

Supersedes earlier staged/no-activation status ONLY for the explicitly owner-approved source/transport cutover. [Exact production evidence/receipts](https://github.com/Spankman/Monty-Racing/blob/8315e4d8340d00f6a0d564fd0d3b6dc29317f533/operations/recovery/PRODUCTION_CUTOVER_20261130.md). PR262 merged into its dependency, then root PR327 activated main3a688a1; justified live fixes in333 deployed main `a3adae1cec50ff71a17d7cdae5cfab33bbae3a1d`. Tested code `c1dd11eff74b4a3df5211cf534a0d06884cd0e12`, green operational/offline CI; production identical code tree.55originalV6hashes unchanged, V7research-only; trial branch/protocol/workflow/races/automation untouched. No subscriptions/purchases/secret or account changes.

Genuine ordinary native ChatGPT issues334RM6/335RM7/336RM6PS/337RM7PS/338RM6Tamworth1 → default-main issue workers → fresh private native connector retrieval all completed.63/99/99/101/116seconds submission-to-terminal. Shared daily capture00:25:01UTC; scoped paired capture00:26:10UTC. C pending2GET/completed20GET,0writes/0provider calls. Private receipt/file hashes verified while fresh. Private writer no longer blocked; no new token setup needed. Physical owner iPhone/fresh-chat and actual unattended schedule remain unverified; don't claim24/7full acceptance.

PE's horse category admitted Globe Derby; it is now explicitly quarantined pending discipline verification. Transient GitHub index timeout now retries/defer safely rather than treating unknown state as missing/duplicating inference. Current26board rows:18staleTABpoll exclusions,2discipline quarantines,6freshusablefields/3venues;5existing race-type exclusions leave TamworthR1pairedscore. Coverage NOTcomplete. Fresh NSWauthority matching5active/2SCR succeeded before jump, after original inference; no retrospective admission. Complete5runner TABfixedWin vector observed00:24:54UTC, but independent operator/history/value approval remains missing. V6PROVISIONAL, V7RESEARCHONLY, bettingDATA BLOCKED/zero qualifiedwagers. No silent Krokfallback or forced bets; source cutover can stay active independently of qualification.

Work: provider stale-poll/discipline/coverage reconciliation, contemporaneous authority/operator and compatible historical evidence through issue260. Codex: maintain minimal runtime/private delivery; no unrelated model work. ChatGPT: issue exact supported commands/read receipts+originalexpiry, never print stale slips as live; owner verifies actual iPhone display from a fresh conversation. Rollback must be explicit reviewed Git reversion; preserve all failed/successful immutable receipts.


## Deployed daily best-bet / ruffy exclusion — 2 December 2026

Owner [decision7330521178](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7330521178) and chat clarification are implemented in [PR384](https://github.com/Spankman/Monty-Racing/pull/384), deployed main `967f20150a7382301a8656f216d9080ebc4febfd`. Final tested head `f87170c06d2cd5521abd5bf36c9a6c3011e4db02` passed operational/offline CI; actual merged main (including concurrent PNG-delivery changes) passed299offline operational tests,55originalV6hashes unchanged. No provider calls/purchases/retraining.

[Authoritative permanent selection rule](https://github.com/Spankman/Monty-Racing/blob/967f20150a7382301a8656f216d9080ebc4febfd/SELECTION_RULES.md#daily-best-roughies--owner-directive): finalise daily best bets first, including provisional/exotic races; exclude those country/meeting/race IDs before standalone daily ruffy audit/ranking/filling. $10floor,one per race,all data/freshness gates remain hard; fewer than3is valid. Keep additional standard qualifiers and existing genuine-score progressive fill. A longshot may remain an exotic leg alongside the best bet, but is not a separate best ruffy of the day. V6combined source,V7research-only. Raw research scores/rankings,history and single-race behaviour unchanged.

[Offline archive evidence/report](https://github.com/Spankman/Monty-Racing/blob/967f20150a7382301a8656f216d9080ebc4febfd/operations/recovery/DAILY_RACE_EXCLUSION_20261202.md):27NovV6/V7each replace1overlap while retaining3;30Novsingle-race archive yields0ruffies;25Novanomalous fixture staysblocked. New receipt policy best_bet_race_precedence.v1 binds matching best-bet/ruffy cohorts; performance guard rejects overlapping new-policy entries without rewriting historical receipts. Tests cover all dailyviews,combined/private tracking,exotic and scope invariance. Issue260 remains coordination register; no duplicate model research. Existing provider/independent qualification limitations are outside this policy repair.
