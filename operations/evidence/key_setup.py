"""Create the owner recovery key and prove a synthetic backup/restore.

Run only by the owner-triggered `monty-evidence-key-setup` workflow. Needs
MONTY_EVIDENCE_KEY_PASSPHRASE (a GitHub secret the owner created and also
saved in their password manager). Nothing secret is printed.

Outputs (stored by the workflow in Monty-Private-Archive `keys/`):
  owner-recovery-key.enc.pem  RSA-4096 private key, AES-256 encrypted with the passphrase
  recipient-public.pem        matching public certificate (safe to publish)
  key-custody.json            fingerprints and synthetic restore-test result
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def run(args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, **kwargs)


def setup(out, passphrase):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if len(passphrase) < 16:
        raise SystemExit('Passphrase must be at least 16 characters')
    env = dict(os.environ, MONTY_KEY_PASS=passphrase)
    key, cert = out / 'owner-recovery-key.enc.pem', out / 'recipient-public.pem'
    run(['openssl', 'req', '-x509', '-newkey', 'rsa:4096', '-sha256', '-days', '3650',
         '-subj', '/CN=Monty owner evidence recovery', '-keyout', str(key), '-out', str(cert),
         '-passout', 'env:MONTY_KEY_PASS'], env=env)
    key.chmod(0o600)
    fingerprint = run(['openssl', 'x509', '-in', str(cert), '-noout', '-fingerprint', '-sha256'], text=True).stdout.strip()
    # Synthetic round trip: encrypt to the new certificate, decrypt with the
    # passphrase-protected key, and compare bytes. No provider data involved.
    sample = b'Monty synthetic restore test ' + datetime.now(timezone.utc).isoformat().encode()
    with tempfile.TemporaryDirectory() as temp:
        cipher = Path(temp) / 'sample.cms'
        run(['openssl', 'cms', '-encrypt', '-aes-256-cbc', '-binary', '-outform', 'DER', '-out', str(cipher), str(cert)],
            input=sample)
        restored = run(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER', '-in', str(cipher),
                        '-inkey', str(key), '-passin', 'env:MONTY_KEY_PASS'], env=env).stdout
    record = dict(schema='monty.key-custody.v1', created_at=datetime.now(timezone.utc).isoformat(),
                  certificate_fingerprint=fingerprint,
                  certificate_sha256=hashlib.sha256(cert.read_bytes()).hexdigest(),
                  encrypted_key_sha256=hashlib.sha256(key.read_bytes()).hexdigest(),
                  synthetic_restore_test='PASSED' if restored == sample else 'FAILED',
                  custody=['Passphrase: owner password manager + GitHub secret MONTY_EVIDENCE_KEY_PASSPHRASE',
                           'Encrypted key: Monty-Private-Archive keys/ + owner download to iCloud Drive (second copy)'])
    (out / 'key-custody.json').write_text(json.dumps(record, indent=2))
    if record['synthetic_restore_test'] != 'PASSED':
        raise SystemExit('Synthetic restore failed')
    return record


if __name__ == '__main__':
    record = setup(sys.argv[1], os.environ.get('MONTY_EVIDENCE_KEY_PASSPHRASE', ''))
    print(json.dumps(dict(fingerprint=record['certificate_fingerprint'], restore=record['synthetic_restore_test'])))
