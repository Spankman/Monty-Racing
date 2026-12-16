# Monty Racing — permanent shortcut command register

[Owner #748](https://github.com/Spankman/Monty-Racing/issues/748#issuecomment-7681852757) · Sweet Spot retains genuine V6 race leaders within $4–$10. Below the three-pick target, fill from the strongest original V6 runner within the same band in unprotected races, one runner per race, keeping rating ties. Protect actual published BEST BETS and selected or already-published roughie races. If best-bet publication evidence is unavailable, emit the standard tier only. Label and settle the lower-expectation tier separately. No odds relaxation.

[Owner directive, 13 December 2026](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7660958989). All Monty agents must recognise these shortcuts consistently and keep this register across sessions and handovers. Commands are case-insensitive. **A shortcut is never permission to bypass governance, security, deployment or financial approval.** If a shortcut has no native GitHub command, interpret it by its defined purpose and do not invent execution capabilities.

## Project management (conversational)
| Shortcut | Meaning |
|---|---|
| P | Provide one consolidated copyable agent prompt. |
| PA | Post authorised assignments to GitHub and provide one universal agent kickoff prompt. |
| R | Report on the latest development, achievements, research, testing, costs and outstanding blockers. |
| I | Review all Ideas Lab proposals, progress, findings and potential predictive value (read-only, no provider credits). |
| Co | Continue previously authorised work. |
| CM | Continue Monty development. |
| FM | Fix the identified Monty fault within authorised scope. |

## Daily racing
| Shortcut | Meaning |
|---|---|
| RM6 | Run the official frozen V6 daily selections. |
| RM7 | Run the V7 research selections. |
| RM6PS | Run the V6 provisional selections. |
| RM7PS | Run the V7 provisional research selections. |
| RMR | In conversation, assess the available genuine Monty roughies. Native RMR remains coverage recovery under its existing policy. |
| RM8 | V8 experimental baseline. **Currently parked.** |
| RMA / ALL RM | Publish the private Sweet Spot & Roughies Smart Tipping Slip. All selections are standalone WIN. |
| SS / SWEET SPOT | Owner 12 Dec 2026: the Sweet Spot ticket — today's best bets whose top-rated runner pays $4 to $10 (win), ranked by win probability with the tied-group rule (minimum three). Runs exactly like RMA (capture only when the recovery policy allows, otherwise a free rebuild from today's retained forecasts) and replies with the Sweet Spot PNG and text. GitHub issue title `SS` or `Monty command: SS`. |
| BEST BETS | Explicit V6 traditional best bets as standalone WIN. Uses the existing daily board. |
| RMA SS / RMA + SS | Alias of RMA from 13 December. Same WIN-only Sweet Spot & Roughies slip. Issue title `Monty command: RMA SS`. |

## Single-race assessments
| Shortcut | Meaning |
|---|---|
| Track + race number | Default V6 single-race WIN assessment (e.g. "Rockhampton 5"). |
| RM6 / RM7 / RM6PS / RM7PS + track + race | Explicit engine and view. |
| EXOTICS + track + race | Explicit model-ranked exotic assessment, for example EXOTICS Rockhampton 5. EXOTICS RM7 Rockhampton 5 requests research-only V7. The existing progression determines whether an exotic applies. |
| LE | Lower selection expectations while preserving mandatory data integrity. |
| O / OR | Request an override within permitted operating rules. Never bypass mandatory integrity requirements. |

## Results and presentation
| Shortcut | Meaning |
|---|---|
| SC | Read the latest verified private cumulative scorecard and show separate Sweet Spot, daily roughie, individual WIN and requested exotic streams. V6 official and V7 research stay separate, with period, last update, pending results and coverage gaps; detail after. Never enqueue, rescore or fetch provider data. |
| C | Check outstanding Monty runs and retrieve genuine completed results. Never automatically start another paid capture. |
| RS / RESULT SLIP | Owner 13 Dec 2026: the results ticket for today's first-published daily Sweet Spot & Roughies (no single races). Maroon version of the slip: WON / 2nd / 3rd / LOST / SCR / PENDING, TAB slip price for winners, and "$N bet · $X back · +$P" at $1 per pick. GitHub issue title `RS` or `Result slip`. Starts the scorecard for the day (one results call, ~2 credits; no price capture, no model run) and posts private PNG/text links on that issue, marked if races are still pending. Also posted automatically on the day's RMA issue once every pick is settled (scorecard 7 pm and 9:35 pm Brisbane). |
| COMBINE | Combine verified selections into one tipping slip, removing duplicates. |
| PS | Retrieve or produce the approved Smart Tipping Slip using existing verified selections. |
| SBT | Produce the approved Monty Racing Smart Tipping Slip. |
| IMAGE | Produce the graphical tipping slip. |
| PNG | Provide the downloadable iPhone-compatible PNG tipping slip. |

