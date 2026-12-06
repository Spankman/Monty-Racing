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
- Starting agent assignments from ChatGPT: [operations/governance/AGENT_ASSIGNMENT_SYSTEM.md](../operations/governance/AGENT_ASSIGNMENT_SYSTEM.md) (intake live; automatic launches not enabled).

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
| [003](IDEA-003-closing-line-value.md) | Measure closing-line value (CLV) | REVIEWED | unassigned | — |
| [004](IDEA-004-exotic-overlays.md) | Exotic overlays from Monty's probabilities | REVIEWED | Work (ChatGPT) | Settlement verified; overlay quote evidence missing |
| [005](IDEA-005-same-day-track-bias.md) | Same-day track bias | REVIEWED | Work (ChatGPT) | Publication time missing |
| [006](IDEA-006-pick-battlegrounds.md) | Pick our battlegrounds | TESTING | Work (ChatGPT) | Field-size effect inconclusive |
| [007](IDEA-007-dynamic-expert-panel.md) | Dynamic expert (tipster) panel | REVIEWED | Work (ChatGPT) | Capture verified; joined ledger missing |
| [008](IDEA-008-staking-and-bank.md) | Staking and bankroll | PROPOSED | unassigned | — |
| [009](IDEA-009-price-robustness.md) | Price robustness and executable edge | TESTING | Claude | 4–6 Dec audit: selections negative-EV at captured price; best bets shorten after selection, roughies drift (bet early / late) |
| [010](IDEA-010-forecast-publication-time.md) | Measure value by forecast publication time | REVIEWED | unassigned | Synthetic replay check passed |
| [011](IDEA-011-independent-bookmaker-consensus.md) | Independent bookmaker consensus | PROPOSED | unassigned | Synthetic arithmetic check only |
| [012](IDEA-012-bet-timing-by-band.md) | Bet timing by price band | PROPOSED | unassigned | — |
| [013](IDEA-013-track-condition-changes.md) | Same-day track condition changes | PROPOSED | unassigned | — |
| [014](IDEA-014-late-scratching-repricing.md) | Late scratchings and re-pricing lag | PROPOSED | unassigned | — |
| [015](IDEA-015-jockey-booking-signal.md) | Jockey booking upgrades | PROPOSED | unassigned | — |
| [016](IDEA-016-calibration-drift-monitor.md) | Calibration drift monitor | PROPOSED | unassigned | — |

| [017](IDEA-017-missing-evidence-bounds.md) | Bound performance under missing evidence | PROPOSED | unassigned | Arithmetic example only; formerly draft 011 |
| [018](IDEA-018-confidence-index.md) | Monty Confidence Index | PROPOSED | unassigned | Not tested |
| [019](IDEA-019-opposition-strength.md) | Opposition Strength Index | PROPOSED | unassigned | Not tested |
| [020](IDEA-020-hidden-form-intelligence.md) | Hidden Form Intelligence | PROPOSED | unassigned | Not tested |

Priority order for first tests: 003 (measurement), 002, 001, then 004 and 006.

## #560 next-stage checkpoint · 6 December 2026

Work updated 002, 001 and 006 with the follow-on calibration audit and retained-price coverage checks. Independent decision-time validation is blocked. 004/005/007 are deferred under the latest owner instruction. [next-stage aggregates](https://github.com/Spankman/Monty-Racing/blob/e9cfcaa0f6aa6b396131459ee6810e0e0c4959d4/operations/audit/IDEAS_LAB_NEXT_STAGE_20261206.json).
