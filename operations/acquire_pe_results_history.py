"""Owner-approved one-off: PuntersEdge results history with exotic dividends.

Approval: chat 4 Dec 2026 ("yes, go ahead") for about 600 credits. Fetches
/v1/racing/results (2 credits per call, up to 50 races) one day at a time,
newest first, with an offset page only when a day returns a full page.
Stops at the credit budget. Raw responses are licensed data: gzip into the
private archive branch `pe-results-history` only, with a manifest and a
state file recording where it stopped.
"""
import argparse
import gzip
import hashlib
import json
import os
import time
from datetime import date, timedelta

from operations.acquire_betfair_monthly import commit_branch
import operations.acquire_betfair_monthly as abm

BRANCH = 'pe-results-history'


def run(start, earliest, budget, client, save, state, pause=1.5):
    day = date.fromisoformat(state.get('next_day') or start)
    files, credits, days = {}, 0, []
    while day >= date.fromisoformat(earliest) and credits + 2 <= budget:
        races, page, failed = [], 0, None
        while credits + 2 <= budget:
            time.sleep(pause)  # stay well under the 60 requests/minute limit
            try:
                batch = client.get('/v1/racing/results', dict(date=day.isoformat(), categories='horse', country='AU',
                                                              limit=50, offset=50 * page))
            except Exception as error:  # rate limit or outage: keep what we have and stop
                failed = type(error).__name__ + ': ' + str(error)[:80]
                break
            credits += 2
            batch = batch if isinstance(batch, list) else []
            new = [r for r in batch if r not in races]
            races += new
            if len(batch) < 50 or not new or page >= 3:
                break
            page += 1
        if failed:
            state['stopped'] = failed
            break
        raw = json.dumps(races, separators=(',', ':')).encode()
        files[f'pe-results/{day.isoformat()}.json.gz'] = gzip.compress(raw, mtime=0)
        days.append(dict(day=day.isoformat(), races=len(races), sha256=hashlib.sha256(raw).hexdigest()))
        day -= timedelta(days=1)
    state.update(next_day=day.isoformat(), credits_used=state.get('credits_used', 0) + credits)
    files['pe-results/state.json'] = json.dumps(state, indent=1).encode()
    files[f'pe-results/manifest-{days[0]["day"] if days else "none"}.json'] = json.dumps(days, indent=1).encode()
    save(files)
    return dict(days=len(days), credits=credits, races=sum(d['races'] for d in days), next_day=state['next_day'])


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', default=(date.today() - timedelta(days=1)).isoformat())
    parser.add_argument('--earliest', default='2026-06-01')
    parser.add_argument('--budget', type=int, default=600)
    args = parser.parse_args(argv)
    from puntersedge_adapter import Client
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    abm.BRANCH = BRANCH
    state = {}  # one-off: newest day backwards until the approved budget is spent
    out = run(args.start, args.earliest, args.budget, Client(budget=args.budget + 10), lambda f: commit_branch(
        f, 'PuntersEdge results history (dividends) [skip ci]', token), state)
    print(json.dumps(out))


if __name__ == '__main__':
    main()
