# Archive register

Owner 17 Dec 2026: everything removed from the repo during cleanup is recorded here first, so we always know what was
tried, what it found, and where to restore it from. Git keeps every removed file forever; the restore point is the
commit or branch tip given. Research verdicts themselves live in `MONTY_RESEARCH_LIBRARY.md` and
`research/TEST_LEDGER.md` (Work's ledger) and are not deleted.

Restore a file: `git show <commit>:<path>` or `git checkout <commit> -- <path>`.

| Removed | Date | What it was | What it found / why removed | Restore from |
|---|---|---|---|---|
| **V8** (branch `v8`: `research/v8/monty_v8.py`, `research/v8/HANDOVER.md`) | 17 Dec 2026 | Grok's standalone V8 runner submitted ~29 Nov 2026 (transcribed; not the unedited Grok original) | Independent review 30 Nov: no working scorer (raises NotImplementedError), no PuntersEdge adapter, weaker command parsing and receipts than main; no predictive or latency benefit established. Parked 30 Nov, **removed by owner 17 Dec 12:21**. Don't revisit unless a genuinely new design is proposed. | branch tip `045bc0199c11a2d7f801a1784ffbb518a3e02398` |
| **V8 review** (branch `research/v8-independent-review-20261130`: `research/v8/INDEPENDENT_REVIEW.md`) | 17 Dec 2026 | Claude/Codex independent review of the V8 specimen | Recommendation: don't adopt; reuse main's pipeline; any V6-only "thin profile" idea needs replay evidence first. | branch tip `39dd36cdc96ebbcbe730c28efb34784ce813d680` |
| **RM8 shortcut** | 17 Dec 2026 | "V8 experimental baseline (parked)" in the command register | Removed with V8. The parser already rejects RM8 (tests keep asserting that). | this commit's parent |
| **monty-factor-source-probe.yml** | 17 Dec 2026 | One-off reachability probe of free §7 sources (run 49697849973) | Done: results in `research/FACTOR_SOURCES_20261216.md` (#799). Script `research/factor_source_probe.py` kept. | `10f10d2` |
| **monty-form-probe.yml** | 17 Dec 2026 | Form-blend schema probe (Krok/Betfair field names and coverage) | Done: fed `research/FORM_BLEND_PREREG_20261215.md`; form blend parked (#779). Script `research/form_schema_probe.py` kept. | `10f10d2` |
| **monty-form-completeness.yml** | 17 Dec 2026 | Form-blend per-year completeness probe | Done: fill rates recorded in the form-blend prereg. Script `research/form_completeness_probe.py` kept. | `10f10d2` |
| **monty-formfav-probe.yml** | 17 Dec 2026 | FormFav depth probe (~13 requests, counts only) | Done 10 Dec: FormFav history collector built (monty-formfav-history.yml). Module `operations/formfav_probe.py` kept. | `10f10d2` |
| **Schedules** of monty-daily-research.yml and monty-manual-intake.yml | 17 Dec 2026 | Legacy Krok research shadow (08:10) and Krok connection check (06:00) | Both failed every day since at least 12 Dec. Superseded by the production V7 and monty-krok-history.yml. Workflows kept, manual dispatch only. | `10f10d2` |
| **11 unused scripts → `archive/`** (moved, not deleted): `diagnose_history.py`, `operations/audit/{betfair_place_sensitivity, candidate_identity_audit, data_cost_pilot, feature_ablation, live_quote_probe, trailing_year_comparison, verify_pr210_evidence}.py`, `operations/recovery_acceptance.py`, `research/p4_short_fav_value.py`, `v7/run_live_daily.py` | 17 Dec 2026 | One-off diagnostics and audits (Krok history diagnostic, Betfair place sensitivity, identity audit, data-cost pilot, frozen-V6 feature ablation, live quote probe, V6/V7 trailing-year comparison, PR #210 evidence check, recovery acceptance check, short-favourite exotic value, pre-PuntersEdge V7 Krok daily runner) | Nothing imports, runs or documents them any more (checked against all code, workflows and docs). Findings are in MONTY_RESEARCH_LIBRARY.md / the original PRs. | same paths under `archive/`, or `85bd196` |

## Stale PRs closed (17 Dec 2026, owner 13:13)

Closed, not merged: late-Nov to early-Dec staging and research PRs overtaken by later work. Closing is reversible: reopen from the PR page; the code stays at the head commit listed.

| PR | Title | Branch | Head |
|---|---|---|---|
| #646 | Audit frozen model feature coverage from verified private traces | codex/predictive-input-trace-20261209 | `a7be147` |
| #621 | Reconcile the permanent Monty command register | codex/permanent-command-register-20261208 | `4deae69` |
| #616 | Stage reversible, default-off Kash PI factor | codex/kash-pi-integration | `4767238` |
| #613 | IDEA-028: Independently audit place-overlay execution assumptions | codex/idea-028-execution-audit | `3252b9d` |
| #612 | Stage independent IDEA-028 execution and evidence checks | codex/idea028-prospective-validation | `2ff444e` |
| #610 | IDEA-029: Race Class Intelligence retrospective baseline | codex/idea-029-race-class | `a7b037c` |
| #609 | Register Race Class Intelligence and independent baseline | codex/idea029-race-class-intelligence | `2c5bf11` |
| #595 | Preregister FORM-01 and reserve November-onward evaluation | codex/form-model-preregistration | `f842e31` |
| #355 | Stage as-of prior-start form feature recovery | research/prior-start-form-recovery-20261130 | `7f4bb63` |
| #592 | Verify frozen V6 market benchmark and acceptance criteria | codex/v6-market-validation-20261207 | `c46d1a3` |
| #564 | Stage publication-anchored settlement and closing-line measurement | codex/ideas-003-010-publication-scorecard | `f899457` |
| #581 | Automatic recovery: credit-aware (owner 6 Dec 13:05) | ops/recovery-credit-aware | `f4c2201` |
| #573 | Ideas Lab: reconcile numbering and register ideas 017–020 | docs/ideas-017-020-reconciliation | `d3b9f0a` |
| #234 | Owner rules and Monty living development plan | docs/living-development-plan-2026-11-25 | `d5ee7dd` |
| #235 | Staging: finite six-day PuntersEdge live acceptance trial | trial/puntersedge-acceptance-20261126 | `964a9c0` |
| #356 | Stage first compatible form input and audit frozen feature coverage | research/form-recovery-benchmark-20261130 | `621a3c8` |
| #250 | Stage Day 1 authority and settlement reliability repairs | fix/operational-consolidation-20261126 | `4c13869` |
| #255 | Stage shared PuntersEdge pricing for Monty V6 and V7 | staging/monty-puntersedge-pricing | `44324f4` |

## Legacy race-request workflows retired (21 Dec 2026, owner Y, Astra audit #6)
Retired because they processed old "Monty race: X N" issues on the retired `grok-independent-repairs` V7 branch, with no shared request lock, and posted prices and selections publicly. One of them also uploaded output for 90 days, and the 5-minute poll ran whether or not there was anything to do. Today's commands (RMA, RM6, RS, SC…) go through `monty-operations.yml` and the private archive. The script `monty_poll_race_requests.py` and its tests stay in the repo, so this can be restored from history.

| Workflow | Trigger | Last main commit with it |
|---|---|---|
| `.github/workflows/monty-poll-race-requests.yml` | cron every 5 min + push | `705b544` |
| `.github/workflows/monty-issue-request.yml` | issues opened "Monty race: " | `705b544` |
