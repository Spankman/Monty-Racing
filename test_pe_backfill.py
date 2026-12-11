"""PuntersEdge Plus backfill tooling: plan gate, credit stop, dedupe, resume, cancel, probe (no network)."""
import gzip
import io
import json
import unittest
from urllib.error import HTTPError

from operations import pe_backfill as pb


class Fake:
    """Scripted provider: plan/credits, jobs that deliver rows page by page."""
    def __init__(self, plan='plus', remaining=100_000, rows=3):
        self.plan, self.remaining, self.rows, self.calls, self.jobs = plan, remaining, rows, [], {}

    def __call__(self, req, timeout):
        method, url = req.get_method(), req.full_url
        path = url.split('api.puntersedge.online')[1].split('?')[0]
        self.calls.append((method, path))
        if path == '/v1/usage':
            body = dict(plan=self.plan, credits_remaining=self.remaining)
        elif method == 'POST':
            n = len(json.loads(req.data)['horses'])
            job = f'j{len(self.jobs) + 1}'
            self.jobs[job] = [dict(input=f'h{i}', available=True, form=dict(runs=[
                dict(date='2020-03-01', track='X', position=1, barrier=4, weight_kg=57),
                dict(date='2025-05-01', track='Y', position=3)])) for i in range(min(n, self.rows))]
            body = dict(job_id=job, queued=n)
        elif method == 'DELETE':
            body = dict(cancelled=True)
        elif path.endswith('/results'):
            off = int(url.split('offset=')[1].split('&')[0])
            job = path.split('/')[-2]
            body = dict(rows=self.jobs[job][off:off + pb.PAGE])
            self.remaining -= 3 * len(body['rows'])
        else:
            body = dict(status='done')
        return io.BytesIO(json.dumps(body).encode())


class Opener:
    def __init__(self, fake):
        self.fake = fake

    def __call__(self, req, timeout):
        class R(io.BytesIO):
            def __enter__(s): return s
            def __exit__(s, *a): return False
        return R(self.fake(req, timeout).getvalue())


def client(fake):
    return pb.Backfill(key='k', opener=Opener(fake), sleeper=lambda s: None)


class Backfill(unittest.TestCase):
    def test_hobby_key_submits_nothing(self):
        fake = Fake(plan='hobby')
        with self.assertRaises(pb.Stop):
            pb.submit(client(fake), pb.new_state(), ['A', 'B'], 20)
        self.assertNotIn('POST', [m for m, _ in fake.calls])

    def test_reserve_stop_before_submit(self):
        fake = Fake(remaining=pb.RESERVE + 10)
        with self.assertRaises(pb.Stop):
            pb.submit(client(fake), pb.new_state(), [f'H{i}' for i in range(20)], 20)

    def test_probe_cap_dedupe_collect_and_resume(self):
        fake, state, stored = Fake(), pb.new_state(), []
        c = client(fake)
        pb.submit(c, state, ['Alpha', 'alpha', 'Beta'] + [f'H{i}' for i in range(40)], 20)
        self.assertEqual(len(state['submitted']), 20)                     # cap; 'alpha' deduped
        pb.submit(c, state, ['Alpha'], 40)
        self.assertEqual(len(state['submitted']), 20)                     # 'Alpha' already submitted: not resent
        pb.collect(c, state, lambda job, off, rows: stored.append((job, off, len(rows))))
        self.assertEqual(state['delivered'], 3)          # one job; fake delivers 3 rows
        self.assertEqual(state['credits_charged'], 9)
        before = len(stored)
        pb.collect(c, state, lambda *a: stored.append(a))                 # resume: nothing re-read or re-stored
        self.assertEqual(len(stored), before)
        self.assertTrue(all(j['done'] for j in state['jobs'].values()))

    def test_todays_runners_from_forecasts(self):
        class S:
            def api(self, path, optional=False):
                return [dict(name='r1')]

            def read(self, path):
                return json.dumps(dict(races=[dict(models=dict(V6=dict(ranked_runners=[dict(horse='Alpha'), dict(horse='Beta')])))])).encode()
        self.assertEqual(pb.todays_runners(S(), '2026-12-09'), ['Alpha', 'Beta'])

    def test_checkpoint_after_each_batch_and_timeout_retry(self):
        fake, state, saves = Fake(), pb.new_state(), []
        pb.submit(client(fake), state, [f'H{i}' for i in range(250)], 250, save=lambda s: saves.append(len(s['submitted'])))
        self.assertEqual(saves[:2], [25, 50]); self.assertEqual(saves[-1], 250)
        calls = []

        def slow(req, timeout):
            calls.append(timeout)
            raise TimeoutError('read timed out')
        with self.assertRaises(pb.Stop):
            pb.Backfill(key='k', opener=slow, sleeper=lambda s: None).call('POST', pb.SUBMIT, body=dict(horses=['A']))
        self.assertEqual(calls, [180] * 5)

    def test_stop_cancels_open_jobs(self):
        fake, state = Fake(), pb.new_state()
        c = client(fake)
        pb.submit(c, state, ['A', 'B'], 20)
        pb.stop_all(c, state, 'test')
        self.assertIn(('DELETE', '/v1/racing/horses/backfill/j1'), fake.calls)
        self.assertEqual(state['stopped'], 'test')

    def test_only_backfill_and_usage_routes(self):
        with self.assertRaises(pb.Stop):
            client(Fake()).call('POST', '/v1/account/plan', body={})
        with self.assertRaises(pb.Stop):
            client(Fake()).call('GET', '/v1/racing/next-to-go')

    def test_402_and_403_stop(self):
        def boom(code):
            def opener(req, timeout):
                raise HTTPError(req.full_url, code, 'x', {}, None)
            return pb.Backfill(key='k', opener=opener, sleeper=lambda s: None)
        for code in (402, 403):
            with self.assertRaises(pb.Stop):
                boom(code).call('GET', '/v1/usage')

    def test_probe_report_depth(self):
        rows = Fake().jobs or [dict(available=True, form=dict(runs=[dict(date='2020-03-01', barrier=1), dict(date='2025-01-02')]))]
        rep = pb.probe_report(rows)
        self.assertTrue(rep['meets_2020_23'])
        self.assertEqual(rep['runs_before_2021'], 1)
        self.assertIn('barrier', rep['fields'])

    def test_horse_names_most_recent_first(self):
        from datetime import date
        o = lambda d: date.fromisoformat(d).toordinal()
        raw = gzip.compress(('horse,ordinal,track,band,y,mp\n'
                             f'old,{o("2021-01-01")},a,1,0,0.1\nmid,{o("2024-05-01")},a,1,0,0.1\nnew,{o("2026-11-30")},a,1,1,0.2\n').encode())
        self.assertEqual(pb.horse_names(raw), ['new', 'mid'])


