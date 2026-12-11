"""Seven-day, dry-run-only manifest for redundant settlement scratch copies."""
from datetime import timedelta
from hashlib import sha256


def manifest(archive, first_day, today, verified_digests):
    """Propose only byte-identical scratch copies with a preserved verified replacement."""
    candidates = []
    if not first_day <= today < first_day + timedelta(days=7):
        return candidates
    scratch = archive / 'settlement-working'
    if scratch.is_symlink():
        return candidates
    for path in sorted(scratch.glob('*.tmp')):
        if path.is_symlink() or not path.is_file():
            continue
        digest = sha256(path.read_bytes()).hexdigest()
        rel = verified_digests.get(digest)
        if not rel:
            continue
        replacement = archive / rel
        if (not replacement.resolve().is_relative_to(archive.resolve())
                or replacement.resolve().is_relative_to(scratch.resolve())
                or not replacement.is_file() or sha256(replacement.read_bytes()).hexdigest() != digest):
            continue
        candidates.append({'path': str(path.relative_to(archive)), 'retained': rel, 'sha256': digest})
    return candidates


def scheduled(archive, today):
    """Return only a private manifest backed by an explicitly verified copy map."""
    import json
    from datetime import date

    policy = archive / 'settlement-working' / 'cleanup-policy.json'
    if not policy.is_file() or policy.is_symlink():
        return None
    config = json.loads(policy.read_text())
    first_day = date.fromisoformat(config['first_day'])
    if not first_day <= today < first_day + timedelta(days=7):
        return None
    return {'date': today.isoformat(), 'dry_run': True,
            'candidates': manifest(archive, first_day, today, config['verified_digests'])}
