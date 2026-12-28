"""V7-only prospective incremental recent-form experiment (owner 21 Dec).
Historical exchange -> live bookmaker transfer is experimental, not validated.
Never modify frozen probabilities or V6. Missing/incomplete field is neutral.
"""
import math
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

REVISION = 'V7-RECENT-20261221.1'
# New isolated slope minus effective existing frozen V7 slope, same units.
# PE last3_win_rate = (wins+.3)/6, so slope on wins/3 is half.
DAY_DELTA = 0.012368685796047649 - 0.011158821387959544
WIN_DELTA = 0.037273804014560444 - 0.017635943291576296/2

def prior_input(day, runner, row):
    """Only earlier-date completed starts with complete last-three positions.
    Caller matched unique live number+name; compare exact existing V7 inputs.
    """
    if runner.get('scratched') is not False:
        return None
    try:
        d=date.fromisoformat(str(day))
        starts=[(date.fromisoformat(r['date']),r) for r in runner.get('runs',[])
                if r.get('status')=='ran' and isinstance(r.get('date'),str) and r['date']<d.isoformat()]
        starts.sort(key=lambda p:p[0],reverse=True)
        if len(starts)<3 or len({p[0] for p in starts})!=len(starts):
            return None
        top=starts[:3]
        pos=[r.get('position') for _,r in top]
        if any(type(p) is not int or p<1 for p in pos):
            return None
        days=(d-top[0][0]).days
        wins=sum(p==1 for p in pos)
        log_days=math.log1p(min(days,730))
        if days<=0 or not math.isclose(row['days_since_run_log'],log_days,abs_tol=1e-9) or not math.isclose(row['last3_win_rate'],(wins+.3)/6,abs_tol=1e-9):
            return None
        return dict(revision=REVISION,day=d.isoformat(),days_log=log_days,last3_wins=wins)
    except (KeyError,TypeError,ValueError,OverflowError):
        return None

def augment(race,rows,overlay,version,purpose):
    if version!='V7' or not overlay or os.getenv('MONTY_V7_PORTABLE_RECENT','on').lower() in ('off','0','false','disabled'):
        return overlay
    if purpose not in ('top','roughie'):
        return overlay
    form = (race.get('models', {}).get('V7', {}).get('v7_form_ledger') or {}).get('inputs', {})
    if purpose == 'top' and any('prep' in x.get('families', ()) for x in form.values()):
        return overlay  # The race already replaced the days-since native family.
    try:
        numbers=[str(r['number']) for r in rows]
        if (len(numbers)<3 or len(set(numbers))!=len(numbers)
                or len(numbers)!=race['data_completeness']['active_runners']
                or set(numbers)!=set(overlay) or len({r.get('bookmaker') for r in rows})!=1
                or not all(r.get('bookmaker') for r in rows)):
            return overlay
        if not (race.get('models',{}).get('V7',{}).get('market_integrity') or race.get('market_integrity') or {}).get('complete_price_vector'):
            return overlay
        local_day=datetime.fromisoformat(race['scheduled_start'].replace('Z','+00:00')).astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat()
        inputs=[race['pi_runner_inputs'][n]['portable_recent'] for n in numbers]
        if any(x.get('revision')!=REVISION or x.get('day')!=local_day or type(x.get('last3_wins')) is not int
               or not 0<=x['last3_wins']<=3 or type(x.get('days_log')) not in (int,float)
               or not math.isfinite(x['days_log']) or not math.log(2)<=x['days_log']<=math.log(731) for x in inputs):
            return overlay
        name,weight=('v7_days_since_delta',DAY_DELTA) if purpose=='top' else ('v7_last3_wins_delta',WIN_DELTA)
        vals=[x['days_log'] if purpose=='top' else x['last3_wins']/3 for x in inputs]
        scores=[math.log(overlay[n]['pi_probability'])+weight*v for n,v in zip(numbers,vals)]
        peak=max(scores)
        exp=[math.exp(s-peak) for s in scores]; total=sum(exp)
        return {n:dict(pi_probability=e/total,signals=list(overlay[n]['signals'])+[
            dict(signal=name,enabled=True,weight=weight,contribution=weight*v,
                 evidence=REVISION+'; experimental matched prior form, exchange-to-bookmaker transfer unvalidated')])
                for n,e,v in zip(numbers,exp,vals)}
    except (KeyError,TypeError,ValueError,OverflowError,AttributeError):
        return overlay
