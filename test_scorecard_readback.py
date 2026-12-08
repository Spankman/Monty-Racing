import base64
from hashlib import sha1
import json
import unittest
from unittest.mock import Mock

from operations.scorecard_readback import BASE, BRANCH, PATH, retrieve


class ReadOnlyScorecardTest(unittest.TestCase):
    def test_private_pinned_blob_and_missingness_status(self):
        commit = 'a' * 40
        card = dict(schema='monty.scorecard-rollup.v1', hypothetical=True,
                    dates={'2026-12-07': 2}, groups={'lifetime': {'unresolved': 1}})
        raw = json.dumps(card).encode()
        sha = sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        entry = dict(path=PATH, sha=sha, encoding='base64', content=base64.b64encode(raw).decode())
        get = Mock(side_effect=[{'private': True}, {'object': {'sha': commit}}, entry])
        result = retrieve(get)
        self.assertEqual(result['status'], 'ARCHIVE_HASH_VERIFIED')
        self.assertEqual(result['coverage_through'], '2026-12-07')
        self.assertEqual(result['scorecard']['groups']['lifetime']['unresolved'], 1)
        self.assertEqual([c.args[0] for c in get.call_args_list],
                         [BASE, f'{BASE}/git/ref/heads/{BRANCH}', f'{BASE}/contents/{PATH}?ref={commit}'])
        bad = Mock(side_effect=[{'private': True}, {'object': {'sha': commit}}, dict(entry, sha='0'*40)])
        self.assertEqual(retrieve(bad)['status'], 'SCORECARD_UNAVAILABLE_OR_UNVERIFIED')

    def test_public_archive_is_never_read(self):
        get = Mock(return_value={'private': False})
        self.assertEqual(retrieve(get)['status'], 'PRIVATE_ARCHIVE_UNVERIFIED')
        get.assert_called_once_with(BASE)


class SimpleDisplayTest(unittest.TestCase):
    def test_sc_shows_simple_tables_first_and_reads_nothing_else(self):
        from unittest.mock import patch
        from operations import client
        from operations.scorecard_simple import build
        rows = [dict(model='V6', source='individual', kind='best', bet='WIN', outcome='WIN', stake=1.0,
                     hypothetical_return=4.2, meeting='Gosford', race='4', numbers=[5])]
        card = dict(schema='monty.scorecard-rollup.v1', hypothetical=True, dates={'2026-12-07': 1},
                    groups={}, simple=build({'2026-12-07': dict(rows=rows, created_at='2026-12-07T13:00:00')}))
        raw = json.dumps(card).encode()
        sha = sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        entry = dict(path=PATH, sha=sha, encoding='base64', content=base64.b64encode(raw).decode())
        get = Mock(side_effect=[{'private': True}, {'object': {'sha': 'b' * 40}}, entry])
        from operations import scorecard_readback
        with patch.object(scorecard_readback.retrieve, '__defaults__', (get,)):
            result = client.handle('sc')
        self.assertTrue(result['display'].startswith('MONTY SCORECARD\nLifetime'))
        self.assertIn('V6 OFFICIAL · Individual races', result['display'])
        self.assertEqual(get.call_count, 3)
