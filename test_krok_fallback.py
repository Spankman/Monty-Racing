"""Owner-approved labelled Krok fallback for single races PuntersEdge cannot cover (6 Dec 2026 13:42)."""
from copy import deepcopy
import os
import unittest
from unittest.mock import patch

import monty_operations as ops
import test_monty_operations as original
from operations import issue_delivery


class KrokFallback(unittest.TestCase):
    setUp = original.RunTests.setUp
    scorer = original.RunTests.scorer

    def run_single(self, krok, pe=None):
        pe = pe or dict(success=True, data=[], meta=dict(provider='PuntersEdge', has_more=False, omissions=[], discovered_races=[dict(meeting='Test', race=1,scheduled_start=self.payload['data'][0]['races'][0]['jump_time'])]))
        with patch.object(ops, 'KROK_FETCH', krok), patch.dict(os.environ, {'KROK_API_KEY': 'test'}):
            return ops.execute(self.day, self.root / 'single', self.v7, run_id='single', payload=pe, captured=self.now,
                               request=ops.command('RM6 Test 1', self.day), fixture=True, scorer=self.scorer)

    def test_meeting_absent_on_puntersedge_uses_labelled_krok(self):
        calls = []
        def krok(day, key, **kw):
            calls.append(kw.get('command'))
            return deepcopy(self.payload)
        f = self.run_single(krok)
        self.assertEqual(len(calls), 1)                                   # one Krok read
        self.assertEqual(f['provider'], 'Krok')
        self.assertEqual(f['provider_fallback']['outcome'], 'USED')
        self.assertEqual(f['provider_fallback']['primary_reason'], 'meeting_absent_from_provider_snapshot')
        self.assertEqual(f['models']['V6']['status'], 'SCORED')
        view = ops.projection(f, dict(version='V6', view='provisional'))
        self.assertIn('Krok Odds', view['provider'])
        self.assertTrue(all('KROK' in r['note'] for r in view['races']))

    def test_krok_also_missing_keeps_original_block(self):
        empty = dict(success=True, data=[], meta={'has_more': False})
        f = self.run_single(lambda day, key, **kw: empty)
        self.assertEqual(f['provider'], 'PuntersEdge')
        self.assertEqual(f['provider_fallback']['outcome'], 'KROK_BLOCKED')
        self.assertIn('meeting_absent_from_provider_snapshot', ' '.join(f['blockers']))

    def test_krok_error_keeps_original_block(self):
        def broken(day, key, **kw):
            raise OSError('free plan exhausted')
        f = self.run_single(broken)
        self.assertEqual(f['provider_fallback']['outcome'], 'KROK_UNAVAILABLE')
        self.assertNotEqual(f['models']['V6']['status'], 'SCORED')

    def test_missing_identity_never_falls_back(self):
        calls=[]
        pe=dict(success=True,data=[],meta=dict(provider='PuntersEdge',has_more=False,omissions=[]))
        f=self.run_single(lambda *a,**kw:calls.append(1),pe=pe)
        self.assertEqual(calls,[])
        self.assertEqual(f['provider_fallback']['outcome'],'NOT_ATTEMPTED')

    def test_jumped_or_closed_never_falls_back(self):
        pe = dict(success=True, data=[], meta=dict(provider='PuntersEdge', has_more=False, omissions=[
            dict(meeting='Test', race=1, reason='Race explicitly closed or in play')]))
        calls = []
        f = self.run_single(lambda day, key, **kw: calls.append(1) or deepcopy(self.payload), pe=pe)
        self.assertEqual(calls, [])
        self.assertNotIn('provider_fallback', f)

    def test_issue_reply_labels_fallback(self):
        f = dict(provider_fallback=dict(outcome='USED', primary_reason='meeting_absent_from_provider_snapshot'))
        self.assertIn('KROK FALLBACK', ' '.join(self.reply_lines(f)))

    def reply_lines(self, extra):
        forecast = dict(dict(status='COMPLETED_ASSESSMENTS', date=self.day, run_id='r', models={}, source_mode='LIVE',
                             provider='Krok', provider_snapshot_sha256='x'), **extra)
        req = ops.command('RM6 Test 1', self.day)
        return [issue_delivery.result_body(req, forecast, {'forecast_sha256': 'f'}, dict(workflow_url='u', run_id='r', request_status='COMPLETED', receipt_sha256='r'))]

if __name__ == '__main__':
    unittest.main()

