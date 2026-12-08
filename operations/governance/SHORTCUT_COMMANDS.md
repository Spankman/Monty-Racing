# Monty Racing — permanent shortcut command register

Authoritative register, updated by the [8 December 2026 owner directive](https://github.com/Spankman/Monty-Racing/issues/260#issuecomment-7501007559). All Monty agents must recognise these shortcuts consistently and keep this register across sessions and handovers. Commands are case-insensitive. **A shortcut is never permission to bypass governance, security, deployment or financial approval.** If a shortcut has no native GitHub command, interpret it by its defined purpose and do not invent execution capabilities.

## Project management (conversational)
| Shortcut | Meaning |
|---|---|
| P | Provide one consolidated copyable agent prompt. |
| PA | Post authorised assignments to GitHub and provide one universal agent kickoff prompt. |
| R | Give the latest development progress report. |
| I | Review all Ideas Lab proposals, progress, findings and potential predictive value (read-only, no provider credits). |
| Co | Continue previously authorised work. |
| CM | Continue Monty development. |
| FM | Fix the identified Monty fault within authorised scope. |

## Daily racing
| Shortcut | Meaning |
|---|---|
| RM6 | Run the official frozen V6 daily selections. |
| RM7 | Run the V7 research selections. |
| RM6PS | Run frozen V6 with the approved tipping slip (existing provisional view). |
| RM7PS | Run research-only V7 with the approved tipping slip (existing provisional research view). |
| RMR | Assess roughies using the existing supplementary recovery lane for eligible outstanding races. Acquisition is governed by the recovery policy. |
| RM8 | V8 experimental baseline. **Currently parked.** |
| ALL RM / RMA | Run the consolidated daily Monty workflow and combine best bets and roughies. Retain approved exotics, private delivery and the Smart Tipping Slip. V7 remains research-only. See [RMA](RMA_AND_COMMAND_RELIABILITY.md). |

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
| SC | Retrieve the latest verified private cumulative running scorecard. Read-only: no model run, settlement job, or provider call. |
| C | Check outstanding Monty runs and retrieve genuine completed results. Never automatically start another paid capture. |
| COMBINE | Combine verified selections into one tipping slip, removing duplicates. |
| PS | Produce the approved Monty Racing Smart Tipping Slip. |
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

## Native commands and conversational shortcuts
The runtime parser is `monty_operations.command()`. The register describes current routing and presentation; it does not change that parser.

| Shortcut | Native in issue titles? | Notes |
|---|---|---|
| RM6, RM7, RM6PS, RM7PS | Yes | `RMV6PS`/`RMV7PS` are also accepted. |
| RMR | Yes | Also `RECOVERY`, `RUN MONTY RECOVERY`, `RMR AUTO`. Buys a capture only when `recovery_policy` allows. |
| Track + race / RMx + track + race | Yes | A bare "Track N" becomes `RM6 Track N` (provisional view). |
| C | Yes | Checks completed runs; does not start a capture. |
| RMA, ALL RM | Yes | Native since [PR #600](https://github.com/Spankman/Monty-Racing/pull/600). Aliases: RUN MONTY ALL and ALL. |
| SC | No | Conversational read-only lookup. Use the private scorecard at the latest verified revision. Do not post an SC run issue or substitute C. |
| **RM8** | **No** | Parked; correctly unavailable. |
| **Le** | **No** | Conversational only. Existing relaxed-fill rules (best-bet and roughie top-ups) already apply automatically and never relax integrity gates. No native command lowers thresholds further. |
| **O / OR** | **No** | Conversational only. There is no override mechanism, by design; integrity gates can't be overridden. |
| COMBINE, SBT, IMAGE, PNG | Partly | Each completed run already delivers the private text slip and the PNG (`operations/private_delivery`, `ticket_png`). The day board combines and de-duplicates. There are no separate native commands. |
| **PS** | Naming clash | "PS" alone means "produce the slip". The suffix "PS" in RM6PS/RM7PS means **provisional selections**. Context decides: a bare "PS" is a presentation request, never a run. |
| P, PA, R, I, Co, CM, FM | Conversational | Agent instructions, not GitHub commands. |

## SC retrieval
Read `scorecards/cumulative.json` and optionally `scorecards/latest.md` at the same pinned revision of the private operations archive. The JSON is the source for daily, ISO-weekly, monthly, yearly and lifetime groups; the mobile view has a shorter display. Report the covered dates and freshness, selection categories, strike rates, net P/L, ROI and market comparison, keeping official V6 and research V7, published and provisional overlay policies, and bet families separate. Identify unsettled records and historical gaps. Lifetime means the retained archive, and hypothetical returns must be identified. Missing categories or unavailable private access should be disclosed. Never publish private performance figures to public GitHub.
