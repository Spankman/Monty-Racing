# RMA (Run Monty All) and command submission reliability

Claude, #260, owner directive of 7 December 2026, 09:51. **Activated by owner approval and merge of [PR #600](https://github.com/Spankman/Monty-Racing/pull/600).** Consult the [permanent command register](SHORTCUT_COMMANDS.md) for aliases and routing.

## 1. Incident: ChatGPT submissions on 7 Dec
- **What GitHub shows:** issues #598 (`RM6`, 23:49Z) and #599 (`RM7`, 23:50Z) were created under the owner's account.
  - Both were accepted and completed.
  - They **shared one PuntersEdge capture** (run 47718542649), so the capture reuse is working.
  - No issue titled RM6PS, RM7PS or RMR exists, so those three never reached GitHub.
- **Conclusion:** the failure happened **inside ChatGPT, before any GitHub API call**. Nothing on the GitHub side (permissions, webhook, Monty's parser, rate limit) rejected anything. GitHub's secondary limit on content creation is far above 5 issues in a few minutes, and the two that went through were accepted normally.
- **Cause: unverified.** ChatGPT's own safety or confirmation layer stopped further write actions. We can't see ChatGPT's logs from GitHub. The likely triggers are repeated near-identical "create issue" actions in quick succession, or ChatGPT's policy on automated actions for betting-related content. Both are ChatGPT platform behaviour and must not be circumvented.
- **Mitigation, using supported methods only:**
  - One command (RMA) instead of five cuts ChatGPT write actions per day from five to one.
  - The owner can also post an issue directly from the GitHub app with the title `RMA`.
  - Individual commands are unchanged.

## 2. RMA design (reuses existing machinery, no new collector)
- **Aliases:** `RMA`, `ALL RM`, `Run Monty All` (case-insensitive). Issue titles starting `RMA` or `ALL RM` are routed to Monty.
- **One capture, every view.** Each live run already scores frozen V6 and research V7 in all four views (V6 official, V6 provisional, V7 shadow, V7 provisional). It delivers the combined slip and rebuilds the **day board** across every run of the day (best-bet race precedence, roughies $10+ with at most one per race, relaxed fill labelled, $4 exotic ladder, V6 official with up to 3 V7 picks labelled research). No duplicate inference.
- **Capture rules:**
  1. Nothing captured yet today: one capture, the same as RM6.
  2. A still-valid whole-day capture exists (for example an RM6 sent a minute earlier): RMA **shares it**, with no purchase.
  3. Otherwise RMA follows the RMR recovery policy and buys only when races have entered the live window or the card re-price time has passed. A concurrent RMA or RMR shares the same recovery capture.
  4. Nothing new can exist: **no purchase**. The reply points to the current day board (latest run) with its price-age warning, plus the recovery reason and the next useful time.
- **Partial completion:** the coverage register keeps assessed races. Repeat RMAs only add newly priceable races, and successful stages are never redone.
- **Receipt:** the existing reply already carries coverage, freshness, the credit ledger line, blockers and day-board counts.
- **Slip heading** (all slips): MONTY RACING / SMART TIPPING SLIP / **BEST BETS & ROUGHIES**, with the approved market-led disclosures.

## 3. Verification
- **Tests:** `test_rma.py` (9). They cover the aliases, individual commands unchanged, title routing, the first-of-day capture, a deferral with no spend, a capture when worthwhile, sharing a fresh RM6 capture, and the day-board reply. Full suite: 475/475.
- **Cost:**
  - First RMA: the same as one RM6 (about 4 attempts / 7 credits on recent runs).
  - A deferred RMA: 0 credits.
  - A shared RMA: 0 credits.
- **Not yet verified live:** execution time and genuine PNG/text delivery through RMA. These are checked on the first approved RMA.
