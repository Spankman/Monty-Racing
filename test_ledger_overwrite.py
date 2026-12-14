"""Owner 14 Dec: the automatic 08:10 board wrote the roughie ledger first, then the guard silently dropped the
owner's own slip run (1R), so the results ticket scored a slip the owner never saw. Manual slip runs replace it."""
import unittest

from operations.private_delivery import Sink


class FakeSink(Sink):
    def __init__(self, existing):
        self.branch = 'ops'
        self.existing = set(existing)
        self.trees = []

    def api(self, path, method='GET', body=None, optional=False):
        if path == '':
            return dict(private=True)
        if path == 'git/blobs':
            return dict(sha='blob')
        if path.startswith('git/ref/heads/'):
            return dict(object=dict(sha='head'))
        if path.startswith('git/commits/'):
            return dict(tree=dict(sha='t'))
        if path.startswith('contents/'):
            name = path[len('contents/'):].split('?')[0]
            return dict(sha='x') if name in self.existing else None
        if path == 'git/trees':
            self.trees.append([e['path'] for e in body['tree']])
            return dict(sha='new-tree')
        if path == 'git/commits':
            return dict(sha='new')
        if path.startswith('git/refs/heads/'):
            return dict()
        raise AssertionError(path)


class LedgerOverwrite(unittest.TestCase):
    files = {'daily-roughies/2026-12-14.json': b'{}', 'slips/2026-12-14.json': b'{}'}

    def test_automatic_writer_never_replaces_an_existing_ledger(self):
        sink = FakeSink({'daily-roughies/2026-12-14.json'})
        sink.commit(dict(self.files))
        self.assertEqual(sink.trees[-1], ['slips/2026-12-14.json'])

    def test_owner_slip_run_replaces_the_automatic_ledger(self):
        sink = FakeSink({'daily-roughies/2026-12-14.json'})
        sink.commit(dict(self.files), ledger_overwrite=True)
        self.assertEqual(sorted(sink.trees[-1]), sorted(self.files))

    def test_slip_runs_commit_with_overwrite(self):
        import inspect
        from operations import slip_runs
        self.assertIn('ledger_overwrite=True', inspect.getsource(slip_runs.record_run))


if __name__ == '__main__':
    unittest.main()
