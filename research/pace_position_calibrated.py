"""Chronological full-field early-position model; no finishing outcomes.

Fit convex weights on prior-day telemetry only, with separate reliability
strata. Missing history uses a fitted barrier/uniform fallback, explicitly
reported. A source-complete telemetry field is NOT an independently verified
roster. Counts/MAE/leader and concordance are descriptive research, not ROI.
"""
from collections import Counter, defaultdict
from itertools import combinations

GRID = tuple((b/4,h/4) for b in range(5) for h in range(5-b))
MIN_FIT = 30  # minimum prior runner observations per stratum before fitting
STRATA = ('no_history','one_prior','two_plus')


def history_value(prior, checkpoint):
    # Use the same early distance where possible; no target-race information.
    vals = [y for _,d,y in prior if d==checkpoint][-4:]
    if not vals:
        return .5,0
    w = list(range(1,len(vals)+1))
    return sum(a*b for a,b in zip(w,vals))/sum(w),len(vals)


def forecast(bar, hist, weights):
    b,h=weights
    return (1-b-h)*.5+b*bar+h*hist


def best_weights(loss,n,mode):
    if n<MIN_FIT:
        return (0.,0.)
    allowed=[w for w in GRID if mode!='no_history' or w[1]==0]
    # Conservative tie break toward uniform then fewer fitted terms.
    return min(allowed,key=lambda w:(loss[w]/n,sum(w),w[1]))


def evaluate(fields,evaluation_start=None,history_fn=history_value):
    history=defaultdict(list)
    training_loss={s:Counter() for s in STRATA}
    training_n=Counter()
    counts=Counter()
    errors=defaultdict(Counter)
    days=defaultdict(set)
    for day,group in sorted(fields.items()):
        chosen={s:best_weights(training_loss[s],training_n[s],s) for s in STRATA}
        update=[]
        present=Counter(h for _,_,rows in group for h,_,_ in rows)
        eval_day=evaluation_start is None or day>=evaluation_start
        for race,dist,rows in group:
            if any(present[h]!=1 for h,_,_ in rows):
                if eval_day:
                    counts['duplicate_day_fields_skipped']+=1
                continue
            field=[]
            for h,y,bar in rows:
                hist,prior_n=history_fn(history[h],dist)
                mode=STRATA[min(prior_n,2)]
                p=forecast(bar,hist,chosen[mode])
                field.append((p,bar,hist,y,mode))
                if eval_day:
                    counts[mode+'_runners']+=1
                    days[mode].add(day)
                    for scope in ('all',mode):
                        counts[scope+'_n']+=1
                        for name,val in [('fitted',p),('uniform',.5),('barrier',bar),('history_or_uniform',hist)]:
                            errors[scope][name]+=abs(val-y)
                update.append((h,dist,y,bar,hist,mode))
            if not eval_day:
                continue
            counts['forecast_fields']+=1
            days['forecast_fields'].add(day)
            if all(x[4]!='no_history' for x in field):
                counts['all_runners_prior_fields']+=1
            if all(x[4]=='two_plus' for x in field):
                counts['all_runners_two_prior_fields']+=1
            for a,b in combinations(field,2):
                counts['pairs']+=1
                for i,name in [(0,'fitted'),(1,'barrier'),(2,'history_or_uniform')]:
                    v=(a[i]-b[i])*(a[3]-b[3])
                    counts['concordant_'+name]+=1 if v>0 else .5 if v==0 else 0
            for i,name in [(0,'fitted'),(1,'barrier'),(2,'history_or_uniform')]:
                tied=[r for r in field if abs(r[i]-min(x[i] for x in field))<1e-12]
                counts['leader_'+name]+=sum(x[3]==0 for x in tied)/len(tied)
        # Freeze coefficients and history for the whole date; update only after it.
        for h,d,y,bar,hist,mode in update:
            for w in GRID:
                training_loss[mode][w]+=abs(forecast(bar,hist,w)-y)
            training_n[mode]+=1
            history[h].append((day,d,y))
    out=dict(counts)
    out.update({k+'_dates':len(v) for k,v in days.items()})
    out['mae']={scope:{name:round(total/counts[scope+'_n'],6) for name,total in vals.items()}
                for scope,vals in errors.items() if counts[scope+'_n']}
    out['terminal_fit']={s:dict(prior_n=training_n[s],barrier_weight=best_weights(training_loss[s],training_n[s],s)[0],
                                history_weight=best_weights(training_loss[s],training_n[s],s)[1]) for s in STRATA}
    return out
