"""Private per-bookmaker quote summaries from operational captures (IDEA-011 / IDEA-012).

Owner decision 6 Dec 2026 (commit 8e71851), conditional on: verified provider permission, zero incremental
provider calls, existing storage/retention safeguards, private owner-only archive, no public prices.

* Source: the PuntersEdge board Monty already read for this run (`puntersedge_adapter.LAST_BOARD`). This module
  never calls the provider (enforced by tests).
* Storage: the existing private price-tape store (Monty-Private-Archive, branch `price-tape`), path
  `price-tape/<day>/ops-<run>.json.gz.cms` -- not a new collection system.
* Encryption (owner conditional approval ebdb9f0): the PuntersEdge permission covers *encrypted* private
  retention of original responses, and GitHub's at-rest disk encryption is not shown to satisfy it. Quote
  summaries are licensed prices, so every file is encrypted with Monty's existing evidence mechanism
  (OpenSSL CMS AES-256-CBC to `operations/evidence/recipient-public.pem`, the owner recovery certificate) before
  it leaves the runner. If encryption is unavailable the summary is not stored at all (fail closed, no plaintext).
  Reading requires the owner's private key (operations/governance/RECOVERY_KEY_CUSTODY.md). Same access controls as the
  price tape and the private forecasts; never written to the public repository, issues or Actions artifacts.
* Retention: governed by `operations/evidence/policy.puntersedge.json` (PuntersEdge private retention permitted;
  reference #260 comment 7334002237; review expires 2027-06-30). Each file records `retention_policy` and
  `review_expires_at`; `expired(...)` lists files past the policy window for deletion.
* Content: per race -- race id, meeting, number, advertised start, refresh tier, closure stamp, scratchings,
  track condition; per runner -- number and name; per bookmaker -- win/place price, quote age, stale flag, tier,
  last update; plus `missing_books` (books quoting other runners in the race but not this one), bookmaker mirror
  family, and whether each book quotes the complete field freshly. Source URLs and account data are dropped.
* De-duplication: a summary whose race content is identical to the previous stored summary for the day is not
  stored again (shared/reused captures do not create copies).
* Live priority: `start()` runs the store in a background thread while enrichment and inference continue; the
  run waits for it (bounded) only after scoring.
"""
import gzip
import hashlib
import json
import threading

FIELDS = ('win_price', 'place_price', 'age_seconds', 'stale', 'refresh_tier', 'last_update')
BRANCH = 'price-tape'
MAX_AGE_SECONDS = 300
# Bookmaker families that post the same prices (IDEA-011 tape audit, 6 Dec: Ladbrokes/Neds identical 98%).
MIRROR_FAMILIES = {'ladbrokes_au': 'entain', 'neds': 'entain'}
POLICY_REFERENCE = 'operations/evidence/policy.puntersedge.json'
CERTIFICATE = 'operations/evidence/recipient-public.pem'


def encrypt(raw, certificate=None):
    """OpenSSL CMS AES-256-GCM to the owner certificate -- the same command the evidence store uses."""
    import subprocess
    from pathlib import Path
    cert = certificate or str(Path(__file__).resolve().parents[1] / CERTIFICATE)
    out = subprocess.run(['openssl', 'cms', '-encrypt', '-aes-256-cbc', '-binary', '-outform', 'DER', cert],
                         input=raw, capture_output=True, check=True, timeout=30)
    if not out.stdout or raw[:64] in out.stdout:
        raise ValueError('encryption produced no ciphertext')
    return out.stdout


def _policy():
    import os
    from pathlib import Path
    p = Path(__file__).parent / 'evidence' / 'policy.puntersedge.json'
    try:
        src = json.loads(p.read_text())['sources']['PuntersEdge']
        return dict(permitted=src.get('private_retention_permitted') is True, reference=src.get('permission_reference'),
                    review_expires_at=src.get('review_expires_at'))
    except (OSError, KeyError, ValueError):
        return dict(permitted=False, reference=None, review_expires_at=None)


def family(book):
    return MIRROR_FAMILIES.get(book, book)


def summarize(snapshot):
    races = []
    for race in (snapshot or {}).get('board') or []:
        if not isinstance(race, dict):
            continue
        scratched = {str(x) for x in (race.get('scratchings') or [])}
        runners, quoting = [], set()
        for r in race.get('runners') or []:
            books = {b['key']: {k: b.get(k) for k in FIELDS if b.get(k) is not None}
                     for b in r.get('bookmakers') or [] if isinstance(b, dict) and b.get('key')}
            quoting |= set(books)
            runners.append(dict(number=r.get('number'), name=r.get('name'), scratched=str(r.get('number')) in scratched,
                                books=books))
        active = [r for r in runners if not r['scratched']]
        complete = sorted(b for b in quoting if all(
            b in r['books'] and r['books'][b].get('win_price') and not r['books'][b].get('stale')
            and (r['books'][b].get('age_seconds') or 1e9) <= MAX_AGE_SECONDS for r in active)) if active else []
        for r in runners:
            r['missing_books'] = sorted(quoting - set(r['books']))
        races.append(dict(race_id=race.get('race_id'), meeting=race.get('venue'), race=race.get('race_number'),
                          start_time=race.get('start_time'), refresh_tier=race.get('refresh_tier'),
                          market_closed_at=race.get('market_closed_at'), scratchings=race.get('scratchings'),
                          track_condition=race.get('track_condition'),
                          track_condition_changed_at=race.get('track_condition_changed_at'),
                          books_quoting=sorted(quoting), books_complete_fresh=complete,
                          families={b: family(b) for b in sorted(quoting)}, runners=runners))
    return dict(schema='monty.quote-summary.v2', read_at=(snapshot or {}).get('read_at'), races=races)


