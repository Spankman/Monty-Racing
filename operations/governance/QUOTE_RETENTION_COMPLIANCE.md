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

## 6. Research price-tape collector (owner approval `31f5d88`, 6 Dec 13:53)
- Workflow `monty-price-tape.yml` **disabled** 6 Dec 13:56 AEST (no run was in progress; its cron had never fired —
  only two manual runs, 4 and 5 Dec).
- `operations/price_tape.py` now checks permission, review date and a test encryption **before** creating the
  provider client (no credits if storage would be refused), and writes `price-tape/<day>/<HHMM>.json.gz.cms`
  (CMS AES-256-GCM to the owner certificate). Encryption failure → nothing stored. Tested with a temporary key
  round trip. Re-enable the workflow only after the owner confirms (it stays disabled pending that).

## 8. Historical inventory and protection (verified 6 Dec)
All 11 branches of Monty-Private-Archive checked (tip and full history); no tags, forks or pull requests.
| Ref | Plaintext files | Where |
|---|---|---|
| `price-tape` | 16 at tip and in history | 12 raw research boards `price-tape/2026-12-04/{0839,0940,1040,1140,1240,1340}.json.gz`, `price-tape/2026-12-05/{1030,1130,1230,1330,1431,1531}.json.gz`; 4 operational summaries `price-tape/2026-12-06/ops-{47597016467-1-daily.v1,47598764428-1-daily,47601222816-1-daily,47602016681-1-daily}.json.gz` |
| `monty-operational-private-results` | 1, history only | `quotes/2026-12-06/47597016467-1-daily.json.gz`, added `d4f3ee5`, removed `86d0082`; byte-identical to the `.v1` file above |
| all other branches | 0 | |
Plaintext commits on `price-tape`: 5894849, cca584f, c00e821, 1ee7a93, c957eb3, a94322a, 5e0a0b6, b913aed, 87e5f13,
6832a5c, ea9beba, fc2b6ce, d3d1687, 19c330d, b91a922, 1a6c8d4.
Every operational summary since #579 (`3d22d12`) is `.json.gz.cms` addressed to `CN=Monty owner evidence recovery`,
serial `63FE39D7…1355` (checked: runs 47603052247, 47603216439, 47604015721).

**Encrypted copies:** all 16 files now also exist as `<path>.cms` (CMS AES-256-GCM to the owner certificate) with
`price-tape/PROTECTED_COPIES.json` recording plaintext and ciphertext SHA-256 for each (commit `1c82f3e`). Verified on
the remote: 16/16 hashes match; each ciphertext names the owner certificate and AES-256-GCM. The `quotes/` copy is
covered by the identical `.v1` file's encrypted copy. **Originals not deleted.**
**Recovery:** the same command and code path decrypts correctly with a test key (tests). Decrypting the real copies
needs the owner's private key, which no agent holds — **owner-assisted recovery check required before any deletion**:
`openssl cms -decrypt -inform DER -inkey <owner key> -recip recipient-public.pem -in <file>.cms | sha256sum` and
compare with `plaintext_sha256` in the manifest (one or two files is enough as a sample).

## 9. History remediation plan (for separate owner approval — NOT executed)
Pre-conditions: owner confirms a sample decrypts and matches; owner approves this exact plan in writing.
1. Fresh mirror: `git clone --mirror <Monty-Private-Archive>`; back it up as an encrypted bundle if the owner wants
   a rollback (`git bundle create` then CMS-encrypt).
2. Remove the 17 plaintext paths from every ref:
   `git filter-repo --invert-paths --paths-from-file plaintext-paths.txt` (the 16 `price-tape/…json.gz` paths +
   `quotes/2026-12-06/47597016467-1-daily.json.gz`). The `.cms` copies and manifest are untouched.
3. Verify: `git log --all -- <each path>` empty; `.cms` count unchanged; other branches' tips unchanged.
4. Force-push `price-tape` and `monty-operational-private-results` (`--force-with-lease`); pause Monty workflows that
   write those branches during the push (operations and recovery planner) and restart after.
