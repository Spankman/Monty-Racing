# Starting Work, Codex and Claude assignments from ChatGPT via GitHub — investigation

Claude, 6 December 2026. Owner request: an economical way to start agent assignments from ChatGPT, using
existing subscriptions, with duplicate-launch safeguards and real execution confirmation.
**Status:** decision 1 approved by the owner on 6 Dec 2026 and live: the issue form (`.github/ISSUE_TEMPLATE/agent-assignment.yml`) and intake workflow (`monty-agent-intake.yml`, `operations/agent_intake.py`). It launches no agent. Decisions 2 (Claude on label) and 3 remain open.

## What already works (observed in this repository)
- **ChatGPT (Work) and Codex already write to GitHub as the owner**: on 6 Dec both committed Ideas Lab cards
  and commented on #559 under the Spankman account. So ChatGPT can already *create an assignment issue* or
  comment — no new integration is needed for the "start from ChatGPT" half.
- **Monty's own workflows** run on GitHub-hosted runners (public repo: Actions minutes are free).

## How each agent can be started from a GitHub issue
| Agent | Trigger | Paid by | Setup needed | Notes |
|---|---|---|---|---|
| **Codex** | Comment `@codex <task>` on an issue or PR | ChatGPT/Codex plan entitlements (Codex cloud task) | Codex connected to the repo (already, evidently); comment must come from a linked human account | Officially documented for pull requests: mentioning @codex starts a cloud task with the PR as context and can push to the branch. A comment posted by a GitHub Actions bot will not start it. |
| **Claude** | `anthropics/claude-code-action` on an issue label or `@claude` comment | Claude subscription via `CLAUDE_CODE_OAUTH_TOKEN` (Pro/Max/Team/Enterprise), **not** metered API | Owner runs `claude setup-token` on a computer and stores the secret; Claude GitHub app installed | Uses the owner's Claude plan limits. A token is tied to the person who created it. Known failure mode: tokens can break after a plan change (regenerate). |
| **Claude (alternative)** | A scheduled Claude task that checks an assignment queue (e.g. 3×/day) | Claude subscription | Owner approves the scheduled task | No new secret, but not instant; polling must be cheap (one API read, exit if queue empty). |
| **ChatGPT Work** | No GitHub trigger exists | — | — | Work still starts in ChatGPT. It can read the queue itself ("check assignments labelled agent:work"). |

## Proposed design (for approval)
1. **One assignment issue per job**, created by the owner or by ChatGPT on the owner's behalf, from an issue
   form `.github/ISSUE_TEMPLATE/agent-assignment.yml`: agent (Claude/Codex/Work), task, priority, credit budget,
   files owned, approval needed to merge.
2. **Intake workflow** (free GitHub Actions): accepts only issues opened by the owner's account; adds
   `agent:<name>` and `state:queued`; computes a hash of the task text and closes exact duplicates opened in the
   last 24 h with a link to the original; posts a confirmation comment ("Queued for Codex").
3. **Launch**
   - Codex: the owner (or ChatGPT as the owner) comments `@codex` with the task. The intake comment includes the
     exact text to paste.
   - Claude: label `agent:claude` starts `claude-code-action` (only after the OAuth secret is approved and stored),
     with `concurrency: agent-claude-<issue>` so one issue can never run twice at once.
   - Work: the owner says "check the Monty assignment queue" in ChatGPT.
4. **Execution confirmation**: every agent must comment `STARTED` (with its run/task link) and `DONE`/`BLOCKED`
   (commits, PRs, tests, credits). The intake workflow re-checks daily and flags `state:queued` issues with no
   `STARTED` after 24 h ("not started — relaunch?"), so a silent failure is visible.
5. **Safeguards kept**: AGENTS.md startup gate, ownership split on #260, no merges without owner approval,
   PuntersEdge credit estimates before metered work, no secrets in issues.

## Subscription and cost implications
- GitHub Actions: free for this public repository.
- Codex: uses the owner's ChatGPT plan's Codex allowance; no API billing.
- Claude: subscription OAuth token uses the owner's Claude plan; avoid `ANTHROPIC_API_KEY` (metered).
- No PuntersEdge impact beyond what the assignments themselves spend (ledger tracks it).

## Owner decisions needed
1. Approve the assignment issue form and intake workflow (no agent launches; free).
2. Optionally approve Claude-on-label: run `claude setup-token` on a computer and add `CLAUDE_CODE_OAUTH_TOKEN`
   as a repository secret (Claude will walk through it; never paste it in chat).
3. Confirm Codex is connected to Spankman/Monty-Racing in Codex settings (it appears to be).

## Sources
- Codex in GitHub: https://developers.openai.com/codex/integrations/github
- Claude Code GitHub Actions: https://code.claude.com/docs/en/github-actions
