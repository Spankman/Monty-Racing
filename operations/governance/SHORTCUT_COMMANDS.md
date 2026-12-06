# Monty Racing — permanent shortcut command register

Owner directive, 7 December 2026, 08:50 AEST. All Monty agents must recognise these shortcuts consistently and keep this register across sessions and handovers. Commands are case-insensitive. **A shortcut is never permission to bypass governance, security, deployment or financial approval.** If a shortcut has no native GitHub command, interpret it by its defined purpose and do not invent execution capabilities.

## Project management (conversational)
| Shortcut | Meaning |
|---|---|
| P | Prepare a copyable agent instruction prompt. |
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
| RMR | Recover outstanding or previously unassessed races. |
| RM8 | V8 experimental baseline. **Currently parked.** |
| ALL RM / RMA | Run Monty All: one daily command (see RMA_AND_COMMAND_RELIABILITY.md). Native once the owner approves PR (RMA). |

## Single-race assessments
| Shortcut | Meaning |
|---|---|
| Track + race number | Default V6 single-race assessment (e.g. "Rockhampton 5"). |
| RM6 / RM7 / RM6PS / RM7PS + track + race | Explicit engine and view. |
| Le | Lower selection expectations while preserving mandatory data integrity. |
| O / OR | Request an override within permitted operating rules. Never bypass mandatory integrity requirements. |

## Results and presentation
| Shortcut | Meaning |
|---|---|
| C | Check outstanding Monty runs and retrieve genuine completed results. Never automatically start another paid capture. |
| COMBINE | Combine verified selections into one tipping slip, removing duplicates. |
| PS | Produce the tipping slip. |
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

## Reconciliation with the native GitHub command parser (Claude, 7 Dec 2026)
The parser is `monty_operations.command()`. Nothing has been changed; discrepancies are reported for owner decision.

| Shortcut | Native in issue titles? | Notes |
|---|---|---|
| RM6, RM7, RM6PS, RM7PS | Yes | `RMV6PS`/`RMV7PS` are also accepted. |
| RMR | Yes | Also `RECOVERY`, `RUN MONTY RECOVERY`, `RMR AUTO`. Buys a capture only when `recovery_policy` allows. |
| Track + race / RMx + track + race | Yes | A bare "Track N" becomes `RM6 Track N` (provisional view). |
| C | Yes | Checks completed runs; does not start a capture. |
| **ALL RM** | **No** | The parser rejects it. Sending the four commands separately already shares acquisition: a completed live capture is reused within its window (`operations/transport.reusable`). A native alias would need owner approval. |
| **RM8** | **No** | Parked; correctly unavailable. |
| **Le** | **No** | Conversational only. Existing relaxed-fill rules (best-bet and roughie top-ups) already apply automatically and never relax integrity gates. No native command lowers thresholds further. |
| **O / OR** | **No** | Conversational only. There is no override mechanism, by design; integrity gates can't be overridden. |
| COMBINE, SBT, IMAGE, PNG | Partly | Each completed run already delivers the private text slip and the PNG (`operations/private_delivery`, `ticket_png`). The day board combines and de-duplicates. There are no separate native commands. |
| **PS** | Naming clash | "PS" alone means "produce the slip". The suffix "PS" in RM6PS/RM7PS means **provisional selections**. Context decides: a bare "PS" is a presentation request, never a run. |
| P, PA, R, I, Co, CM, FM | Conversational | Agent instructions, not GitHub commands. |
