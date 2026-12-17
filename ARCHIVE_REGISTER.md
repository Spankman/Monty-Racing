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
