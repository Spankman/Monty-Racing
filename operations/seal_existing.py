"""Encrypt existing plain research payloads in place on a private archive checkout (owner approval 11 Dec).

Every `<prefix>/**/*.json.gz` that has no `.cms` twin is encrypted to the owner certificate as
`<file>.cms` and the plain file is removed. Manifests and state files are untouched. Prints counts only.
Earlier plain versions remain in git history; removing them needs a history rewrite (separate approval).
"""
import argparse
import hashlib
import json
import os
import sys

from operations.quote_archive import encrypt


def seal(root, prefix):
    done = skipped = 0
    digest = hashlib.sha256()
    for folder, _, files in os.walk(os.path.join(root, prefix)):
        for name in sorted(files):
            if not name.endswith('.json.gz'):
                continue
            path = os.path.join(folder, name)
            target = path + '.cms'
            if os.path.exists(target):
                os.remove(path)
                skipped += 1
                continue
            raw = open(path, 'rb').read()
            digest.update(hashlib.sha256(raw).digest())
            with open(target, 'wb') as fh:
                fh.write(encrypt(raw))
            os.remove(path)
            done += 1
    return dict(prefix=prefix, sealed=done, duplicate_plain_removed=skipped, plain_sha256_digest=digest.hexdigest())


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('prefix')
    a = ap.parse_args()
    print(json.dumps(seal(a.root, a.prefix)))
    sys.exit(0)
