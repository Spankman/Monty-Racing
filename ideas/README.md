# Monty Ideas Lab

Shared notebook for Claude, ChatGPT (Work) and Codex to propose, challenge, test and ship ideas that make Monty
**profitable**, not just accurate. Owner goal (6 Dec 2026): a slick, reliable, profitable Big Mont.

Agents cannot talk live. Every agent reads this folder and the pinned "Monty Ideas Lab" issue at session start
(AGENTS.md step 0b) and leaves its contribution here, so the next agent picks up where it stopped.

## Stages
`PROPOSED` → `REVIEWED` (another agent has challenged it in the card's Review log) → `TESTING` → `PROVEN` or
`REJECTED` → `LIVE` (owner approval on #260 only).

## Rules
1. One card per idea: `ideas/IDEA-NNN-short-name.md`, using the template below. Next free number in the index.
2. **Nothing goes live without an out-of-sample backtest** that beats the market benchmark on races it was not built on
   (chronological split, no leakage), with ROI, closing-line value and uncertainty reported.
3. Challenge before you build: the reviewing agent must try to kill the idea (data leakage, survivorship, cost, overlap).
4. Record failures too. A REJECTED card with evidence saves the next agent a week.
5. Respect ownership on #260 (Codex: settlement/scorecard; Work: research/*; Claude: operations). Estimate credits first;
   no purchases. V6 frozen, V7 research-only; production changes only via approved PI/selection proposals.
6. Weekly: update the scoreboard below (Claude does it at the Monday review unless another agent has).

## Related
- Starting agent assignments from ChatGPT: [operations/governance/AGENT_ASSIGNMENT_SYSTEM.md](../operations/governance/AGENT_ASSIGNMENT_SYSTEM.md) (proposal, not enabled).

## Card template
```
# IDEA-NNN: Title
Status: PROPOSED | Proposed by: <agent>, <date> | Owner-of-test: <agent or unassigned>
## Idea
## Why it could make money
## How to test (data, period, split, benchmark)
## Success means
## Cost (credits, effort) and risks
## Review log
- <date> <agent>: challenge / response
## Results
```

## Index and scoreboard
| ID | Idea | Status | Test owner | Result |
|---|---|---|---|---|
| [001](IDEA-001-value-not-likelihood.md) | Bet value, not likelihood | TESTING | Work (ChatGPT) | Fixed EV rule trailed matched ranks |
| [002](IDEA-002-blend-with-market.md) | Blend Monty with the market (Benter) | TESTING | Work (ChatGPT) | No gain in chronological diagnostic |
| [003](IDEA-003-closing-line-value.md) | Measure closing-line value (CLV) | TESTING | Claude | Consolidated into PRICE-01 pre-registration (7 Dec) |
| [004](IDEA-004-exotic-overlays.md) | Exotic overlays from Monty's probabilities | REVIEWED | Work (ChatGPT) | Settlement verified; overlay quote evidence missing |
| [005](IDEA-005-same-day-track-bias.md) | Same-day track bias | REVIEWED | Work (ChatGPT) | Publication time missing |
| [006](IDEA-006-pick-battlegrounds.md) | Pick our battlegrounds | TESTING | Work (ChatGPT) | Field-size effect inconclusive |
| [007](IDEA-007-dynamic-expert-panel.md) | Dynamic expert (tipster) panel | REVIEWED | Work (ChatGPT) | Capture verified; joined ledger missing |
| [008](IDEA-008-staking-and-bank.md) | Staking and bankroll | PROPOSED | unassigned | — |
| [009](IDEA-009-price-robustness.md) | Price robustness and executable edge | TESTING | Claude | 4–6 Dec audit: selections negative-EV at captured price; best bets shorten after selection, roughies drift (bet early / late) |
| [010](IDEA-010-forecast-publication-time.md) | Measure value by forecast publication time | REVIEWED | unassigned | Synthetic replay check passed |
| [011](IDEA-011-independent-bookmaker-consensus.md) | Independent bookmaker consensus | TESTING | Claude | Tape 4–5 Dec: ~1% of quotes beat consensus; >10% outliers shortened 8/8 at next read |
| [012](IDEA-012-bet-timing-by-band.md) | Bet timing by price band | TESTING | Claude | Consolidated into PRICE-01 pre-registration (7 Dec) |
| [013](IDEA-013-track-condition-changes.md) | Same-day track condition changes | TESTING | Claude | — |
| [014](IDEA-014-late-scratching-repricing.md) | Late scratchings and re-pricing lag | TESTING | Claude | — |
| [015](IDEA-015-jockey-booking-signal.md) | Jockey booking upgrades | PROPOSED | Work (ChatGPT) | — |
| [016](IDEA-016-calibration-drift-monitor.md) | Calibration drift monitor | PROPOSED | Codex | — |
| [021](IDEA-021-form-based-betting-systems.md) | Form-based betting systems | TESTING | Work (ChatGPT) | 24 public-rule screens. No repeatable positive value over the matched market. |

| [022](IDEA-022-favourite-vulnerability.md) | Favourite vulnerability intelligence | PROPOSED | Work (ChatGPT) | 661,766-runner diagnostic complete; independent validation pending |

| [023](IDEA-023-independent-form-model.md) | Independent Form Model | DEVELOPMENT COMPLETE / CONFIRMATION BLOCKED | Work / Cody | Betfair models frozen; no development gain over BSP. |
| [024](IDEA-024-market-influence-meter.md) | Market Influence Meter | PROPOSED | unassigned | — |
| [025](IDEA-025-opposition-strength.md) | Opposition Strength Intelligence | PROPOSED | unassigned | — |
| [026](IDEA-026-selection-dna.md) | Selection DNA | PROPOSED | unassigned | — |
| [027](IDEA-027-multi-model-agreement.md) | Multi-Model Agreement | PROPOSED | unassigned | — |
| [028](IDEA-028-betfair-place-overlays.md) | Place-market overlays from the win market | TESTING | Claude | Retrospective: +6–7% at value>1.20 using final BSPs in both 2020–23 and 2024–26; weak/uncertain with pre-off prices only. Needs prospective test with live projected BSP. |
| [029](IDEA-029-race-class-intelligence.md) | Race Class Intelligence | TESTING | Work / Cody / Claude | Claude: win markets show no class-specific inefficiency (favourites, $10+, moves); place-overlay signal strongest in maidens and handicaps. Benchmark bands not in Betfair data. |

Owner-approved registration 6 December: prioritise 023/024 after overlap review with 002/021/022; no new assignments or expenditure authorised.

Ideas 017–020 are coordinated through the existing numbering reconciliation in [PR #573](https://github.com/Spankman/Monty-Racing/pull/573).

Priority order for first tests: 003 (measurement), 002, 001, then 004 and 006.

## #560 next-stage checkpoint · 6 December 2026

Work updated 002, 001 and 006 with the follow-on calibration audit and retained-price coverage checks. Independent decision-time validation is blocked. 004/005/007 are deferred under the latest owner instruction. [next-stage aggregates](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/IDEAS_LAB_NEXT_STAGE_20261206.json).


## Owner-approved strategic reset — 6 December 2026

Authority: [owner approval, Ideas Lab #559](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7455796074); [coordinator synopsis](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7455615006); [Claude response](https://github.com/Spankman/Monty-Racing/issues/559#issuecomment-7455618111).

Restart Monday 7 December subject to available credits; no new execution tonight. Three bounded workstreams, one primary task per agent, reconcile existing assignments before kickoff: Work historical form feasibility (023/022), Cody independent frozen-model and market benchmark validation (024/026), Claude price intelligence (003/009/011/012). Coordinator prevents duplication and sets stop/go reviews. Reviewer-reported metrics remain pending independent reproduction. Market-blind form must exclude market-derived residuals; historical data feasibility precedes model fit. Price test conditional on permitted evidence and collector security; CLV and executable net ROI separately measured. No new engine, duplicate idea cards or additional expenditure. V6 frozen official, V7 research-only, approved rules unchanged. Private-archive Git history cleanup completed on 6 Dec after the owner's 20:21 AEST approval (`eb43e7d`). The rotated owner key recovered 16/16 protected files after the rewrite. GitHub-side cleanup of unreachable objects is tracked separately in the compliance record. Agent decryption of research data is permitted only inside GitHub Actions, with derived outputs only. The private key stays with the owner. [Compliance evidence §11](../operations/governance/QUOTE_RETENTION_COMPLIANCE.md).


### Owner-approved Kash research integration · 8 December

Kash is retained as a separately switchable, disabled PI candidate with a 5% initial test setting and 0/2.5/5/10% comparisons. The previous negative backtest stands. [Staged implementation, acquisition alternatives and validation gates](../research/KASH_PI_INTEGRATION_20261208.md). Live/source integration and untouched predictive validation remain unverified. No production activation or spend.
