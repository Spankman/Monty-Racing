"""Local #836 replay. No hosted queue, provider, inference or GitHub writes."""
from pathlib import Path
from statistics import median
from time import perf_counter_ns
import json
import os
import subprocess
import sys
from unittest.mock import patch

from operations import issue_delivery as delivery, retained_single as fast, transport
from operations.client import retrieve
from test_retained_single import Retained


def run():
    case = Retained('test_same_png_and_body')
    case.setUp()
    try:
        i, req, now = case.i, case.req, case.now
        case.data['requests/836.json'] = json.dumps(i).encode()
        row = dict(number=836, title='RM6 Randwick 1', user=dict(login='Spankman'),
                   created_at=i['request']['requested_at'], body='')
        def previous():
            source = transport.recent_scope_index(req, 999, now)
            assert source == i and retrieve(source, req=req, now=now)['freshness'] == 'FRESH'
            return delivery.archived_result(req, source)

        def retained():
            source = transport.read(fast.key(req))
            forecast, receipt, _ = fast.checked(source, req, now)
            return delivery.result_body(req, forecast, receipt, source)

        def measure(label, fn, n):
            samples = []
            for _ in range(n):
                start = perf_counter_ns()
                fn()
                samples.append((perf_counter_ns()-start)/1e6)
            print(label, n, 'p50/p95 ms', round(median(samples),3),
                  round(sorted(samples)[(95*n+99)//100-1],3))

        if '--once' in sys.argv:
            assert 'combined-assessments.png' in retained()
            return
        with patch.object(transport, 'api', new=lambda *args, **kw: [row]):
            assert previous() == retained()
            measure('old lookup to body',previous,1000)
            measure('new lookup to body',retained,1000)
        with patch.object(transport, 'request_for_issue',new=lambda n:req), \
             patch.object(delivery,'find',new=lambda *a:None), \
             patch.object(transport,'write_index',new=lambda *a,**kw:None), \
             patch.object(delivery,'report',new=lambda n,k,b:'combined-assessments.png' in b()):
            def answer():
                assert fast.serve(req,999)
            measure('warm stubbed handler',answer,1000)
        measure('fresh Python plus fixture and lookup',
                lambda:subprocess.run([sys.executable,__file__,'--once'],check=True),30)
    finally:
        case.doCleanups()


if __name__ == '__main__':
    if not os.getenv('MONTY_836_ROOT') or not __debug__:
        raise SystemExit('Use normal Python with MONTY_836_ROOT set to a retained results checkout')
    run()
