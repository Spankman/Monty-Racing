# Daily best-bet / ruffy race exclusion — 2 December 2026

Owner authorises implementation, successful-test merge/deployment: [decision7330521178](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7330521178), plus chat clarification: a longshot may remain in the best bet's quinella/trifecta/first four but is not a separate best ruffy of the day. Base reviewed `b84f00c25e479814d419a93219dd4698985fdef3`; canonical PR234 docs `8a43754925f1c042e3671d780b51bad53c68a0d3` reviewed alongside AGENTS,Master,Plan,Library,BettingPolicy,SelectionRules,README/operational procedures and current #260 owner decisions. No new predictive research or duplicate investigation was required for this deterministic owner-policy repair.

## Implementation

- `monty_operations.projection` now finalises each engine's daily best bets first, including provisional and exotic races, then passes those country/meeting/race IDs to `operations.ruffies.daily_shortlist`.
- `daily_shortlist` requires an explicit final exclusion set and rejects those races before candidate audit/ranking. Existing standard qualification and score/EV ordering remain unchanged. All standard-qualified eligible races remain; if fewer than three qualify, existing progressively relaxed candidates fill the remaining places. Minimum$10,one per race,exclusion and all existing data/freshness gates are hard limits. Fewer than three is valid.
- `operations.tickets.combined` uses the same sequence with its existing V6 source. V7 remains separately research-only; no cross-engine score blending or new thresholds.
- Original per-runner probabilities, exotic legs, full private research forecasts and historical receipts remain unchanged. Explicit scoped commands bypass the daily rule as before.
- New private receipts bind marker `daily_selection_rule=best_bet_race_precedence.v1`, and their best-bet/ruffy tracking derives from those exact selected views. The existing standalone-WIN performance reader rejects overlap,duplicate-race or sub$10 entries under this marker. Legacy receipts remain historical and are not rewritten or retroactively reclassified.
- Rendering consumes the final lists: text,combined,HTML/PNG and private receipts agree. No branding or model/preprocessing change.

## Offline evidence

[Archive replay ledger](DAILY_RACE_EXCLUSION_ARCHIVE_REPLAY_20261202.json) records exact input hashes, historical as-of times, counts and original-object invariance. Licensed forecast rows are not committed.

| Archived run | Engines | Old overlapping races | New overlapping races | New daily ruffies |
|---|---|---:|---:|---:|
|45931603064-1-264 ·27Nov|V6 andV7,each|1|0|3|
|46328682889-1-334 ·30Nov|V6 andV7,each|1|0|0|
|45551033605-1-221 ·25Nov integrity fixture|V6 andV7,each|0|0|0|

The25Nov invalid/insufficient-integrity book stays blocked. The30Nov result demonstrates fewer-than-three rather than backfilling a best-bet race. A native archived copy has an extra final LF from local response storage; the ledger explicitly records its file hash and verified original receipt-bound content hash. Parsed forecast values and raw scores are unchanged. None of these historical replays are new live predictions or profitability claims.

Six new regression tests cover exclusion before audit, next eligible replacement, insufficient pool, all extra standard qualifiers, multiple candidates per race, identical race numbers at different meetings, all4daily views, combined ticket, new receipt/performance guards, provisional/exotic races and V6/V7single-race view invariance. The exotic fixture preserves a$12runner as a boxed-trifecta leg while selecting zero daily ruffies from that race.44targeted tests and298operational tests passed locally. All55originalV6manifest hashes independently rechecked unchanged. Exact-head GitHub CI and deployed merge SHA are recorded in issue260/PR after completion; no CI pass is described as live provider acceptance.

## Scope and rollback

V6frozen/official,V7research-only; no retraining, new inputs, provider calls, purchases or wagers. No historical records/manifests regenerated. Existing private forecasts are not rewritten; future daily bundles use the new policy. No new live run was initiated solely for this policy change. Rollback is a reviewed revert of this policy commit/merge, retaining immutable prior receipts and never altering frozen models. Existing data/qualification blockers and genuine NO BET discipline remain independent.
