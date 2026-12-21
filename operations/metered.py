"""Guard rails for metered PuntersEdge research collectors (no production use).

After the duplicate dividend collector (4 Dec 2026, ~200-250 credits wasted):
  * one registry of metered research collectors: each dataset has exactly one
    collector and one private branch (a test enforces this, so a second
    collector for the same data cannot be added unnoticed);
  * every metered research workflow shares the GitHub concurrency group
    METERED_GROUP, so two metered jobs never run at the same time;
  * collectors print a pre-execution estimate and their budget before the
    first paid call, skip data already stored, and finish by printing the
    credits actually spent (provider X-Credits-Cost headers).
"""
import json

METERED_GROUP = 'monty-metered-research'

# dataset -> (collector module, workflow file, private branch, credits per call)
COLLECTORS = {
    'puntersedge results + exotic dividends': ('operations.acquire_pe_results', 'monty-pe-results-research.yml',
                                               'pe-results-research', 2),
    'puntersedge next-to-go price tape': ('operations.price_tape', 'monty-price-tape.yml', 'price-tape', 2),
    # Registered 17 Dec 2026 (repo audit): runs only on a Plus+ plan, 3 credits per delivered horse, hard stop at the
    # operations reserve (operations/pe_backfill.py).
    'puntersedge horse form backfill': ('operations.pe_backfill', 'monty-pe-backfill.yml', 'pe-backfill', 3),
}

# Workflows that keep their OWN lock instead of METERED_GROUP (owner 17 Dec 2026: no change to how they run).
# Each still has its own credit guard; a shared lock would make one wait behind the other.
OWN_LOCK = {
    'monty-price-tape.yml': 'near-jump price timing must not queue behind a multi-hour backfill',
    'monty-pe-backfill.yml': 'collect loop runs up to 5.5 h; guarded by the Plus+ check and the credit reserve',
}


def estimate(dataset, calls, budget):
    """Print and return the pre-execution estimate; refuse if it already exceeds the budget."""
    per_call = COLLECTORS[dataset][3]
    planned = calls * per_call
    print(json.dumps(dict(stage='estimate', dataset=dataset, planned_calls=calls, credits_per_call=per_call,
                          estimated_credits=planned, budget=budget, will_stop_at_budget=True)))
    return min(planned, budget)


def spent(client, dataset):
    """Print credits actually spent from the provider's own per-call cost headers."""
    from operations.data_acquisition import usage_summary
    summary = usage_summary(getattr(client, 'usage', []))
    print(json.dumps(dict(stage='credits_spent', dataset=dataset, reserved=client.reserved, **summary)))
    import os
    if os.getenv('MONTY_PRIVATE_RESULTS_TOKEN') and summary['attempts']:
        from operations import credit_ledger
        amounts = dict.fromkeys(credit_ledger.CATEGORIES, 0)
        amounts['research'] = summary['measured_credits']
        amounts['unmeasured'] = summary['unknown_cost_attempts'] * COLLECTORS[dataset][3]
        # Astra audit #12: each spend gets its own ledger id (repeat calls in one workflow run were de-duplicated away).
        import time as _time
        credit_ledger.record(dict(run=f"{dataset}:{os.getenv('GITHUB_RUN_ID', 'local')}:{_time.time_ns()}", command='research',
                                  amounts=amounts))
    return summary


def spent_today(dataset, *, sink=None, now=None):
    """Astra audit #12: credits this dataset has already recorded today (Brisbane day), from the private ledger."""
    from datetime import datetime, timezone
    from operations.credit_ledger import BRISBANE
    now = now or datetime.now(timezone.utc)
    if sink is None:
        from operations.private_delivery import Sink
        sink = Sink()
    raw = sink.read(f"credits/{now.astimezone(BRISBANE):%Y-%m}.json")
    ledger = json.loads(raw) if raw else {}
    day = now.astimezone(BRISBANE).date().isoformat()
    return sum(sum((e.get('amounts') or {}).values()) for e in ledger.get('entries', [])
               if e.get('day') == day and str(e.get('run', '')).startswith(dataset + ':'))
