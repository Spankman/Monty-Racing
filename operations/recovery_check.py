"""Owner-approved automatic recovery check (owner 6 Dec 2026 14:42/14:53: key held as Actions secrets).

Decrypts every owner2026 protected copy listed in price-tape/PROTECTED_COPIES.json inside the runner and
compares SHA-256 with the manifest. Prints counts and hashes only -- never plaintext, never the key.
The key is written to a 0600 temp file and removed; the passphrase is passed by environment variable.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile


def decryptor(key_text, passphrase):
    folder = tempfile.mkdtemp()
    os.chmod(folder, 0o700)
    key = os.path.join(folder, 'k.pem')
    fd = os.open(key, os.O_WRONLY | os.O_CREAT, 0o600)
    os.write(fd, key_text.encode())
    os.close(fd)

    def decrypt(cipher):
        out = subprocess.run(['openssl', 'cms', '-decrypt', '-inform', 'DER', '-inkey', key,
                              '-passin', 'env:MONTY_RECOVERY_PASSPHRASE'],
                             input=cipher, capture_output=True, env=dict(os.environ, MONTY_RECOVERY_PASSPHRASE=passphrase))
        if out.returncode:
            raise ValueError('decryption failed')
        return out.stdout

    def cleanup():
        os.remove(key)
        os.rmdir(folder)
    return decrypt, cleanup


def main(sink=None):
    key_text, passphrase = os.environ.get('MONTY_RECOVERY_KEY', ''), os.environ.get('MONTY_RECOVERY_PASSPHRASE', '')
    if 'PRIVATE KEY' not in key_text or not passphrase:
        print(json.dumps(dict(status='BLOCKED', reason='recovery secrets missing or malformed')))
        return 1
    if sink is None:
        from operations.private_delivery import Sink
        sink = Sink(branch=os.environ.get('RECOVERY_BRANCH', 'price-tape'))
    manifest = json.loads(sink.read(os.environ.get('RECOVERY_MANIFEST', 'price-tape/PROTECTED_COPIES.json')))
    decrypt, cleanup = decryptor(key_text, passphrase)
    ok, failed = 0, []
    try:
        for row in manifest['files']:
            try:
                plain = decrypt(sink.read(row['encrypted_path']))
                good = hashlib.sha256(plain).hexdigest() == row['plaintext_sha256']
            except ValueError:
                good = False
            ok += good
            if not good:
                failed.append(row['encrypted_path'])
    finally:
        cleanup()
    print(json.dumps(dict(status='VERIFIED' if not failed else 'FAILED', files=len(manifest['files']),
                          matched=ok, failed=failed)))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
