# Permanent scorecard · engineering and recovery checkpoint
Owner directive 8 December · Cody #561 · coordination #260

Six existing private daily cards (1–6 December) yielded 611 rows, 68 marked unsettled. These are reported scorecard rows including baseline, overlay, V6/V7 and benchmark rows; they are not a count of unique published selections, verified wagers or inception coverage. No card was found at the expected 7/8 December paths. Full run directories, original slips and blackbook history still need an immutable publication inventory. An unavailable or missing record remains unverified. No historical picks were reconstructed.

The existing nightly workflow is staged for 19:00 Queensland time (09:00 UTC), processing today's Brisbane date first, then eligible pending recent dates, at most one results date per invocation. This preserves bounded acquisition but pending dates can be delayed by today's work. Late-race closure still needs a permitted settlement snapshot or approved recheck budget and delivery acceptance. Schedule events can be delayed by GitHub. No extra schedules, calls or paid services were activated.

The existing private daily card now hashes its paired archived forecast before admitting a receipt, leaves ambiguous, incomplete or missing-dividend results unresolved and preserves last-known settled rows when a later response is incomplete. Box duplicates with the same membership are deduplicated independent of ordering. Git history preserves revisions of daily views. Private cumulative JSON and a mobile daily/lifetime Markdown view derive from archived cards, with daily, ISO weekly, calendar monthly, yearly and lifetime cohorts. They retain model, overlay/baseline, best/roughie, exact qualification, bet type and benchmark separation. ROI and strike exclude unresolved results. Legacy cards are labelled archived historical estimates. Receipt linkage alone does not prove first publication; reuse #564 before certifying inception recovery.

Provider final results are not independently attested authority settlements. Unknown scratch, dead heat, omitted placing and missing winning price stay pending. Exact refunds/voids, book deductions, market commission, true place bets, single-race and blackbook admission, live owner notification, publication-ordered losing streak/drawdown and actual owner-confirmed wager ledger are not yet implemented. No actual wagering is inferred. The approval-grade next step is a complete private receipt inventory plus scope-specific verified settlement and the independent publication checks in #564. Owner review and hosted acceptance are needed before rollout.

Eight local tests passed: `python -m unittest -q test_scorecard test_scorecard_rollup`. Zero provider calls, expenditure, merges or deployment.


## Archive-backed rollup and late replay

Pinned private archive commit `31b1649318ede5fd7b9b0dc623eac01452ed0a90`. Checked every date from 26 November through 8 December and independently recomputed Git blob hashes for all eight present cards. Two cards were empty. The populated cards contain 611 rows, 543 marked settled and 68 unresolved; 24 rows lack a reliable engine identifier and remain separately classified. These counts include overlays, baseline and market comparisons. Missing cards: 26, 28 and 29 November, 7 and 8 December within the sampled range. This does not establish all published runs or dates since inception.

Owner readback: `python -m operations.scorecard PRIVATE_CHECKOUT --archived-report markdown` (or `json`) performs no API calls and requires no writer credentials. Zero-cost late replay: place independently verified, dated cached settlement JSON in the existing private checkout directory `scorecard-inputs`; each envelope has `date`, `country`, `source_reference`, `truncated` and `results`. The staged second schedule reuses such snapshots only; fixtures prove a late final result upgrades an unresolved row and unchanged snapshots do not trigger another write. The cache producer and real privately hosted late run remain unverified. All 11 local tests pass. Full inception and authority settlement, place/single/blackbook coverage, true wagers, drawdown/losing streaks and owner push delivery remain outstanding. No activation.


### Historical receipt attribution and acceptance update

Pinned private archive `31b1649318ede5fd7b9b0dc623eac01452ed0a90`. All five original receipts for 24 legacy rows are present. Seven variant/selection matches are unique to V6 (2 on 1 December, 5 on 2 December); 17 match both V6 and V7 and remain engine-unverified. Older scorer #432 enumerated V6 only, but the precise emitting build is not authenticated for the ambiguous rows. Readback assigns the seven only in the derived rollup. Original cards remain unchanged.

All ten inspected command issues on missing-card dates had terminal evidence. On 26 November, #247/#248 were scored no-bet scoped requests. On 28 November, #313–316 all reused `46196611589-1-314`; they are one shared capture, not four bets. An additional set of scoped requests exists on that date and is not exhausted by this sample. On 29 November, #317 failed and #318 scored no bet. On 7 December, #601/#602 private receipt SHA-256 values independently matched their terminal announcements. The #601 receipt contains three best and three roughies per engine; #602 contains one best per engine and no roughies. Baseline copies are tracked independently, not extra selections. Neither daily card nor complete proof of distinct pre-race publications or matched settlement was found. The 8 December search returned no matching issue or archived card in the observed window. A missing card is not evidence of zero selections.

