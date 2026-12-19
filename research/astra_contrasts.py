"""No archive access. Only frozen features and hypothetical prices."""
from math import exp, log, isfinite
from research.astra_indices import benchmarks


def form_arms(level, change, bsp):
    if (len(bsp)<2 or level.keys()!=change.keys() or level.keys()!=bsp.keys()
            or any(not isfinite(v) or v<=1 for v in bsp.values())):
        raise ValueError('common field')
    def probs(x, market):
        raw = {h:exp(x[h])/(bsp[h] if market else 1) for h in bsp}
        total = sum(raw.values())
        return {h:v/total for h,v in raw.items()}
    arms = {'market':probs(dict.fromkeys(bsp,0),True)}
    for name, scale in [('level',0),('latest',.5),('momentum',1)]:
        x = {h:level[h]+scale*change[h] for h in bsp}
        arms[name] = probs(x,False)
        arms['market_'+name] = probs(x,True)
    return arms


def rank_arms(frozen,bsp):
    level, change, leader, gap = frozen
    arms = form_arms(level,change,bsp)
    arms['separation'] = benchmarks(frozen,bsp)['separation']
    arms['leader_only'] = benchmarks((level,change,leader,10 if leader else 0),bsp)['separation']
    return arms


def place_arms(values,bsp,mode):
    n = {'B2':1,'B4':2}[mode]
    if any(len(v)!=2*n or not all(isfinite(x) and -1<x<1 for x in v) for v in values.values()):
        raise ValueError('place history')
    level = {h:sum(v)/(2*n) for h,v in values.items()}
    change = {h:(sum(v[n:])-sum(v[:n]))/n for h,v in values.items()}
    arms = form_arms(level,change,bsp)
    return arms if n==2 else {k:arms[k] for k in ('market_level','market_momentum')}


def controls(f, frozen, market):
    _,_,leader,gap = frozen
    if leader is None:
        return None
    active = [a for a in f['roster'] if a['scratched'] is False]
    if len(active)!=len(market) or {a['id'] for a in active} != set(market):
        raise ValueError('roster')
    starts = [a.get('lifetime') for a in active]
    observed = all(type(x) is int and x>=4 for x in starts)
    out = {k:f.get(k) if f.get(k) is not None else 'unknown' for k in ('class','grade','tier','going')}
    out.update(gap=gap/100,leader_probability=market[leader],field_size=len(active),
               concentration=1+sum(x*log(x) for x in market.values())/log(len(active)),
               light_fraction=sum(x<=5 for x in starts)/len(active) if observed else 0,
               light_unknown=int(not observed),
               distance_band=f['distance']//200 if f.get('distance') else 'unknown')
    return out
