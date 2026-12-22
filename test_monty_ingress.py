import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
from unittest.mock import patch

from monty_operations import command, timestamp
from operations import ingress, issue_delivery, transport


def opened(title, body='', author='Spankman'):
    return dict(number=194, title=title, body=body, created_at='2026-11-24T15:00:00Z',
                user={'login': author}, state='open')


class IngressContracts(unittest.TestCase):
    def test_queue_index_reads_overlap_without_changing_order(self):
        from threading import Barrier

        candidates = [dict(opened('RM6'), number=n) for n in (302, 301)]
        readers = Barrier(2, timeout=5)

        def read(path):
            readers.wait()
            return None

        with patch.object(transport, 'api', return_value=candidates), \
             patch.object(transport, 'read', side_effect=read) as index_read:
            self.assertEqual([number for number, _ in transport.requests()], [302, 301])
        self.assertEqual(index_read.call_count, 2)

    def test_worker_defers_unknown_request_index_after_retries(self):
        from operations import worker

        req = command('RM6', '2026-11-30')
        items = [(342, req), (343, req)]
        unavailable = transport.GitHubError(503)
        with patch.dict('os.environ', GITHUB_RUN_ID='1', OPERATIONS_MODE='queue'), \
             patch.object(worker, 'work_items', return_value=iter(items)), \
             patch.object(worker, 'read', side_effect=[unavailable, unavailable, unavailable, None]) as read, \
             patch.object(transport, 'sleep'), \
             patch.object(issue_delivery, 'enabled', return_value=True), \
             patch.object(issue_delivery, 'find', return_value=None), \
             patch.object(transport, 'recent_scope_index', return_value=None), \
             patch.object(worker, 'operate', return_value={}) as operate:
            worker.main()
        self.assertEqual([call.args[0] for call in read.call_args_list],
                         ['requests/342.json'] * 3 + ['requests/343.json'])
        self.assertEqual([call.args[1] for call in operate.call_args_list], [343])

    def test_worker_defers_unknown_reuse_lookup_and_continues_queue(self):
        from operations import worker

        req = command('RM6', '2026-11-30')
        items = [(342, req), (343, req)]
        for error in (transport.GitHubError(503), subprocess.TimeoutExpired('gh', 10)):
            with self.subTest(error=type(error).__name__), \
                 patch.dict('os.environ', GITHUB_RUN_ID='1', OPERATIONS_MODE='queue'), \
                 patch.object(worker, 'work_items', return_value=iter(items)), \
                 patch.object(worker, 'read', return_value=None), \
                 patch.object(issue_delivery, 'enabled', return_value=True), \
                 patch.object(issue_delivery, 'find', return_value=None), \
                 patch.object(transport, 'recent_scope_index', side_effect=[error, None]), \
                 patch.object(worker, 'operate', return_value={}) as operate:
                worker.main()
            self.assertEqual([call.args[1] for call in operate.call_args_list], [343])

    def test_transient_queue_listing_failure_retries_same_page(self):
        issue = opened('RM6')
        with patch.object(transport, 'api', side_effect=[transport.GitHubError(503), [issue]]) as api, \
             patch.object(transport, 'read', return_value=None), \
             patch.object(transport, 'sleep'):
            self.assertEqual([number for number, _ in transport.requests()], [issue['number']])
        self.assertEqual(api.call_count, 2)
        self.assertEqual(api.call_args_list[0], api.call_args_list[1])

    def test_recent_scope_does_not_treat_failed_read_as_missing(self):
        issue = opened('RM6')
        now = timestamp(issue['created_at'])
        req = transport.parse_request(issue)
        with patch.object(transport, 'api', return_value=[issue]), \
             patch.object(transport, 'read', side_effect=transport.GitHubError(503)) as read, \
             patch.object(transport, 'sleep'):
            with self.assertRaises(transport.GitHubError):
                transport.recent_scope_index(req, 999, now)
        self.assertEqual(read.call_count, 3)

    def test_failed_queue_index_never_becomes_a_duplicate_request(self):
        first=dict(opened('RM6'),number=300)
        second=dict(opened('RM7'),number=301)
        def read(path):
            if path=='requests/300.json':
                raise subprocess.TimeoutExpired('gh',10)
            return None
        with patch.object(transport,'api',return_value=[first,second]), patch.object(transport,'read',side_effect=read) as mocked, patch.object(transport,'sleep'):
            rows=list(transport.requests())
        self.assertEqual([i for i,req in rows],[301])
        self.assertEqual(mocked.call_count,4)

    def test_transient_queue_index_read_recovers_without_new_execution(self):
        row=dict(opened('RM6'),number=300)
        with patch.object(transport,'api',return_value=[row]), patch.object(transport,'read',side_effect=[subprocess.TimeoutExpired('gh',10),{'request_status':'COMPLETED'}]), patch.object(transport,'sleep'):
            self.assertEqual(list(transport.requests()),[])

    def test_incidents_and_plain_requests(self):
        for title, body in [('Monty command: RM6 Tamworth 7', 'RM6 Tamworth 7'),
                            ('RM6 Tamworth 7', '{"date":"2026-11-25","country":"AU"}'),
                            ('Please run Monty for Tamworth Race 7', ''), ('Tamworth R7', None)]:
            with self.subTest(title=title):
                req = transport.parse_request(opened(title, body))
                self.assertEqual((req['command'], req['country'], req['date']),
                                 ('RM6 TAMWORTH 7', 'AU', '2026-11-25'))
        for name in ('RM6', 'RM7', 'RM6PS', 'RM7PS'):
            self.assertEqual(transport.parse_request(opened(name))['command'], name)

    def test_fast_ingress_validation(self):
        for title, body, phases, route in [
            ('Bug report', '', [], ''),
            ('RM8', '', ['ack', 'terminal'], ''),
            ('RM6 Tamworth 7', 'RM7 Tamworth 7', ['ack', 'terminal'], ''),
            ('RM6', '{"country":true}', ['ack', 'terminal'], ''),
            ('RM6 Tamworth 7', None, ['ack'], 'route=true\nlane=single\n'),
            ('RM6', None, ['ack'], 'route=true\nlane=day\n'),
        ]:
            with self.subTest(title=title, body=body), TemporaryDirectory() as tmp:
                event = Path(tmp) / 'event.json'
                event.write_text(json.dumps({'issue': opened(title, body)}))
                output = Path(tmp) / 'output'
                output.touch()
                with patch.dict('os.environ', GITHUB_EVENT_PATH=str(event), GITHUB_OUTPUT=str(output),
                                GITHUB_RUN_ID='1'), patch.object(issue_delivery, 'report', return_value=True) as report:
                    ingress.main()
                self.assertEqual([call.args[1] for call in report.call_args_list], phases)
                self.assertEqual(output.read_text(), route)

    def test_untrusted_author_is_not_routed(self):
        self.assertIsNone(transport.parse_request(opened('RM6 Tamworth 7', author='external')))

    def test_recent_reuse_requires_live_scoring_and_fresh_capture(self):
        # Pin the request time (it defaulted to "now", so the 24 Nov capture became older than the request).
        req = dict(command('RM7 Tamworth 7', '2026-11-24'), requested_at='2026-11-24T02:59:00Z')
        index = dict(request_status='COMPLETED', source_mode='LIVE', provider='PuntersEdge', forecast_path='path',
                     captured_at='2026-11-24T03:00:00Z', models={'V7': {'scored_races': 1}})
        self.assertTrue(transport.reusable(index, req, timestamp('2026-11-24T03:01:00Z')))
        # #837: a new submission after capture must not be served an older live result.
        self.assertFalse(transport.reusable(index, dict(req, requested_at='2026-11-24T03:00:01Z'), timestamp('2026-11-24T03:01:00Z')))
        self.assertFalse(transport.reusable(index, command('RM7 Tamworth 7', '2026-11-24'), timestamp('2026-11-24T03:01:00Z')))
        self.assertFalse(transport.reusable(dict(index,provider='Krok'), req, timestamp('2026-11-24T03:01:00Z')))
        self.assertFalse(transport.reusable(index, req, timestamp('2026-11-24T03:01:31Z')))
        self.assertFalse(transport.reusable(dict(index, models={}), req, timestamp('2026-11-24T03:01:00Z')))
        shared = dict(index, valid_until='2026-11-24T03:05:00Z')   # queued requests share until prices expire
        self.assertTrue(transport.reusable(shared, req, timestamp('2026-11-24T03:04:30Z')))
        self.assertFalse(transport.reusable(shared, req, timestamp('2026-11-24T03:05:01Z')))
        longer = dict(index, valid_until='2026-11-24T03:30:00Z')   # never more than 5 minutes
        self.assertFalse(transport.reusable(longer, req, timestamp('2026-11-24T03:05:01Z')))