The 68 unresolved archived rows identify 14 dated races across 4–5 December (after venue normalization), with repeated source/model/benchmark representations. An authoritative, provenance-bound cache for those races was not available; the provider calls remain off. The remaining 543 outcomes are legacy statuses, not independently certified here. No settled row or selection was invented. The cumulative preview now has 611 rows split into 543 previously settled and 68 unresolved, with 17 engine-unverified rows. Scope for inception, single/place/blackbook, actual bets and streak/drawdown remains incomplete. No owner approval for deployment requested.

Twelve local tests pass. The added regression checks unique match, shared-model ambiguity and odds mismatch. No paid calls, spending, live execution or activation. Next use the existing approved private results path to feed official results only with settlement provenance and verify the 19:00 and late workflow end to end. Leave Kash deferred.


## Official settlement reconciliation · Claude · 8 December (owner brief "Scorecard final reconciliation")

Base: PR #617 head `66cc2ec32d555260e7bc2ee014ace0e0276fc14e`; private archive `monty-operational-private-results` @ `31b1649318ede5fd7b9b0dc623eac01452ed0a90` (read-only; 119 receipts, 27 Nov – 8 Dec).

**Source.** Racing Australia official results pages (`FreeFields/Results.aspx`), 45 meeting pages for every meeting with a receipt selection on 1–7 December. They give finishing order, saddlecloth numbers, scratchings, abandonments, dead heats and starting prices, but no dividends. Every jump time and runner name matched the archived forecasts. Plan B/C attempts: TAB historical-results API (blocked: bot wall); the PuntersEdge results archive `pe-results-research` (CMS-encrypted, ends 3 Dec); the private PE form cache (one usable result row, which agreed). Raw pages, SHA-256 hashes and derived snapshots are private (licensed) and were handed to the owner. None are committed here.

**68 unresolved rows / 14 races, all resolved.** Esperance and Port Lincoln (4 Dec) were officially abandoned after race 2. Their 6 races (25 rows) are VOID (refund), not losses. The other 8 races settle 43 rows: 4 WIN (Randwick-Kensington R6 roughie, official SP fallback because no fixed price exists), 24 LOSE, 15 MISS. No exotic among them hit, so no dividend was needed.

**543 legacy settlements independently checked.** 532 match the official result exactly. 11 were wrong and are corrected: 10 rows had settled a **scratched** selection as LOSE/MISS (now VOID), and 1 favourite-benchmark WIN ignored a **dead heat for first** (Townsville R4, 3 Dec: 2.60 → 1.30). No legacy result contradicted official placings.

**17 ambiguous engine identifiers.** Rescoring each day from its original receipts through the existing `--cached-results` path gives every row its engine from the receipt list that published it. Legacy engine-less rows are dropped only when a receipt-attributed row for the same pick exists. Result: 741 rows, **0 ENGINE_UNVERIFIED**. A pick both engines published counts once per engine, never summed across engines.

**Coverage.** Receipt-tracked selections begin 27 Nov (no receipts for 26/28/29 Nov; 27 and 30 Nov receipts carry no selections). 7 Dec is now scored (60 rows). Still pending: 4 rows (7 Dec Tuncurry R3 trifecta box, an official HIT with no dividend source reachable without a ~2-credit provider call) and 8 Dec (not yet raced). Receipts hold only daily best bets and roughies. No single-race, place, blackbook or owner-confirmed wager records exist anywhere in the archive, so those categories have no data and are not reported as zero.

**Code** (this branch):
- `operations/scorecard.py`: VOID for official abandonment and scratched selections; boxed combinations with a scratched leg are refunded; WIN dead heat pays dividend ÷ dead-heaters; abandoned results are indexed; legacy rows are superseded by receipt rows; `scheduled_start` is added to rows.
- `operations/scorecard_rollup.py`: void count, longest losing streak and max drawdown in jump order, average winning return.
- `operations/official_results.py`: offline converter from RA pages to the existing cached-snapshot envelope (no fetching, scheduling or publishing). A supplied dividend must name its source.

Tests: `python -m unittest -q test_scorecard test_scorecard_rollup test_official_settlement`: 19 pass (7 new). Cost: $0, 0 PuntersEdge credits. The only network reads were 45 Racing Australia pages plus calendars, through a personal environment that allows only `www.racingaustralia.horse` and `api.beta.tab.com.au`.

**Not done / owner decisions.**
1. Writing the rebuilt cards and snapshots into the private archive (push to Monty-Private-Archive was refused in this session). The owner holds the bundle.
2. Whether the 13:00 UTC cached-only run may retain Racing Australia pages automatically, as the approved official results-cache producer. It is not wired.
3. A ~2-credit dispatch `rescore=2026-12-07` for the Tuncurry dividend.
4. Hosted end-to-end acceptance of the 19:00 and late schedules, which has not been run from here.

