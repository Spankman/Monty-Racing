# Switching on the secure recorder: owner steps (iPhone)

Takes about 10 minutes. Never paste a password or key into a chat.

## 1. Make a passphrase
- Open the **Passwords** app, tap **+**, and set the title to `Monty recovery key`.
- Tap the password box and choose **Strong Password** (or type one of 16+ characters).
- Tap **Save**, then copy the password.

## 2. Give GitHub the passphrase
- In Safari open: https://github.com/Spankman/Monty-Racing/settings/secrets/actions/new
- Name: `MONTY_EVIDENCE_KEY_PASSPHRASE`. Secret: paste the passphrase. Tap **Add secret**.

## 3. Tell Claude "key ready"
Claude runs the key setup. GitHub makes the key, locks it with your passphrase, saves it in your private archive and proves a test restore works. You will get the fingerprint.

## 4. Keep a second copy
- In Safari open the private archive file Claude links (`keys/owner-recovery-key.enc.pem`).
- Tap **Download**, then **Save to Files → iCloud Drive**.
- It is useless without the passphrase, which stays in Passwords.

## 5. Approve switching on
Reply "approve recorder". Claude then sets `MONTY_EVIDENCE_POLICY` to `operations/evidence/policy.puntersedge.json` (7-day cap) and checks the next normal capture. To switch it off at any time, say "recorder off".

## 6. Optional: keep data long-term
PuntersEdge allows it. Reply "approve long-term" and Claude merges the prepared change that lifts the 7-day cap.

What this protects: only encrypted files reach the private archive, nothing goes to the public repo, and recording problems never stop your tips.
