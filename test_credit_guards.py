"""Astra audit 18 Dec, credit guards (owner 21 Dec Y): #1 #2 #3 #4 #5 #12."""
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from operations import acquire_pe_results, metered, pe_form_enrichment as pf, recovery_planner as rp


def test_results_archive_listing_fails_closed():
    with patch('subprocess.run', return_value=SimpleNamespace(returncode=1, stdout='', stderr='HTTP 403')):
        with pytest.raises(RuntimeError):
            acquire_pe_results.stored_days('t')
    with patch('subprocess.run', return_value=SimpleNamespace(returncode=1, stdout='', stderr='gh: Not Found (HTTP 404)')):
        assert acquire_pe_results.stored_days('t') == set()


def test_form_requests_respect_the_500_reserve_after_the_board():
    assert pf.reserve_cap(15, dict(credits_remaining=510), dict(total_credits=7)) == 1
    assert pf.reserve_cap(15, dict(credits_remaining=505), dict(total_credits=7)) == 0
    assert pf.reserve_cap(15, None, dict(total_credits=7)) == 15


def test_one_failed_form_request_keeps_the_paid_ones():
    class Client:
        def __init__(self, budget):
            self.usage = []
        def get(self, path, params, command):
            if params['race_id'] == 'bad':
                raise RuntimeError('boom')
            return dict(race=params['race_id'])
    with patch('puntersedge_adapter.Client', Client):
        assert pf._fetch(['a', 'bad', 'b'], 3) == {'a': dict(race='a'), 'b': dict(race='b')}


def test_single_race_requests_share_the_automatic_budget_with_the_rmr():
    now = datetime(2026, 12, 21, 3, 0, tzinfo=timezone.utc)
    start = (now + timedelta(minutes=10)).isoformat()
    register = dict(races=[dict(meeting='M', race='1', status='stale_prices', scheduled_start=start)])
    budget = json.loads(open('operations/credit_budget.json').read())
    with patch.object(rp, 'recovery_entries', return_value=register['races']):
        free = rp.race_plan(register, now, [], [], budget, {}, decision=dict(run=False, automatic_credits_today=0))
        full = rp.race_plan(register, now, [], [], budget, {},
                            decision=dict(run=True, estimated_credits=7, automatic_credits_today=593))
    assert free == ['RM6 M 1'] and full == []


def test_price_tape_daily_spend_reads_ledger_by_brisbane_day():
    now = datetime(2026, 12, 21, 3, 0, tzinfo=timezone.utc)
    entries = [dict(day='2026-12-21', run='puntersedge next-to-go price tape:1:5', amounts=dict(research=30)),
               dict(day='2026-12-21', run='puntersedge next-to-go price tape:2:6', amounts=dict(research=16)),
               dict(day='2026-12-20', run='puntersedge next-to-go price tape:0:1', amounts=dict(research=48)),
               dict(day='2026-12-21', run='other:1', amounts=dict(research=99))]
    sink = SimpleNamespace(read=lambda path: json.dumps(dict(entries=entries)).encode())
    assert metered.spent_today('puntersedge next-to-go price tape', sink=sink, now=now) == 46


def test_backfill_continuation_keeps_the_authorised_cap():
    text = open('.github/workflows/monty-pe-backfill.yml').read()
    assert "max_horses=${{ inputs.max_horses || '0' }}" in text and "cap_reached" in text