Deployment remains unapproved.

**Late re-settlement (owner decision, 8 Dec).** The owner chose to let the 13:00 UTC cached-only run re-settle every day from `scorecard-inputs`. Before this change the run skipped days with nothing pending and settled at most one date per night, so the corrections for 1, 2, 3 and 6 December would never have been applied. A new or changed snapshot now makes a settled day eligible, and cached runs (no provider cost) settle every eligible day in one invocation. An unchanged snapshot still writes nothing, and provider runs stay at one date per invocation. Regression test: `test_late_cached_run_corrects_settled_days_in_one_invocation`. 7 December is excluded from the staged inputs because the provider card (owner-approved rescore, archive `816bd75`) already agrees with the official result and carries fixed prices and the trifecta dividend.

## Owner approval — permanent scorecard deployment · 8 Dec 2026
The owner explicitly approved four things:
1. Committing the reconciled scorecard bundle to the private archive.
2. Automatic retention of permitted Racing Australia results for nightly settlement.
3. About 2 PuntersEdge credits for the 7 Dec rescore, and no other new spend.
4. Merge and activation of the scorecard once acceptance passes.

**Done (Claude):**
- #617 was merged at `176e772`.
- The 7 Dec rescore was run at archive `816bd75`. Tuncurry R3 trifecta was settled with its dividend, and no rows are pending.
- Zero-cost cached dispatch was added in #619 (`7fc4fbe`).
- Cached re-settle [run 47956775481](https://github.com/Spankman/Monty-Racing/actions/runs/47956775481) wrote corrected 1–6 Dec cards to archive `132733e`…`428c333`.
- Independent read-back:
  - Every card matches a local dry run, with the provider blocked.
  - 741 rows: 0 unsettled, 0 ENGINE_UNVERIFIED, 35 VOID (abandonments and scratchings).
- Schedules are live on main: 19:00 Brisbane (09:00 UTC, provider) and 23:00 (13:00 UTC, cached only).

**Open gaps** (unverified, not zero):
- Place selections and blackbook selections are not captured as categories.
- Single-race requests are scored from their receipts, but are not labelled separately from the daily board.
- The Racing Australia snapshot producer is not wired to run automatically.
- The nightly report is written to `scorecards/latest.md` in the private archive; there is no push notification.
- The first scheduled 19:00 run is still to be verified.

### Simplified running scorecard · Claude · 8 December
Owner directive "Simplified running scorecard" (Codex ran out of credits; Claude completed it). Branch `claude/simple-scorecard` from main `f9a9c22`, carrying Codex `9f71d1b` (SC readback).
- **Scorecard 1 (daily bundle)**: published `daily_best_bet_tracking`/`daily_roughie_tracking` picks, as before.
- **Scorecard 2 (individual races)**: `operations/race_publications.py` recovers owner-requested single races from existing receipts. A race counts only when its forecast carried `single_race_assessment` at publication, the engine scored it, and the receipt-hashed owner slip shows every runner (no "No current selections"/"Prices expired"). Roughies count only inside the slip's RUFFIES block. Staging runs #264/#272 are excluded. Future requests are captured automatically by the same receipts; no new capture.
- **Simple tables** (`operations/scorecard_simple.py`, `cumulative.json` → `simple`): Best bets, Roughies, Quinellas, Trifectas, First fours, with winners/settled and strike rate; win and exotic P/L split; per day/week/month/year/lifetime. A boxed exotic is one selection; stake is every combination. Pending, refunds and dividend-due hits stay out of denominators; a hit without an official dividend counts as a winner but is not in P/L. Shared picks count once in consolidated totals. Baseline research and market benchmarks are never counted. V6 and V7 are never combined.
- **SC**: the readback returns `display` (lifetime tables first). `latest.md` leads with the same view.
- **Settlement fixes**: a non-finisher is ran-and-unplaced (a loss, not unknown). `SCORER_VERSION` lets the 13:00 UTC cached run re-settle older cards once, from unchanged snapshots, at no cost.
- **Dry run** (live archive copy, provider blocked): individual V6 33 best-bet selections (24 MISS, 2 LOSE, 7 dividend due). V7: 33 best-bet selections plus 2 roughies. 0 unsettled. Daily-bundle rows are unchanged. Figures are private.
- **Limits**: 7 V6 and 7 V7 individual exotic hits need official dividends (Racing Australia has none; TAB is blocked). Filling them needs a paid rescore or an alternative free source, and needs owner approval. Records start 27 Nov; earlier history is unknown, not zero.
- **Activation**: merge needs owner approval. After that, the next 13:00 UTC cached run writes the new cards. $0, 0 provider credits.
