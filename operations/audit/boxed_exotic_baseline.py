"""Research-only Harville baseline for boxed quinellas and trifectas."""
from itertools import permutations
from math import fsum, isfinite, prod


def boxed_probability(win_weights, runners):
    """Return (hit probability, paid lines) for two or three distinct runners.

    Input weights must cover the complete field. A two-runner quinella has
    one paid unordered line. A three-runner boxed trifecta has six paid lines.
    This baseline assumes sequential draws without replacement, with the
    remaining win weights renormalized after each position.
    """
    runners = tuple(runners)
    if len(runners) not in (2, 3) or len(set(runners)) != len(runners):
        raise ValueError("Expected two or three distinct runners")
    if any(runner not in win_weights for runner in runners):
        raise ValueError("Boxed runner is absent from the field")
    if any(not isfinite(weight) or weight <= 0 for weight in win_weights.values()):
        raise ValueError("Every field runner must have a positive finite weight")

    # Scale first so summing finite inputs cannot overflow.
    scale = max(win_weights.values())
    weights = {runner: weight / scale for runner, weight in win_weights.items()}
    if any(weight == 0 for weight in weights.values()):
        raise ValueError("Field weight range cannot be represented")

    def order_probability(order):
        remaining = weights.copy()
        factors = []
        for runner in order:
            total = fsum(remaining.values())
            factors.append(remaining.pop(runner) / total)
        return prod(factors)

    probability = fsum(order_probability(order) for order in permutations(runners))
    return min(1.0, probability), 1 if len(runners) == 2 else 6
