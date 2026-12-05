"""Live racing requests take priority over background research (owner directive).

Background PuntersEdge collectors (MONTY_BACKGROUND=research) call wait_for_live() before each
provider request. While a live Monty request (an issue request or a dispatched RM/RMR run) is queued
or running, the collector pauses, so it never competes for the provider's rate limit at the moment a
punter is waiting. It pauses at most MAX_WAIT seconds in total per call, then carries on. Checks are
cached for CHECK_EVERY seconds so the GitHub API is not hammered. Any API problem means "no pause".
"""
import json
import os
import time
import urllib.request

CHECK_EVERY = 20
POLL = 15
MAX_WAIT = 600
LIVE_EVENTS = {'issues', 'workflow_dispatch'}
_last = {'at': 0.0, 'busy': False}


def live_busy(fetch=None):
    now = time.monotonic()
    if now - _last['at'] < CHECK_EVERY:
        return _last['busy']
    busy = False
    try:
        repo = os.environ.get('GITHUB_REPOSITORY', 'Spankman/Monty-Racing')
        token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
        for status in ('in_progress', 'queued'):
            url = f'https://api.github.com/repos/{repo}/actions/workflows/monty-operations.yml/runs?status={status}&per_page=20'
            if fetch:
                runs = fetch(url)
            else:
                req = urllib.request.Request(url, headers={'Accept': 'application/vnd.github+json',
                                                           **({'Authorization': f'Bearer {token}'} if token else {})})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    runs = json.loads(resp.read()).get('workflow_runs', [])
            if any(r.get('event') in LIVE_EVENTS for r in runs):
                busy = True
                break
    except Exception:
        busy = False
    _last.update(at=now, busy=busy)
    return busy


def wait_for_live(fetch=None, sleep=time.sleep):
    """Pause a background collector while a live request is in flight. Returns seconds waited."""
    if os.environ.get('MONTY_BACKGROUND') != 'research':
        return 0
    waited = 0
    while waited < MAX_WAIT and live_busy(fetch):
        if waited == 0:
            print(json.dumps(dict(stage='yield_to_live_request')), flush=True)
        sleep(POLL)
        waited += POLL
        _last['at'] = 0.0
    return waited
