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
