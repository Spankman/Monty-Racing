"""Private-archive evidence storage: synthetic backup and restore, no network."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from operations.evidence import private_archive
from operations.evidence.verify import open_bundle
from test_evidence_retention import Retention


class FakeSink:
    """In-memory stand-in for the GitHub contents API of a private repo."""
    def __init__(self, private=True, existing=(), fail=False):
        self.private, self.fail = private, fail
        self.files = {path: b'old' for path in existing}
        self.commits = []

    def api(self, path, method='GET', body=None, optional=False):
        if self.fail:
            raise RuntimeError('network down')
        if path == '':
            return dict(private=self.private)
        if path.startswith('git/ref/heads/'):
            return dict(object=dict(sha='head'))
        if path.startswith('git/commits/'):
            return dict(tree=dict(sha='tree'))
        if path.startswith('git/trees/'):
            return dict(tree=[dict(path=p, type='blob') for p in self.files])
        raise AssertionError(path)

    def commit(self, files, deletions=(), message=''):
        self.files.update(files)
        for path in deletions:
            self.files.pop(path)
        self.commits.append(message)
        return f'commit-{len(self.commits)}'


class PrivateEvidenceArchive(Retention):
    def test_synthetic_backup_and_restore_from_private_archive(self):
        recorder, index, anchor = self.seal()
        sink = FakeSink()
        status = private_archive.archive(self.root, sink=sink, today=date(2026, 11, 26))
        self.assertEqual(status['status'], 'ARCHIVED')
        stored = {p: b for p, b in sink.files.items() if p.endswith('evidence.cms')}
        self.assertEqual(len(stored), 1)
        path, cipher = stored.popitem()
        self.assertTrue(path.startswith('evidence/2026-11-28/run/'))  # 2-day policy
        self.assertFalse(any(b'PRIVATE KEY' in raw or raw.startswith(b'PK') for raw in sink.files.values()))
        # Restore using only what the private archive holds plus the owner key.
        with TemporaryDirectory() as restore:
            restored = Path(restore) / 'evidence.cms'
            restored.write_bytes(cipher)
            result = open_bundle(restored, self.certroot / 'key', self.root / 'receipt.json',
                                 self.root / 'forecast.json', anchor, Path(restore) / 'out', clock=self.at)
        self.assertGreater(result['verified_files'], 0)

    def test_public_repository_refused(self):
        self.seal()
        sink = FakeSink(private=False)
        status = private_archive.archive(self.root, sink=sink)
        self.assertEqual(status['status'], 'PRIVATE_EVIDENCE_ARCHIVE_FAILED')
        self.assertEqual(sink.commits, [])

    def test_failure_never_raises(self):
        self.seal()
        status = private_archive.archive(self.root, sink=FakeSink(fail=True))
        self.assertEqual(status['status'], 'PRIVATE_EVIDENCE_ARCHIVE_FAILED')
        self.assertEqual(private_archive.archive(self.root / 'missing', sink=FakeSink())['status'], 'NOTHING_TO_ARCHIVE')

    def test_expired_folders_pruned_current_kept(self):
        self.seal()
        sink = FakeSink(existing=['evidence/2026-11-20/a/evidence.cms', 'evidence/2026-11-26/b/evidence.cms',
                                  'runs/2026-11-20/x/forecast.json'])
        status = private_archive.archive(self.root, sink=sink, today=date(2026, 11, 26))
        self.assertEqual((status['status'], status['pruned_files']), ('ARCHIVED', 1))
        self.assertNotIn('evidence/2026-11-20/a/evidence.cms', sink.files)
        self.assertIn('evidence/2026-11-26/b/evidence.cms', sink.files)
        self.assertIn('runs/2026-11-20/x/forecast.json', sink.files)

    def test_no_evidence_makes_no_calls(self):
        sink = FakeSink(fail=True)  # any call would fail
        self.assertEqual(private_archive.archive(self.root, sink=sink)['status'], 'NOTHING_TO_ARCHIVE')

    def test_disabled_recorder_archives_nothing(self):
        self.policy = None
        self.assertEqual(private_archive.archive(self.root, sink=FakeSink())['status'], 'NOTHING_TO_ARCHIVE')

    def test_hosted_actions_variable_text_policy_accepted(self):
        from operations.evidence.store import Recorder
        recorder = Recorder(self.root / 'inline', 'inline', 'SIMULATED FIXTURE', json.dumps(self.policy),
                            self.certroot / 'cert', clock=lambda: self.at)
        self.assertEqual(recorder.status, 'COLLECTING')

    def test_passphrase_protected_owner_key_restores_synthetic_packet(self):
        import os
        from unittest.mock import patch
        from operations.evidence.key_setup import setup
        from operations.evidence.store import Recorder, encoded, sha
        with TemporaryDirectory() as keys:
            record = setup(keys, 'synthetic-test-passphrase-0123')
            self.assertEqual(record['synthetic_restore_test'], 'PASSED')
            self.assertIn(b'ENCRYPTED PRIVATE KEY', (Path(keys) / 'owner-recovery-key.enc.pem').read_bytes())
            r = Recorder(self.root / 'run', 'test-run', 'SIMULATED FIXTURE', self.policy,
                         Path(keys) / 'recipient-public.pem', clock=lambda: self.at)
            payload = dict(success=True, data=[]); r.snapshot(payload)
            r.raw(encoded(payload), '/api/v1/racing/meetings')
            prediction = dict(run_id='test-run', races=[], provider_snapshot_sha256=sha(encoded(payload)))
            index = r.seal(prediction); forecast = encoded(dict(prediction, evidence=index))
            receipt = encoded(dict(run_id='test-run', forecast_sha256=sha(forecast), evidence=index))
            (self.root / 'forecast.json').write_bytes(forecast); (self.root / 'receipt.json').write_bytes(receipt)
            with patch.dict(os.environ, MONTY_EVIDENCE_KEY_PASSPHRASE='synthetic-test-passphrase-0123'):
                result = open_bundle(self.root / 'run/evidence-sealed/evidence.cms', Path(keys) / 'owner-recovery-key.enc.pem',
                                     self.root / 'receipt.json', self.root / 'forecast.json', sha(receipt),
                                     self.root / 'restored', clock=self.at)
            self.assertGreater(result['verified_files'], 0)

    def test_workflow_never_uploads_evidence_publicly(self):
        text = Path('.github/workflows/monty-operations.yml').read_text()
        self.assertNotIn('evidence-sealed', text)
        self.assertIn('operations.evidence.private_archive', text)


if __name__ == '__main__':
    unittest.main()


def load_tests(loader, standard, pattern):
    """Run only this module's tests, not the inherited Retention suite."""
    return unittest.TestSuite(PrivateEvidenceArchive(name) for name in vars(PrivateEvidenceArchive)
                              if name.startswith('test_'))
