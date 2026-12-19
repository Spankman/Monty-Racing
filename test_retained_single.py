"""Offline #837 replay. Set MONTY_836_ROOT to a retained public results checkout."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from monty_operations import timestamp
from operations import retained_single as fast, transport, issue_delivery, ingress


@unittest.skipUnless(os.getenv('MONTY_836_ROOT'), 'requires retained #836')
class Retained(unittest.TestCase):
    def setUp(self):
        root = Path(os.environ['MONTY_836_ROOT'])
        self.i = i = json.loads((root/'requests/836.json').read_bytes())
        self.req = dict(i['request'], requested_at='2026-12-19T01:24:40Z')
        self.now = timestamp('2026-12-19T01:25:12Z')
        self.data = {i[k+'_path']: (root/i[k+'_path']).read_bytes() for k in ('forecast','receipt')}
        for k in ('forecast','receipt'):
            self.assertEqual(hashlib.sha256(self.data[i[k+'_path']]).hexdigest(), i[k+'_sha256'])
        self.f, self.r = map(json.loads, self.data.values())
        self.p = self.f['private_delivery']
        self.v = self.p['race_validity'][0]
        # Backport only the verified advertised jump from the original private forecast.
        self.v['scheduled_start'] = '2026-12-19T01:35:00Z'
        self.seal()
        for ctx in [patch.dict(os.environ, GITHUB_SHA=i['models']['V6']['commit']),
                    patch.object(transport, 'read_bytes', self.data.get),
                    patch.object(transport, 'api', side_effect=AssertionError('network disabled')),
                    patch.object(fast, 'utcnow', return_value=self.now),
                    patch.object(issue_delivery, 'utcnow', return_value=self.now)]:
            ctx.start()
            self.addCleanup(ctx.stop)

    def seal(self):
        for kind, value in [('forecast',self.f),('receipt',self.r)]:
            raw = json.dumps(value).encode()
            self.data[self.i[kind+'_path']] = raw
            self.i[kind+'_sha256'] = hashlib.sha256(raw).hexdigest()
            self.r['forecast_sha256'] = self.i['forecast_sha256']
        self.data[fast.key(self.req)] = json.dumps(self.i).encode()

    def check(self):
        self.seal()
        return fast.checked(self.i, self.req, self.now)

    def test_same_png_and_body(self):
        f, r, _ = self.check()
        response = issue_delivery.result_body(self.req, f, r, self.i)
        self.assertEqual(response, issue_delivery.archived_result(self.req, self.i))
        self.assertIn(self.p['commit']+'/'+self.p['tickets']['combined-assessments.png'], response)

    def test_new_selection_after_capture_is_never_a_hit(self):
        later = dict(self.req, requested_at=self.now.isoformat())
        self.assertFalse(transport.reusable(self.i, later, self.now))
        self.assertFalse(fast.serve(later, 999))

    def test_new_command_queues_while_check_only_reads(self):
        from operations import client
        with patch.object(transport,'requests',return_value=[(836,self.req)]), \
             patch.object(transport,'read',return_value=self.i), \
             patch.object(transport,'api',return_value={'status':'completed','conclusion':'success'}), \
             patch.object(transport,'enqueue',return_value=999) as enqueue:
            checked = client.handle('C',request_id=836,now=self.now)
            self.assertEqual(checked['run_id'],self.i['run_id'])
            enqueue.assert_not_called()
            new = client.handle('RM6 Randwick 1',now=self.now,country='AU')
            self.assertEqual(new['request_id'],999)
            enqueue.assert_called_once()

    def test_intent(self):
        for change in [dict(race='2'),dict(country='NZ'),dict(meeting='Randwick K'),
                       dict(date='2026-12-20'),dict(exotics_requested=True),dict(version='V7'),
                       dict(ticket='sweet-spot')]:
            self.assertIsNone(fast.checked(self.i, dict(self.req, **change), self.now))

    def test_misindexed(self):
        self.v['meeting']='Randwick K'
        self.assertIsNone(self.check())

    def test_duplicate(self):
        self.p['race_validity'].append(self.v)
        self.assertIsNone(self.check())

    def test_jump(self):
        self.v['scheduled_start']=self.now.isoformat()
        self.assertIsNone(self.check())

    def test_time(self):
        self.now = timestamp(self.v['valid_until'])
        self.assertIsNone(self.check())
        self.now = timestamp(self.v['captured_at']) - timedelta(seconds=1)
        self.assertIsNone(self.check())

    def test_old_poll(self):
        self.v['price_observed_at']=(self.now-timedelta(seconds=300)).isoformat()
        self.assertIsNone(self.check())

    def test_model(self):
        for doc in self.f,self.i,self.r:
            doc['models']['V6']['model_sha256']='0'*64
        self.assertIsNone(self.check())

    def test_corrupt(self):
        for path in self.i['receipt_path'],self.i['forecast_path']:
            with patch.dict(self.data, {path:b'corrupt'}):
                self.assertIsNone(fast.checked(self.i,self.req,self.now))

    def test_no_ticket(self):
        self.p['tickets'].pop('combined-assessments.png')
        self.assertIsNone(self.check())

    def test_no_commit(self):
        self.p['commit']=''
        self.assertIsNone(self.check())

    def test_wrong_provider(self):
        self.i['provider']='Krok'
        self.assertIsNone(self.check())

    def test_evidence_first(self):
        events=[]
        with patch.object(transport,'request_for_issue',return_value=self.req), \
             patch.object(issue_delivery,'find',return_value=None), \
             patch.object(transport,'write_index',side_effect=lambda *a,**kw: events.append('save')), \
             patch.object(issue_delivery,'report',side_effect=lambda *a:events.append('send') or True):
            self.assertTrue(fast.serve(self.req,999))
        self.assertEqual(events,['save','send'])

    def test_expired_after_write(self):
        sent = []
        def save(*args, **kwargs):
            fast.utcnow.return_value = timestamp(self.v['valid_until'])
        with patch.object(transport,'request_for_issue',return_value=self.req), \
             patch.object(issue_delivery,'find',return_value=None), \
             patch.object(transport,'write_index',side_effect=save), \
             patch.object(transport,'api',side_effect=lambda path,method,obj: sent.append(obj['body']) or True):
            self.assertTrue(fast.serve(self.req,999))
        self.assertIn('expired',sent[0])
        self.assertNotIn('.png',sent[0])

    def test_failed_save(self):
        with patch.object(transport,'request_for_issue',return_value=self.req), \
             patch.object(issue_delivery,'find',return_value=None), \
             patch.object(transport,'write_index',side_effect=transport.GitHubError(409)), \
             patch.object(issue_delivery,'report') as report:
            self.assertFalse(fast.serve(self.req,999))
            report.assert_not_called()

    def test_terminal(self):
        with patch.object(transport,'request_for_issue',return_value=self.req), \
             patch.object(issue_delivery,'find',return_value={'id':1}), \
             patch.object(issue_delivery,'report') as report:
            self.assertTrue(fast.serve(self.req,999))
            report.assert_not_called()

    def test_atomic(self):
        writes=[]
        def api(path, method='GET', body=None, optional=False):
            if method=='GET':
                if path.startswith('contents/'):
                    self.assertTrue(path.endswith('?ref=parent'))
                    return None
                return {'object':{'sha':'parent'},'tree':{'sha':'base'}}
            writes.append((path,body))
            return {'sha':'created'}
        with TemporaryDirectory() as tmp, patch.object(transport,'api',api):
            for name in ('forecast','receipt'):
                Path(tmp,name+'.json').write_bytes(self.data[self.i[name+'_path']])
            self.r.pop('delivery_manifest_sha256',None)
            Path(tmp,'receipt.json').write_text(json.dumps(self.r))
            transport.publish(tmp,self.i['run_id'],self.i['date'],836,request=self.req)
        paths={x['path'] for x in writes[0][1]['tree']}
        self.assertEqual(paths,{fast.key(self.req),'requests/836.json',self.i['forecast_path'],self.i['receipt_path']})
        self.assertFalse(writes[-1][1]['force'])


class Routing(unittest.TestCase):
    def test_lane(self):
        with TemporaryDirectory() as tmp:
            event = Path(tmp,'event')
            out = Path(tmp,'output')
            event.write_text(json.dumps({'issue':dict(user=dict(login='Spankman'),title='RM6 Randwick 1',
                number=999,body='',created_at='2026-12-19T01:25:12Z')}))
            with patch.dict(os.environ,GITHUB_EVENT_PATH=str(event),GITHUB_OUTPUT=str(out),
                            GITHUB_EVENT_NAME='issues',GITHUB_RUN_ID='1'), \
                 patch.object(fast,'serve',side_effect=[True,False]),patch.object(issue_delivery,'report'):
                ingress.main()
                self.assertFalse(out.exists())
                ingress.main()
                self.assertIn('lane=single', out.read_text())

    def test_daily_bypass(self):
        with patch.object(transport,'read') as read:
            self.assertFalse(fast.serve(dict(meeting=None),1))
            read.assert_not_called()