5. Ask GitHub Support to run garbage collection and purge cached views for the private repository (old commit SHAs
   stay reachable by direct URL until then).
6. Delete or re-clone every other copy: agent sandboxes (this Claude session's `/home/claude/monty-private-archive`),
   any owner or agent local clones, the self-hosted runner work folder if it ever checked out the archive.
   GitHub-hosted runner checkouts are ephemeral.
Limits: GitHub's own backups and any copies already outside GitHub can't be purged by us; the rewrite changes
commit SHAs on both branches, so links in issues to those commits will break.

## 7. Calls and cost
Zero incremental provider calls (summaries are built from the board already read; tested by making the
provider client and network fail). Spend: $0. Live captures continue unchanged.

## 10. Key rotation · 6 Dec 2026 14:20 (owner "rotate")
The owner held no private key for the original certificate, so §8's first encrypted copies could not be recovered.
The owner generated a new key on his phone and proved decryption. Monty now encrypts to the new certificate with
AES-256-CBC (see RECOVERY_KEY_CUSTODY.md). The 16 historical files were re-locked from the kept plaintext originals as
`<path>.owner2026.cms`; manifest `price-tape/PROTECTED_COPIES.json` v2 (archive commit `9452c54`). The first copies
(locked to the retired key) are left in place, not deleted. **Loss:** operational summaries written between #579 and
the rotation (runs 47603052247, 47603216439, 47604015721 and any later before deployment) exist only under the retired
key and are presumed unreadable. Raw evidence bundles under the retired key likewise (7-day retention).

## 11. History remediation EXECUTED · 6 Dec 2026 ~20:30 AEST (owner "yes to all" 20:21, after the 16/16 recovery check)
- Mirror clone; `git filter-branch --index-filter 'git rm --cached …' --prune-empty` on `price-tape` and
  `monty-operational-private-results` for exactly the 17 paths in §8 (path set verified equal to every plaintext
  `.json.gz` ever on those branches). No other branch contained them.
- Force-pushed with lease: `price-tape` 0fa2a018 → b0fe7756 (28 → 15 commits; empty plaintext-only commits pruned);
  `monty-operational-private-results` c16550ec → 3df96898 (tip tree unchanged; 2 commits pruned).
- Verified on a fresh clone: 0 plaintext price files in the history of any ref. Encrypted copies kept; recovery check
  re-run after the rewrite (run 47638258553): 16/16 match.
- New SHAs for commits cited above: protected copies 1c82f3e → a7a843f3; re-lock 9452c54 → 56f7d5ad.
- Agent sandbox clones deleted.
- **Outstanding (owner):** old commits are still reachable by SHA through GitHub (e.g. 19c330d) until GitHub
  garbage-collects. Owner to ask GitHub Support to purge cached views/unreachable objects for the private
  repository Spankman/Monty-Private-Archive. GitHub backups and any non-GitHub copies are outside our control.

## 12. PuntersEdge results research data · 7 Dec 2026 (owner "fix that encryption issue" 09:10, "Go" 09:16)
- `pe-results-research` held 148 day files of raw PuntersEdge results unencrypted (missed by the §8 inventory, which covered price paths only).
- Encrypted copies `pe-results/<day>.json.gz.cms` and manifest `pe-results/PROTECTED_COPIES.json`; recovery check run 47714910355 verified 148/148.
- Plaintext removed from tip and history (`git filter-branch`, force-push with lease, 390c50fa → be288c1d). A fresh clone of all refs shows 0 plaintext results files. Post-rewrite recovery check run 47715407249: 148/148.
- The collector (`operations/acquire_pe_results.py`) now writes `.cms` only, failing closed (#596).
- Repository-checkpoint zip on that branch (code and Betfair-derived dev data, not PuntersEdge) untouched.
- Old SHAs remain fetchable by direct ID until GitHub garbage-collects (owner may request a Support purge, as in §11).
