"""Research-only V7 form residual scoring contract.
Accepts the exact outcome-free, verified prospective input schema, not V6 surrogate features.
No network, provider calls, model mutation or betting approval.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from research import form_blend_fit as f

PARAMS=Path(__file__).with_name("V7_FORM_MATRIX_FITTED_20261221.json")
REQUIRED=set(["market_prob","h_starts","horse_missing","prep_run","days_since","l3_n","l3_wins",
              "l3_places","l3_margin_mean","weight_rel"]+[x for pair in f.RATES.values() for x in pair])
ALLOWED=REQUIRED|{"runner_id"}

def score_verified_field(rows, params=None):
    """Rows from independently verified complete pre-off field; no target labels admitted.
    Upstream caller MUST attest exact historical semantics and identity before calling.
    Missing required fields or nonfinite probabilities block, not substitute.
    """
    params=params or json.loads(PARAMS.read_text())
    if len(rows)<3 or any(set(r)!=ALLOWED for r in rows):
        raise ValueError("EXACT_PROSPECTIVE_INPUT_CONTRACT_REQUIRED")
    ids=[r["runner_id"] for r in rows]
    if any(not isinstance(i,str) or not i.strip() for i in ids) or len(set(ids))!=len(ids):
        raise ValueError("RUNNER_IDENTITY")
    d=pd.DataFrame(rows)
    market=d.market_prob.to_numpy(float)
    if not np.isfinite(market).all() or (market<=0).any() or abs(market.sum()-1)>1e-5:
        raise ValueError("COMPLETE_MARKET_REQUIRED")
    for k in ("weight_rel","j_rides","j_wins"):
        if not np.isfinite(d[k].to_numpy(float)).all():
            raise ValueError("REQUIRED_FITTED_FIELD_MISSING")
    X,_=f.design(d,params["priors"],params["scale"])
    g=np.zeros(len(d),int)
    base=np.log(market)*params["market_temperature"]
    residuals={}
    for group,coeff in params["group_coefficients"].items():
        residuals[group]=sum(X[:,f.FEATURES.index(k)]*v for k,v in coeff.items())
    out={}
    for name,weights in params["candidate_multipliers"].items():
        p,_=f.softmax(base+sum(residuals[k]*v for k,v in weights.items()),g)
        if not np.isfinite(p).all() or not np.isclose(p.sum(),1):
            raise ValueError("CANDIDATE_PROBABILITY")
        out[name]=dict(zip(ids,map(float,p)))
    return out

def self_test():
    params=json.loads(PARAMS.read_text())
    rows=[]
    for i in range(3):
        row={k:0. for k in REQUIRED}
        row.update(market_prob=[.5,.3,.2][i],runner_id=str(i+1),weight_rel=float(i-1),days_since=30.,l3_margin_mean=1.)
        rows.append(row)
    out=score_verified_field(rows,params)
    assert set(out)==set(params["candidate_multipliers"])
    assert all(abs(sum(x.values())-1)<1e-8 for x in out.values())
    for change in ({"y":1},{"runner_id":"2"},{"weight_rel":None}):
        invalid=[dict(x) for x in rows];invalid[0].update(change)
        try:score_verified_field(invalid,params)
        except ValueError:pass
        else:raise AssertionError("fail closed")
    print("V7_FORM_MATRIX_SCORER_SYNTHETIC_PASS")

if __name__=="__main__":self_test()
