# Monty Racing — agent instructions

## Default publication from 13 December 2026

[Owner directive, 13 December 2026](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7660958989). Default RMA and scheduled private slips publish V6 Sweet Spot and roughies, standalone WIN. Single-race tickets default to WIN. Explicit exotics and traditional best bets remain available. The [betting policy](MONTY_BETTING_POLICY.md) and [command register](operations/governance/SHORTCUT_COMMANDS.md) supersede older default-slip rules below. Preserve engines and historical financial records.

Applies to all repository development sessions, including Codex, ChatGPT Work and other agents. Owner instructions and existing safety policies take precedence.

## Mandatory startup
Read [MONTY_MASTER_HANDOVER.md](MONTY_MASTER_HANDOVER.md) before every development assignment. It is the permanent shared entry point; follow its authoritative references and inspect current GitHub heads. Update it after significant development, with exact evidence/commit references.

0. **Catch-up gate:** read [operations/governance/READ_FIRST_CATCH_UP_2026-12-04.md](operations/governance/READ_FIRST_CATCH_UP_2026-12-04.md) and post an acknowledgement (agent name + main SHA read) on the pinned GitHub issue titled "READ FIRST". Do not start any assignment until you have done so. Later catch-up pages replace this link; keep the gate.
0b. **Ideas Lab:** read [ideas/README.md](ideas/README.md) and the pinned "Monty Ideas Lab" issue. Add or review at least one idea card when your assignment touches modelling, selection or value; record results in the card.
1. Before starting or resuming any development, read the latest versions of this file, README.md, MONTY_BETTING_POLICY.md, SELECTION_RULES.md, MONTY_LIVING_DEVELOPMENT_PLAN.md, MONTY_RESEARCH_LIBRARY.md, operations/README.md, [MONTY_MASTER_HANDOVER.md](MONTY_MASTER_HANDOVER.md), the active workstream handover and any applicable owner-approved rules.
2. Check open issues and draft PRs, their latest comments, dependencies and exact tested commits. Review PR #234 for the owner-approved development register until integrated. Record each governing document's date or version and GitHub ref and full commit SHA, including the exact workstream base. Identify unavailable documents and research explicitly, record the access limitation and its scope, and leave any work that depends on them pending.
3. Reconcile conflicting or superseded instructions against explicit owner decisions. Identify blockers and the highest-priority authorised task; do not expand scope without approval.
4. Reuse existing evidence and datasets. Avoid repeated audits of unchanged commits; use scripts for repetitive work, checkpoint long tasks and bound retries. Report observable resource consumption and never guess credit balances.

## Non-negotiable safeguards
V6 remains frozen and official; V7 is research-only. Preserve betting policy, freshness gates, NO BET, provenance and pre-race forecast integrity. Never invent data or predictions. Keep licensed raw data and secrets private. No merge, deployment, subscription purchase, billing change or model promotion without owner approval. Reading a work order does not itself authorise unrelated changes.

## End of session
Update the living development register with evidence-backed status and leave a concise dated handover in the relevant issue/PR or linked document. Include exact branch/commit, completed work, tests and limitations, blockers, observable credits/costs, next actionable step and required owner approvals. Link evidence rather than duplicate it. Do not mark unverified work complete.

GitHub is the shared source of truth, not an automatic messaging service. Agents must explicitly inspect current repository state at startup; do not assume another agent has read a new issue or branch.

## Research before development
Review relevant academic methods and previous Monty experiments before implementation. Review the existing code and reuse verified methods and legally reusable code. For modelling work, reproduce the applicable published baselines wherever practical and document any approximation or unavailable material. Test whether modern data, statistical methods or machine learning add measurable value beyond those baselines and an independent market benchmark on the same eligible races and decision times. Use chronological, leakage-free, reproducible testing. Record successful, null, negative and blocked experiments in MONTY_RESEARCH_LIBRARY.md or link a durable experiment record there. Update the Living Development Plan and shared handover with exact evidence references at completion so ChatGPT, Codex and Work can resume from the same baseline.

## Optimise before expanding — owner rule
Prioritise data quality, interpretation of existing features, redundancy removal, weighting, calibration, value and race selection before adding features. Require incremental independent information, repeatable out-of-sample benefit, justified acquisition/maintenance/compute costs and no reliability regression. Assess net ROI, calibration, uncertainty and risk, not strike rate alone. Prefer the simpler model when evidence does not justify complexity; reject or defer marginal features. Preserve frozen V6 and existing approval safeguards.