class JobCompletion(unittest.TestCase):
    """11 Dec: jobs were never marked done, so every collect pass re-polled all 818."""

    class Client:
        def __init__(self, rows): self.rows, self.calls = rows, []
        def usage(self): return dict(plan='plus', remaining=50000)
        def call(self, method, path, params=None, body=None):
            self.calls.append(path)
            if path.endswith('/results'):
                return dict(rows=self.rows[params['offset']:params['offset'] + 100])
            return dict(status='running')

    def state(self, submitted, not_found=(), hours=0):
        from datetime import datetime, timedelta, timezone
        at = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        return dict(pb.new_state(), jobs={'j': dict(offset=0, submitted=submitted, not_found=list(not_found), done=False, submitted_at=at)})

    def test_done_when_all_delivered_or_not_found(self):
        s = self.state(3, not_found=['x'])
        pb.collect(self.Client([dict(available=True)] * 2), s, lambda *a: None)
        self.assertTrue(s['jobs']['j']['done'])
        calls = []
        pb.collect(self.Client([]), s, lambda *a: calls.append(a))
        self.assertEqual(calls, [])                                  # closed jobs are not polled again

    def test_short_job_stays_open_then_closes_after_stale_hours(self):
        s = self.state(3)
        pb.collect(self.Client([dict(available=True)]), s, lambda *a: None)
        self.assertFalse(s['jobs']['j']['done'])
        s['jobs']['j']['submitted_at'] = self.state(3, hours=13)['jobs']['j']['submitted_at']
        pb.collect(self.Client([dict(available=True)]), s, lambda *a: None)
        self.assertEqual((s['jobs']['j']['done'], s['jobs']['j']['short']), (True, 2))

    def test_time_budget_raises_cleanly(self):
        import time
        pb.DEADLINE[0] = time.monotonic() - 1
        try:
            with self.assertRaises(pb.TimeUp):
                pb.guard(self.Client([]), 0)
        finally:
            pb.DEADLINE[0] = None


class RejectedBatch(unittest.TestCase):
    """11 Dec: one batch drew HTTP 422 on every run and stopped the backfill."""
    def test_refused_name_is_isolated_and_the_rest_submitted(self):
        posted = []

        class Client:
            def usage(self): return dict(plan='plus', remaining=90000)
            def call(self, method, path, params=None, body=None):
                if 'Bad Name!' in body['horses']:
                    raise pb.Rejected('PuntersEdge HTTP 422: invalid horse name')
                posted.append(list(body['horses']))
                return dict(job_id=f'j{len(posted)}')
        s = pb.new_state()
        pb.submit(Client(), s, ['Alpha', 'Bravo', 'Bad Name!', 'Delta'], 100)
        self.assertEqual(sorted(sum(posted, [])), ['Alpha', 'Bravo', 'Delta'])
        self.assertEqual([r['horse'] for r in s['rejected']], [pb.fold('Bad Name!')])
        self.assertIn('invalid horse name', s['rejected'][0]['reason'])
        posted.clear()
        pb.submit(Client(), s, ['Alpha', 'Bravo', 'Bad Name!', 'Delta'], 100)
        self.assertEqual(posted, [])                                   # never resent


if __name__ == '__main__':
    unittest.main()