def fingerprint(summary):
    return hashlib.sha256(json.dumps(summary['races'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def store(day, run_id, *, snapshot=None, sink=None, now=None, certificate=None):
    """Store one capture's quote summary privately. Never raises; never calls the provider."""
    try:
        policy = _policy()
        if not policy['permitted']:
            return dict(status='BLOCKED', reason='PuntersEdge private retention not permitted by policy')
        from datetime import datetime, timezone
        if not policy['review_expires_at'] or now_utc(now) >= datetime.fromisoformat(
                policy['review_expires_at'].replace('Z', '+00:00')):
            return dict(status='BLOCKED', reason='PuntersEdge permission review expired; retention stopped until renewed')
        if snapshot is None:
            import puntersedge_adapter
            snapshot = puntersedge_adapter.LAST_BOARD
        if not snapshot or not snapshot.get('board'):
            return dict(status='NO_BOARD')
        summary = summarize(snapshot)
        digest = fingerprint(summary)
        if sink is None:
            from operations.private_delivery import Sink
            sink = Sink(branch=BRANCH)
        marker = f'price-tape/{day}/ops-latest.sha256'
        previous = sink.read(marker)
        if previous and previous.decode().strip() == digest:
            return dict(status='DUPLICATE_SKIPPED', races=len(summary['races']))
        summary.update(run_id=run_id, content_sha256=digest, retention_policy=POLICY_REFERENCE,
                       permission_reference=policy['reference'], review_expires_at=policy['review_expires_at'])
        raw = gzip.compress(json.dumps(summary, separators=(',', ':')).encode(), mtime=0)
        try:
            cipher = encrypt(raw, certificate)
        except Exception as error:   # fail closed: never store licensed prices unencrypted
            return dict(status='BLOCKED', reason=f'encryption unavailable ({type(error).__name__}); nothing stored')
        sink.commit({f'price-tape/{day}/ops-{run_id}.json.gz.cms': cipher, marker: digest.encode()},
                    message='Monty operational quote summary (encrypted) [skip ci]')
        return dict(status='STORED', encrypted=True, races=len(summary['races']), bytes=len(cipher))
    except Exception as error:
        return dict(status='QUOTE_ARCHIVE_UNAVAILABLE', reason=type(error).__name__)


def now_utc(now=None):
    from datetime import datetime, timezone
    return now or datetime.now(timezone.utc)


def start(day, run_id, **kwargs):
    """Run store() in a background thread so live requests are not delayed. Returns a finish() callable."""
    box = {}
    thread = threading.Thread(target=lambda: box.update(result=store(day, run_id, **kwargs)), daemon=True)
    thread.start()

    def finish(timeout=20):
        thread.join(timeout)
        return box.get('result') or dict(status='PENDING_AT_EXIT')
    return finish


def retention_review(sink, now=None, *, apply=False):
    """List operational quote summaries due for deletion: older than the policy's retention_days, or every file
    once the permission review has expired. Dry run by default; deletion needs apply=True AND the environment
    variable QUOTE_DELETION_OWNER_APPROVED=yes (owner decision). Returns what was (or would be) deleted."""
    import os
    from datetime import date, datetime, timedelta, timezone
    from pathlib import Path
    now = now_utc(now)
    policy_file = json.loads((Path(__file__).parent / 'evidence' / 'policy.puntersedge.json').read_text())
    days = int(policy_file.get('retention_days') or 0)
    review = _policy()['review_expires_at']
    review_lapsed = not review or now >= datetime.fromisoformat(review.replace('Z', '+00:00'))
    due = []
    for entry in sink.api(f'contents/price-tape?ref={BRANCH}', optional=True) or []:
        try:
            folder_day = date.fromisoformat(entry.get('name', ''))
        except ValueError:
            continue
        if review_lapsed or (days and folder_day < (now - timedelta(days=days)).date()):
            files = sink.api(f"contents/price-tape/{entry['name']}?ref={BRANCH}", optional=True) or []
            due += [f"price-tape/{entry['name']}/{f['name']}" for f in files if f.get('name', '').startswith('ops-')]
    # NOTE: this removes files from the branch tip only. Earlier commits keep the bytes until history is rewritten
    # (see operations/governance/QUOTE_RETENTION_COMPLIANCE.md); that needs separate owner approval.
    if apply and due and os.getenv('QUOTE_DELETION_OWNER_APPROVED') == 'yes':
        sink.commit({}, deletions=due, message='Delete expired operational quote summaries (owner-approved) [skip ci]')
        return dict(deleted=due, applied=True)
    return dict(deleted=due, applied=False, review_lapsed=review_lapsed, retention_days=days)