## Delegated feature pruning — owner approval 25 November 2026
ChatGPT, Work and Codex may independently remove or disable redundant, ineffective or unjustifiably costly predictive factors and research features in development candidates without seeking prior owner approval. Use proportionate evidence (existing tests, ablations, redundancy or documented cost/benefit); retain reproducible baseline and rollback, record rationale and uncertainty, and notify owner afterwards in the next handover with affected features, evidence and impact. Do not treat inconclusive evidence as proof of harm. This authority does not permit changing frozen V6 artifacts, saved baselines, betting rules, safety/data-integrity controls, production deployment, model promotion, billing or merging without existing approvals. No separate approval needed for individual research pruning decisions.

## Daily roughies

Owner decision [2 December 2026, comment7330521178](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7330521178): finalise daily best bets first, including provisional selections and their win/quinella/boxed-trifecta/boxed-first-four races. Before auditing or ranking the daily roughie pool, exclude every selected best-bet race using country + meeting + race identity. Best bets always take precedence; identical race numbers at different meetings are distinct. Apply the same sequence per engine; the combined ticket retains V6 as its source and V7 remains research-only.

A $10+ runner may still be a leg in an exotic alongside the best bet. That does NOT make it a separate best roughie of the day. Preserve model-ranked exotic legs, original probabilities, full private research rankings and historical receipts.

In the remaining eligible races, require fixed-win odds of at least $10 and at most one daily roughie per race. Keep the highest-ranked standard qualifier per race and retain additional standard-qualified races. Where fewer than three qualify, progressively fill remaining places with the next highest genuine-score valid relaxed candidates; the next selected score defines the relaxed cutoff. Never relax the best-bet race exclusion, odds floor, freshness, field, named-book or other data-integrity gates. Return fewer than three if the remaining pool is insufficient. Rank the resulting list globally by unchanged score and expected-value tiebreaker, label relaxed entries lower confidence and keep all daily roughies standalone WIN assessments, separately from qualified wagers. New private receipt tracking uses best_bet_race_precedence.v1; never rewrite earlier frozen records to apply this policy retrospectively.

## National selection rule · owner 12 December 2026 (supersedes "keep every standard qualifier")

Daily best bets (ranked by estimated winning probability) and daily roughies (ranked by genuine Ruffy Score, one per race, $10+, never in a best-bet race) are each selected nationally by whole equal-rating groups from the top: include every horse at the highest rating; if fewer than three, add the whole next group; stop as soon as at least three are selected. Ratings are equal at four decimal places (`daily_best_bets.TIE_DECIMALS`). Standard/relaxed is a label only and no longer forces inclusion. Example: 95×2, 92×3, 89×4 → five selections.

## Sweet Spot ticket · owner 12 December 2026

