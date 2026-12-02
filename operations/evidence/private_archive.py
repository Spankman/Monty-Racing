"""Store sealed (encrypted) evidence in the owner-only private archive.

PuntersEdge permission (#260 comment 7334002237) covers encrypted storage in a
*private* GitHub repository. Public-repo Actions artifacts are downloadable by
any signed-in GitHub user, so sealed evidence goes here instead.

* Only ciphertext (`*.cms`) and hash/metadata indices are copied. Plaintext,
  keys and credentials never are.
* The destination must report `private: true`; otherwise nothing is written.
* Paths are grouped by expiry date. Each run prunes folders past expiry from
  the branch head, honouring the policy's retention cap. Git history still
  holds earlier commits: head pruning is not erasure.
* Never raises: a failure returns a status and never interrupts selections.

Run: python -m operations.evidence.private_archive operations_output
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from operations.private_delivery import Sink, PrivateDeliveryError, sha

PREFIX = 'evidence'
SCHEMA = 'monty.private-evidence-archive.v1'


def _today():
    return datetime.now(timezone.utc).date()


def collect(output):
    """Yield (run_dir, {archive_path: bytes}) for each sealed or interrupted run."""
    for run in sorted(Path(output).iterdir()) if Path(output).is_dir() else []:
        if not run.is_dir() or run.is_symlink():
            continue
        files = {}
        sealed = run / 'evidence-sealed'
        index_path = sealed / 'evidence-index.json'
        expires = None
        if index_path.is_file():
            index = json.loads(index_path.read_bytes())
            expires = index.get('expires_at')
            for name in ('evidence.cms', 'evidence-index.json'):
                if (sealed / name).is_file():
                    files[name] = (sealed / name).read_bytes()
        checkpoints = run / 'evidence-checkpoints'
        for path in sorted(checkpoints.glob('*')) if checkpoints.is_dir() else []:
            if path.suffix in ('.cms', '.json') and path.is_file() and not path.is_symlink():
                files['checkpoints/' + path.name] = path.read_bytes()
                if path.suffix == '.json' and expires is None:
                    expires = json.loads(path.read_bytes()).get('expires_at')
        recovery = run / 'evidence-recovery.json'
        if recovery.is_file():
            files['evidence-recovery.json'] = recovery.read_bytes()
        if not files:
            continue
        if not expires:
            raise ValueError('Sealed evidence without expiry')
        if any(b'PRIVATE KEY' in raw for raw in files.values()):
            raise ValueError('Key material in evidence output')
        yield run, expires[:10], files


def expired_folders(sink, today):
    """Return archive paths of expiry folders strictly before today."""
    from operations.private_delivery import BRANCH
    head = sink.api('git/ref/heads/' + BRANCH)['object']['sha']
    tree = sink.api('git/trees/' + sink.api('git/commits/' + head)['tree']['sha'] + '?recursive=1')
    stale = []
    for item in tree.get('tree', []):
        parts = item['path'].split('/')
        if item['type'] == 'blob' and parts[0] == PREFIX and len(parts) > 2:
            try:
                expiry = datetime.strptime(parts[1], '%Y-%m-%d').date()
            except ValueError:
                continue
            if expiry < today:
                stale.append(item['path'])
    return stale


def archive(output, *, sink=None, today=None):
    today = today or _today()
    status = dict(schema=SCHEMA, status='NOTHING_TO_ARCHIVE', runs=[], pruned_files=0)
    try:
        runs = list(collect(output))
        if not runs:  # Recorder off or nothing sealed: no API calls at all.
            return status
        sink = sink or Sink()
        if sink.api('').get('private') is not True:
            raise PrivateDeliveryError('private_repository_required')
        files = {}
        for run, expiry, run_files in runs:
            base = f'{PREFIX}/{expiry}/{run.name}/'
            files.update({base + name: raw for name, raw in run_files.items()})
            status['runs'].append(dict(run=run.name, expiry_folder=expiry,
                                       files={name: sha(raw) for name, raw in run_files.items()}))
        stale = [path for path in expired_folders(sink, today) if path not in files]
        if not files and not stale:
            return status
        commit = sink.commit(files, deletions=stale, message='Private Monty sealed evidence [skip ci]')
        status.update(status='ARCHIVED' if files else 'PRUNED_ONLY', commit=commit, pruned_files=len(stale))
    except Exception as error:  # Never interrupt selections.
        status.update(status='PRIVATE_EVIDENCE_ARCHIVE_FAILED', reason=type(error).__name__)
    return status


def main(output):
    status = archive(output)
    for run in Path(output).iterdir() if Path(output).is_dir() else []:
        if (run / 'public').is_dir():
            (run / 'public' / 'private-evidence-archive.json').write_text(json.dumps(status, sort_keys=True, indent=2))
    print(json.dumps(dict(status=status['status'], runs=len(status['runs']), pruned=status['pruned_files'])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'operations_output'))
