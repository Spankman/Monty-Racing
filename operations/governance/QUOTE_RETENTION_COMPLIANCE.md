# Quote-summary retention — compliance record

Claude, #562, 6 December 2026. Owner conditional approvals: retention `8e71851`, PR #579 `ebdb9f0`.
Scope: per-bookmaker quote summaries from Monty's own operational PuntersEdge captures (IDEA-011/012).

## 1. Provider permission and encryption
- **Evidence:** owner-supplied written PuntersEdge reply, 2 Dec 2026, recorded at #260 comment 7334002237 and in
  `operations/evidence/policy.puntersedge.json` (Hobby personal licence §8.1 private retention, §3.4 AI processing
  for personal research, §8.4 derived statistics; no redistribution or public display; review expires 2027-06-30).
- **What the permission covers:** "original API responses in private *encrypted* storage" and "encrypted storage
  in a private GitHub repository". The question put to the provider (PROVIDER_PERMISSIONS_AND_DELIVERY.md)
  described responses **encrypted to the owner's private recovery certificate**. Monty's design keeps raw inputs
  encrypted separately and allows only permitted *derived* outputs in the private results repository.
- **Finding:** GitHub encrypts Git data at rest on its own disks, but that is the platform's encryption with
  GitHub-held keys, not the owner-controlled encryption the permission was requested and granted for. Equivalence
  cannot be established from the evidence held, so **GitHub at-rest encryption is not relied on**.
- **Fix (PR #579):** quote summaries are licensed prices close to raw responses, so each file is now encrypted on
  the runner with Monty's existing evidence mechanism — OpenSSL CMS AES-256-GCM to
  `operations/evidence/recipient-public.pem` (owner recovery certificate; SHA-256 fingerprint
  `52:F1:63:15:…:AF:BE`, valid to 2036-11-29) — and stored as `price-tape/<day>/ops-<run>.json.gz.cms`. If
  encryption fails, nothing is stored (fail closed). No new infrastructure or cost.
- **Consequence:** reading the summaries for research needs the owner's private key under
  RECOVERY_KEY_CUSTODY.md. Agents cannot read them without the owner decrypting or granting approved access.

## 2. Permission enforcement
Every write checks the policy: retention not permitted → BLOCKED; permission reference or review date missing →
BLOCKED; review date (2027-06-30) passed → BLOCKED. Tested.

## 3. Existing plaintext copies (before PR #579)
Four unencrypted summaries were written under #576/#578 on 6 Dec 2026 (the last by a run already in flight when #579 merged):
- `price-tape/2026-12-06/ops-47597016467-1-daily.v1.json.gz` (moved from the results branch)
- `price-tape/2026-12-06/ops-47598764428-1-daily.json.gz`
- `price-tape/2026-12-06/ops-47601222816-1-daily.json.gz` (13:03 AEST, commit b91a922)
- `price-tape/2026-12-06/ops-47602016681-1-daily.json.gz` (13:12 AEST, started on pre-#579 code)
and the original `quotes/2026-12-06/47597016467-1-daily.json.gz` remains in the **history** of the
`monty-operational-private-results` branch (deleted from its tip). All are in the private repository only.
They are **not deleted** — deletion and history rewriting need separate owner approval.

## 4. Deletion: what "deleted" means
- **Ordinary deletion** (a commit removing the file, e.g. `retention_review(apply=True)` with owner approval)
  removes it from the branch tip only. The bytes stay reachable in earlier commits, in any clone, and in
  GitHub's object storage.
- **Permanent removal** requires rewriting the history of every branch and tag that contains the objects
  (e.g. `git filter-repo --path … --invert-paths` on a fresh mirror clone), force-pushing, deleting stale
  branches/tags, and then asking GitHub Support to purge cached views and unreachable objects. Pull requests or
  forks that reference the old commits can keep them reachable until GitHub removes them; local clones (agent
  workspaces, the owner's devices) must also be deleted or rewritten. GitHub backups are outside our control.

## 5. Owner-controlled deletion procedure (prepared, not executed)
1. Owner approves in writing the exact paths and branches (quote the commit SHAs).
2. Dry run: `retention_review(sink)` lists tip files; `git log --all -- <path>` on a mirror clone lists every
   commit containing them.
3. Tip deletion: run `retention_review(sink, apply=True)` with `QUOTE_DELETION_OWNER_APPROVED=yes`.
4. History removal (only if the owner also approves a rewrite of the private archive): mirror clone →
   `git filter-repo --invert-paths --path <each path>` → verify with `git log --all` → force-push affected
   branches → request a GitHub Support cache purge for the private repository → delete all other clones.
5. Record the approval, commands, verification output and date in this file.

## 6. Related finding (outside PR #579)
The separate research price-tape collector (`operations/price_tape.py`, owner-approved 4 Dec, daily cron
`4 2 * * *`) stores **raw boards unencrypted** on the same branch (12 files, 4–5 Dec). The same reasoning
applies. Recommended: owner decision to suspend it or switch it to the same encryption. Not changed here.

## 7. Calls and cost
Zero incremental provider calls (summaries are built from the board already read; tested by making the
provider client and network fail). Spend: $0. Live captures continue unchanged.