A separate daily ticket headed SWEET SPOT: best-bet candidates (each race's top-rated V6 runner) whose fixed win price is $4 to $10 inclusive, ranked nationally by estimated winning probability with the same tied-group rule (whole equal groups until at least three, then stop). Each is a standalone WIN assessment. Published with every day board and rebuild as `sweet-spot.png` / `sweet-spot.txt`; V6 official only.

## Selective daily best-bet ticket · 1 December 2026

Owner 12 Dec 2026: non-TAB meetings are not looked at. A meeting with no race on the priced (TAB) board is recorded under `non_tab_meetings` in the coverage register and left out of coverage counts and recovery.

Owner 11 Dec 2026 10:56: when the owner asks for best bets and roughies, give the best selections from whatever is known at that moment. Prices may be minutes or hours old; show their time instead of withholding the selection. A race leaves the selections only when it starts (`monty_operations.selectable`). Inference-time model gates are unchanged.

Owner 10 Dec 2026: minimum three best bets and three roughies a day (provisional fill as below); runners scoring the same as the last fill place (equal to four decimals) are all included, so a day can have more than three.

Keep every existing standard qualifying race, with at most one primary runner per race. If fewer than three qualify, use existing frozen win probabilities to rank valid provisional leaders globally and fill only the remaining positions. Standards and relaxed assessments remain separate from qualified wagers. Keep V6 as the sole combined best-bet source; V7 has its own research list. (Owner directive 5 Dec 2026: the day board's combined slip may add up to three V7 best bets and three V7 roughies in races V6 does not use, each labelled "V7 research"; V6 remains the official source.) Apply the existing $4 price ladder and omit unselected races from private daily display. Keep the full private forecast for audit and preserve scoped commands and daily roughies. Private receipts track engine, tier, assessment type, original probabilities, prices and market favourite separately from actual wagers. No hypothetical ROI is presented as settlement. Dominance scoring and exotic value research remain independent, chronological research under #260; no weights enter production. White, black and gold HTML accepts only the supplied Monty-Vision-Official-Master.jpeg in operations/assets. The original master is committed byte-for-byte. SHA-256 `869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125`.

## RMR recovery command · 5 December 2026

`RMR` is the supplementary recovery command (see MONTY_MASTER_HANDOVER.md, "RMR supplementary recovery"). Before re-requesting races, read the private coverage register `coverage/<day>.json`: do not re-request races marked `not_covered` or `closed`; stale-price races refresh near the jump. Use one whole-board capture (venue-filtered boards cost more), never weaken the 5-minute freshness gate, and never present a day-board selection's earlier price as current.
Day board, credit ledger and recovery planner: see MONTY_MASTER_HANDOVER.md "Recovery refinement · 5 December 2026". Check `credits/<YYYY-MM>.json` before any metered work. Automatic recovery is live as an owner-approved trial (5 Dec, recorded in `operations/credit_budget.json`); changing its schedule or caps needs owner approval.
RMR buys a capture only when `operations/recovery_policy.py` says new prices can exist (races entering the 3-hour live window, or card-tier re-price time); otherwise it replies RECOVERY DEFERRED. Never make RMR reuse an ordinary capture.

## Agent assignments from ChatGPT · 6 December 2026
Investigation and proposed design: [operations/governance/AGENT_ASSIGNMENT_SYSTEM.md](operations/governance/AGENT_ASSIGNMENT_SYSTEM.md). Not enabled. Do not add agent-launch workflows, OAuth tokens or automatic execution without owner approval. When you take an assignment issue, comment STARTED (with your run/task link) and DONE or BLOCKED.

## Owner shortcut commands
The permanent register (owner, 7 Dec 2026) is [operations/governance/SHORTCUT_COMMANDS.md](operations/governance/SHORTCUT_COMMANDS.md). Recognise every shortcut there, case-insensitively, by its defined purpose. A shortcut never bypasses governance, security, deployment or spending approvals. Where no native command exists, don't invent one.


### Simplified running scorecard · 8 December
Two separate scorecards per engine: daily bundled best bets/roughies and owner-requested individual races (forecast `single_race_assessment`, published slip shows every runner; see `operations/race_publications.py`). Rows Best bets, Roughies, Quinellas, Trifectas, First fours; boxed exotic = one selection; P/L split win/exotic; pending, dividend-due and refunds outside denominators; shared picks counted once in consolidated totals; unpublished research never counted. `operations/scorecard_simple.py` writes `cumulative.json` → `simple`; SC shows it first. V6 official, V7 research, never combined.

### Owner command directive · 8 December

[Permanent command register](operations/governance/SHORTCUT_COMMANDS.md) is authoritative and case-insensitive. `SC` is authenticated private readback only; `RMA` retains existing consolidated workflow and engine roles. Read the register each session and record future changes there. See #260 comment 7501007559.

### Race retrieval: authoritative daily race index · 8 December (owner, Newcastle R5 defect)
Before telling the owner that a race has no Monty assessment, read the private race index. Never buy a capture to answer a retrieval question.
1. Private archive `Spankman/Monty-Private-Archive`, branch `monty-operational-private-results`. Open `index/<YYYY-MM-DD>.md` (Brisbane date), or `index/<date>.json` for every field.
2. Find `## <Meeting> R<race>`. Sponsored names match the plain venue, so "Ladbrokes Cannon Park" is Cairns. The V6 line is Monty's newest scored assessment: bet type, selections, roughie, capture time, price status, run id and slip link. V7 is research.
3. **Prices EXPIRED** (older than 5 minutes) means the selections stand as Monty's assessment, but the price must be rechecked. **not assessed** means no run scored the race. Only then is a single-race request appropriate.
4. CLI equivalent (no provider calls): `python -m operations.race_index lookup <private-checkout> <date> "<meeting>" <race>`. Rebuild or backfill a day with `python -m operations.race_index rebuild <checkout> <date> --write`.

Every worker run (RMA, RM6/RM7, single race, recovery, automatic single-race) updates the index (`operations/race_index.update`). History is append-only and newest first.

## Permanent Master Black Book · 15 December 2026

Authoritative private register: `Spankman/Monty-Private-Archive`, branch `monty-operational-private-results`, file `black-book/master.json`. The generated iPhone view is `black-book/README.md`. Read that register, not chat memory. `BBK`, `BBK TODAY`, `BBK ADD <horse>`, `BBK REMOVE <horse>` and `BBK RESULTS` are case-insensitive owner issue shortcuts. ADD can reinstate a horse. REMOVE deactivates it and preserves its history. Unverified identities remain pending and cannot generate race-match notifications.

Nightly review uses verified subsequent starts and separately witnessed assessments against the original nomination reason. Two consecutive disappointing suitable runs trigger review. Three trigger removal, or earlier when the verified assessment records clear grounds. Unlucky, interfered-with or unsuitable runs do not accrue a penalty. Unknown judgments cannot establish a consecutive adverse run. Preserve all results, archive the reason and send a private view link through the existing owner request channel. Inactive horses are excluded from Black Book daily alerts. Report overall wins and places where verified, and hypothetical $1 ROI over the verified settlement-price subset. Retain price timestamps. No wagering, extra acquisition, or frozen engine changes.