## Permanent operating requirements
1. Commands are case-insensitive.
2. V6 is the official frozen engine.
3. V7 is research-only.
4. V8 is parked; V9 is deferred.
5. Never fabricate selections, odds, results, research findings or model execution.
6. Never substitute manual assessments for genuine Monty selections.
7. Preserve all approved selection, roughie, exotic and blackbook rules.
8. Use the approved Monty Vision logo and the black, white and gold Smart Tipping Slip format.
9. Minimise provider calls, agent credits and duplicated work.
10. Never purchase credits, upgrade subscriptions or incur extra expenditure without owner approval.
11. Continue authorised work without repeatedly asking for approval of routine steps.
12. Disclose blockers, incomplete work and unverified information.
13. Keep permanent records in GitHub.
14. Respect AGENTS.md, the Master Handover, the Living Development Plan, the Research Library and Ideas Lab governance.
15. Agent assignments must respect current credit availability and owner restrictions.
16. A shortcut is never permission to bypass governance, security, deployment or financial approval requirements.

## Reconciliation with native commands · 8 December
Native race issue titles are parsed by `monty_operations.command()`. SC is an authenticated client read before that parser.

| Shortcut | Native in issue titles? | Notes |
|---|---|---|
| RM6, RM7, RM6PS, RM7PS | Yes | `RMV6PS`/`RMV7PS` are also accepted. |
| RMR | Yes, recovery | Also `RECOVERY`, `RUN MONTY RECOVERY`, `RMR AUTO`. A roughie-only request in conversation reads existing assessments. Submit a native issue only when authorised recovery is intended. |
| Track + race / RMx + track + race | Yes | A bare "Track N" becomes `RM6 Track N` (provisional view). |
| C | Yes | Checks completed runs; does not start a capture. |
| RMA and ALL RM | Yes | Also `RUN MONTY ALL` and `ALL`. Shared acquisition and configured recovery gates apply. |
| SS, SWEET SPOT, RMA SS | Yes | Issue title `SS` / `Sweet Spot` / `Monty command: SS` / `Monty command: RMA SS`. Files: `sweet-spot.{png,txt}`, `day-board-plus-sweet.{png,txt}`; pointer `daily/<date>/day-board-latest.json`. ChatGPT and other agents run it by opening that issue and read the files from the pointer; never recompute selections. |
| SC | No issue | Read via `python -m operations.client SC` with authenticated private GitHub access after #617 acceptance, or inspect the pinned cumulative private archive directly. |
| **RM8** | **No** | Parked; correctly unavailable. |
| **LE** | **No** | Conversational only. Existing relaxed-fill rules (best-bet and roughie top-ups) already apply automatically and never relax integrity gates. No native command lowers thresholds further. |
| **O / OR** | **No** | Conversational only. There is no override mechanism, by design; integrity gates can't be overridden. |
| COMBINE, SBT, IMAGE, PNG | Partly | Each completed run already delivers the private text slip and the PNG (`operations/private_delivery`, `ticket_png`). The day board combines and de-duplicates. There are no separate native commands. |
| **PS** | Naming clash | "PS" alone means "produce the slip". The suffix "PS" in RM6PS/RM7PS means **provisional selections**. Context decides: a bare "PS" is a presentation request, never a run. |
| P, PA, R, I, Co, CM, FM | Conversational | Agent instructions, not GitHub commands. |

## Black Book on the daily slip · 16 December 2026

[Owner directive, 15 December](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7716807487). Read the authoritative private `black-book/master.json` from `monty-operational-private-results` and match active horses against retained V6 fields using verified canonical IDs where available, or owner-approved normalised name and country. The official combined slip places BLACK BOOK after BEST ROUGHIES and groups by the existing meeting order. Matched selections remain in their original section with the BLACK BOOK tag and “Monty rates”. Additional matches are notification only, with captured win odds and their timestamp where available. Notifications are not selections or settlement entries. The slip labels name matches separately and flags same-name matches across races for checking. A missing register cannot create a match. Preserve the combined V6/V7, roughie and rating rules. No additional acquisition. Go-live is subject to owner acceptance and independent review.

## Permanent Master Black Book · 15 December 2026

Authoritative private register: `Spankman/Monty-Private-Archive`, branch `monty-operational-private-results`, file `black-book/master.json`. The generated iPhone view is `black-book/README.md`. Read that register, not chat memory. `BBK`, `BBK TODAY`, `BBK ADD <horse>`, `BBK REMOVE <horse>` and `BBK RESULTS` are case-insensitive owner issue shortcuts. ADD can reinstate a horse. REMOVE deactivates it and preserves its history. Unverified identities remain pending and cannot generate race-match notifications.

Nightly review uses verified subsequent starts and separately witnessed assessments against the original nomination reason. Two consecutive disappointing suitable runs trigger review. Three trigger removal, or earlier when the verified assessment records clear grounds. Unlucky, interfered-with or unsuitable runs do not accrue a penalty. Unknown judgments cannot establish a consecutive adverse run. Preserve all results, archive the reason and send a private view link through the existing owner request channel. Inactive horses are excluded from Black Book daily alerts. Report overall wins and places where verified, and hypothetical $1 ROI over the verified settlement-price subset. Retain price timestamps. No wagering, extra acquisition, or frozen engine changes.
