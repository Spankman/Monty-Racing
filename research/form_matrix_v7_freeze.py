"""Freeze experimental positive-matrix candidates for prospective V7 research.
No production engine mutation, no holdout access, no betting approval.
Only existing 2020 burn-in / 2021-23 development corpus, exact hashes via matrix loader.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from research import form_factor_matrix as m
from research import form_blend_fit as f

REGISTRY=Path("research/V7_FORM_MATRIX_CANDIDATES_20261221.json")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--rows",required=True)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    m.guard()
    registry=json.loads(REGISTRY.read_text())
    assert registry["group_order"]==list(m.GROUPS)
    assert len(registry["positive_both_years"])==146
    assert len(registry["positive_pooled"])==1686
    assert len(registry["positive_either_year"])==1857
    d,pri=m.load_rows(a.rows)
    dev=d[d.split=="development"].reset_index(drop=True)
    assert set(dev.date.str[:4])=={"2021","2022","2023"}
    X,scale=f.design(dev,pri)
    off,g,y=f.groups(dev)
    temp=float(m.fit(off[:,None],np.zeros_like(off),g,y,[(.1,3.)])[0])
    base=off*temp
    groups={}
    for name,features in m.GROUPS.items():
        cols=[f.FEATURES.index(k) for k in features]
        coef=m.fit(X[:,cols],base,g,y)
        groups[name]=dict(zip(features,map(float,coef)))
    out={"schema":"monty.v7.form-residual-candidate.v1","status":"RESEARCH ONLY; NOT PROFIT VALIDATED",
         "source_matrix_run":50691038439,"registry_sha256":hashlib.sha256(REGISTRY.read_bytes()).hexdigest(),
         "development_races":int(dev.market_id.nunique()),"development_dates":int(dev.date.nunique()),
         "priors":pri,"scale":scale,"market_temperature":temp,"group_coefficients":groups,
         "candidate_multipliers":{name:dict(zip(m.GROUPS,[int(c)/2 for c in vector]))
                                  for name,vector in registry["prospective_candidate_vectors"].items()},
         "application":"Add weighted group logit residuals to calibrated market log probability; normalize within race. Do not add directly to frozen V7 coefficients. Requires verified matched as-of input and coverage before scoring.",
         "daily_policy":"Separate prospective V7 research sidecar; official V6 unchanged. No unverified input, no target leakage, no betting or financial claim."}
    body=json.dumps(out,sort_keys=True,indent=1,allow_nan=False)+"\n"
    Path(a.out).write_text(body)
    print("V7_FORM_CANDIDATE_FIT_COMPLETE", hashlib.sha256(body.encode()).hexdigest())
    print("FROZEN_V7_FORM_CANDIDATE_BEGIN")
    print(body)
    print("FROZEN_V7_FORM_CANDIDATE_END")

if __name__=="__main__": main()
