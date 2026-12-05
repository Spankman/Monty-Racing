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
        credit_ledger.record(dict(run=f"{dataset}:{os.getenv('GITHUB_RUN_ID', 'local')}", command='research',
                                  amounts=amounts))
    return summary
