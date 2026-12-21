"""Compare prior checkpoint tolerance without presuming 150m equals 250m.
All target labels remain verified source-complete early rank permutations;
never read final sections. Prior data strictly earlier dates, fitted weights
learned anew on earlier observations for each candidate.
"""
from functools import partial
from research.pace_position_calibrated import evaluate


def nearby_history(prior,checkpoint,tolerance=100):
    vals=[y for _,d,y in prior if abs(d-checkpoint)<=tolerance][-4:]
    if not vals:
        return .5,0
    weights=range(1,len(vals)+1)
    return sum(w*v for w,v in zip(weights,vals))/sum(weights),len(vals)


def compare(fields,evaluation_start=None):
    # Two fixed sensitivities, not an independent holdout. No inference of ranks
    # across checkpoints; the target is always the actual complete field.
    return {f'within_{tol}m':evaluate(fields,evaluation_start,history_fn=partial(nearby_history,tolerance=tol))
            for tol in (100,200)}
