"""FORM-01 strictly 2020–2023, retained archive in; derived JSON only."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar

from historical_predictive_replay import predict, race_indices, ranks

BASE = ("field_size", "trip", "days", "prior_win", "prior_place", "win3", "win5",
        "win10", "place3", "place5", "place10", "track_win", "distance_win", "type_win")
BANDS = ("sprint", "mile", "middle", "staying")
TYPES = ("maiden", "handicap", "restricted", "stakes", "other")
GRID = (.01, .1, 1., 10.)
ADDITIONS = {
    "02_recent_form_trip": tuple(f"{f}_{b}" for f in ("win3", "place3", "win5", "place5", "win10", "place10") for b in BANDS),
    "03_track_trip": tuple(f"track_win_{b}" for b in BANDS),
    "04_race_type_record": tuple(f"type_win_{t}" for t in TYPES),
    "05_prior_bsp_residual_rest": ("prior_bsp_residual", *[f"prior_bsp_residual_rest{i}" for i in range(3)]),
    "06_beaten_favourite_trip_change": ("beaten_fav", "distance_change", "beaten_fav_distance_change"),
    "07_distance_place_roughie_profile": ("distance_win_place5",),
}
MARKET_ONLY = {"05_prior_bsp_residual_rest", "06_beaten_favourite_trip_change"}


def field(path, *, end_date='2024-01-01'):
    with sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True) as conn:
        d = pd.read_sql_query("""
          SELECT date, WIN_MARKET_ID race, SELECTION_ID horse, SELECTION_NAME name,
                 STATE_CODE state, TRACK track, DISTANCE trip, RACE_TYPE kind, TAB_NUMBER tab,
                 WIN_RESULT outcome, WIN_BSP bsp, PLACE_RESULT place, PLACE_MARKET_ID place_market
          FROM exchange_runner
          WHERE country = 'AU' AND RACING_TYPE = 'Thoroughbred'
            AND date >= '2020-01-01' AND date < ?
        """, conn, params=(end_date,))
    if not (d.date.ge("2020-01-01") & d.date.lt(end_date)).all():
        raise ValueError("Unsealed input")
    d["win"] = d.outcome.eq("WINNER").astype(int)
    r = d.groupby("race")
    raw = r.ngroups
    jumps = d.kind.str.strip().str.lower().isin(["hrd", "stpl", "hurdle", "steeplechase"])
    invalid = (jumps | ~d.outcome.isin(["WINNER", "LOSER"]) | ~d.bsp.gt(1) | ~np.isfinite(d.bsp)
               | d.horse.isna() | d.name.isna() | d.name.str.strip().eq("") | ~d.tab.gt(0)
               | d.duplicated(["race", "horse"], keep=False) | d.duplicated(["race", "tab"], keep=False)
               | d.trip.fillna(0).lt(0))
    allowed = (~invalid.groupby(d.race).transform("any") & r.win.transform("sum").eq(1)
               & r.date.transform("nunique").eq(1) & r.horse.transform("size").ge(2))
    d = d.loc[allowed].sort_values(["date", "race", "tab"]).reset_index(drop=True)
    g = d.groupby("race")
    d["field_size"] = g.horse.transform("size")
    d["market"] = 1 / d.bsp
    d["market"] /= d.groupby("race").market.transform("sum")
    top = d.bsp.eq(g.bsp.transform("min"))
    d["favourite"] = top.astype(float).where(top.groupby(d.race).transform("sum").eq(1))
    paid = d.place.eq("WINNER")
    place_n = paid.groupby(d.race).transform("sum")
    place_ok = (d.place.isin(["WINNER", "LOSER"]) & d.place_market.notna()
                & (~d.win.eq(1) | paid)).groupby(d.race).transform("all")
    d["placed"] = paid.astype(float).where(place_ok & g.place_market.transform("nunique").eq(1)
                                         & place_n.isin([2, 3]) & place_n.lt(d.field_size))
    d["trip"] = d.trip.where(d.trip.gt(0))
    k = d.kind.fillna("").str.strip().str.lower()
    d["type"] = np.select([k.eq("mdn"), k.eq("hcap"), k.str.match("^cl[1-6]$"),
                           k.isin(["grp1", "grp2", "grp3", "listed"]), k.eq("")],
                          ["maiden", "handicap", "restricted", "stakes", ""], "other")
    return d, raw


def histories(d):
    f = pd.DataFrame(index=d.index)
    f["trip"], f["field_size"] = d.trip, d.field_size
    # Exact exchange ID + normalized nonempty name. Do not bridge ID changes.
    key = list(zip(d.horse, d.name.str.strip().str.casefold()))
    safe = ~pd.DataFrame({"key": key, "date": d.date}).duplicated(keep=False)
    track = d.state.fillna("") + ":" + d.track.fillna("")
    trip_band = pd.cut(d.trip, [0, 1200, 1600, 2000, np.inf], right=False, labels=BANDS)
    z = pd.DataFrame(dict(key=key, day=pd.to_datetime(d.date).astype("int64") // 86400000000000,
                          win=d.win, place=d.placed, price=d.market, fav=d.favourite, trip=d.trip,
                          track=track, band=trip_band, kind=d["type"]))
    inputs = ("depth", "days", "prior_win", "prior_place", "win3", "win5", "win10", "place3",
              "place5", "place10", "track_win", "distance_win", "type_win",
              "prior_bsp_residual", "beaten_fav", "distance_change")
    f = f.assign(**dict.fromkeys(inputs, np.nan))
    ix = {n: f.columns.get_loc(n) for n in inputs}
    values = f.to_numpy(copy=True)
    for _, h in z.loc[safe].groupby("key", sort=False):
        wins, places = [], []
        tracks, trips, types = (defaultdict(lambda: [0, 0]) for _ in range(3))
        prev = None
        for i, _, day, win, place, price, fav, trip, venue, band, kind in h.itertuples():
            row = values[i]
            depth = len(wins)
            row[ix["depth"]] = depth
            if prev is not None:
                row[ix["days"]] = day - prev[0]
                row[ix["prior_win"]] = prev[1]
                row[ix["prior_place"]] = prev[2]
                row[ix["prior_bsp_residual"]] = prev[1] - prev[3]
                row[ix["beaten_fav"]] = (float(prev[4] == 1 and prev[1] == 0)
                                          if np.isfinite(prev[4]) else np.nan)
                row[ix["distance_change"]] = trip - prev[5]
            for n in (3, 5, 10):
                if depth >= n:
                    row[ix[f"win{n}"]] = sum(wins[-n:]) / n
                    if all(np.isfinite(places[-n:])):
                        row[ix[f"place{n}"]] = sum(places[-n:]) / n
            for lookup, key_value, column, valid in ((tracks, venue, "track_win", not venue.endswith(":")),
                    (trips, band, "distance_win", pd.notna(band)), (types, kind, "type_win", bool(kind))):
                if valid:
                    c = lookup[key_value]
                    if c[1]:
                        row[ix[column]] = c[0] / c[1]
                    c[0] += win
                    c[1] += 1
            wins.append(win)
            places.append(place)
            prev = (day, win, place, price, fav, trip)
    f = pd.DataFrame(values, columns=f.columns)
    for b in BANDS:
        f[b] = (trip_band == b).astype(float).where(trip_band.notna())
        for c in ("win3", "win5", "win10", "place3", "place5", "place10", "track_win"):
            f[f"{c}_{b}"] = f[c] * f[b]
    for t in TYPES:
        f[t] = d["type"].eq(t).astype(float).where(d["type"].ne(""))
        f[f"type_win_{t}"] = f.type_win * f[t]
    for i, test in enumerate((f.days.le(7), f.days.between(8, 59), f.days.ge(60))):
        f[f"rest{i}"] = test.astype(float).where(f.days.notna())
        f[f"prior_bsp_residual_rest{i}"] = f.prior_bsp_residual * f[f"rest{i}"]
    f["beaten_fav_distance_change"] = f.beaten_fav * f.distance_change
    f["distance_win_place5"] = f.distance_win * f.place5
    return f, int((~safe).sum())


def columns(variant):
    if variant == "core":
        return BASE
    mains = ((*BANDS,) if variant.startswith(("02", "03")) else TYPES if variant.startswith("04")
             else ("rest0", "rest1", "rest2") if variant.startswith("05") else ())
    return BASE + tuple(mains) + ADDITIONS[variant]


def transform(f, cols, train, later):
    x = f[list(cols)].to_numpy(float)
    with np.errstate(invalid="ignore"):
        fill = np.array([np.median(c[np.isfinite(c)]) if np.isfinite(c).any() else 0.
                         for c in x[train].T])
    miss = ~np.isfinite(x)
    imputed = np.column_stack([np.where(miss, fill, x), miss.astype(float)])
    mean = imputed[train].mean(axis=0)
    scale = imputed[train].std(axis=0)
    scale[scale == 0] = 1
    return (imputed[train] - mean)/scale, (imputed[later] - mean)/scale, dict(
        columns=list(cols), median=fill.tolist(), mean=mean.tolist(), scale=scale.tolist())


def loss(p, win, ix):
    return -np.add.reduceat(win * np.log(np.maximum(p, 1e-15)), ix)


def fit_coef(x, win, ix, size, offset, penalty):
    def fun(coef):
        prob = predict(offset, x, coef, ix, size)
        return loss(prob, win, ix).mean() + .5*penalty*(coef@coef), ((prob-win)@x)/len(ix)+penalty*coef
    fit = minimize(fun, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter":200})
    if not fit.success:
        raise ValueError("Conditional logit did not converge")
    return fit.x


def setup(d, mask):
    part = d.loc[mask]
    ix, size = race_indices(part)
    return part, ix, size, part.win.to_numpy(float), np.log(part.market.to_numpy())


def alpha_fit(offset, win, ix, size):
    blank = np.zeros((len(win), 1))
    return float(minimize_scalar(lambda a: loss(predict(a*offset, blank, np.zeros(1), ix, size),win,ix).mean(),
                                 bounds=(.25,4),method="bounded").x)


def candidate(f, variant, penalty, train, later, training, test, alpha):
    x, y, transform_data = transform(f, columns(variant), train, later)
    tr, ti, ts, tw, tb = training
    te, vi, vs, vw, vb = test
    # Historical market-informed terms are allowed only in the offset model.
    if variant in MARKET_ONLY:
        coef = fit_coef(x, tw, ti, ts, alpha*tb, penalty)
        return predict(alpha*vb, y, coef, vi, vs), dict(transform_data, coefficients=coef.tolist(),
                                                       alpha=alpha, blend_weight=1., mode="blend")
    coef = fit_coef(x, tw, ti, ts, np.zeros(len(tw)), penalty)
    form = predict(np.zeros(len(vw)), y, coef, vi, vs)
    # Nonnegative blend slope; fixed development search bounds.
    train_score = (x@coef).reshape(-1,1)
    test_score = (y@coef).reshape(-1,1)
    b = minimize_scalar(lambda w: loss(predict(alpha*tb,train_score,np.array([w]),ti,ts),tw,ti).mean(),
                        bounds=(0,4),method="bounded")
    weight = float(b.x)
    blend = predict(alpha*vb,test_score,np.array([weight]),vi,vs)
    return (form,blend), dict(transform_data, coefficients=coef.tolist(), alpha=alpha,
                               blend_weight=weight, mode="form_and_blend")


def day_interval(values, dates):
    daily = pd.DataFrame({"date": dates, "value": values}).groupby("date").value.agg(["sum","size"]).to_numpy()
    rng = np.random.default_rng(23007)
    out = []
    for _ in range(20):
        sample = daily[rng.integers(0,len(daily),(500,len(daily)))].sum(axis=1)
        out.extend(sample[:,0]/sample[:,1])
    return np.quantile(out,[.025,.975]).tolist()


def evaluate(name, p, test, base):
    d, ix, size, win, _ = test
    dates = d.date.to_numpy()[ix]
    delta = loss(p,win,ix)-loss(base,win,ix)
    bsp = d.bsp.to_numpy()
    pick = ranks(p,ix,size,np.ones(len(win),dtype=bool))
    roi = np.where(win[pick]==1,.95*(bsp[pick]-1),-1.)
    calibration = []
    for lo,hi in zip((0,.05,.10,.20,.40,.60),(.05,.10,.20,.40,.60,1.01)):
        include = (p >= lo) & (p < hi)
        calibration.append([int(include.sum()),int(win[include].sum()),float(p[include].sum())])
    return dict(name=name, races=len(ix), runners=len(win), log_loss=float(loss(p,win,ix).mean()),
                brier=float(np.add.reduceat((p-win)**2,ix).mean()), delta=float(delta.mean()),
                delta_95pct_day=day_interval(delta,dates), top_pick_bsp_roi=float(roi.mean()),
                top_pick_bsp_roi_95pct_day=day_interval(roi,dates), calibration=calibration)


def run(path):
    d, raw = field(path)
    f, excluded_identity = histories(d)
    year = d.date.str[:4].astype(int).to_numpy()
    base_records, raw_base_records = [], []
    fold = defaultdict(list)
    variants = ("core",*ADDITIONS)
    for test_year in (2021,2022,2023):
        train, later = year < test_year, year == test_year
        training, test = setup(d,train),setup(d,later)
        _,ti,ts,tw,tb=training
        _,vi,vs,vw,vb=test
        alpha = alpha_fit(tb,tw,ti,ts)
        recal = predict(alpha*vb,np.zeros((len(vw),1)),np.zeros(1),vi,vs)
        base_records.append((recal,test))
        raw_base_records.append((np.exp(vb),test))
        for variant in variants:
            for penalty in GRID:
                p,_ = candidate(f,variant,penalty,train,later,training,test,alpha)
                if variant in MARKET_ONLY:
                    fold[(variant,"blend",penalty)].append(p)
                else:
                    for i,mode in enumerate(("blind","blend")):
                        fold[(variant,mode,penalty)].append(p[i])
    by_score = {}
    for key, predictions in fold.items():
        losses = [loss(p,t[3],t[1]) for p,(_,t) in zip(predictions,base_records)]
        by_score[key] = float(np.concatenate(losses).mean())
    picked = {}
    for key, score in by_score.items():
        v,m,p = key
        if (v,m) not in picked or (score,p) < (by_score[picked[(v,m)]],picked[(v,m)][2]):
            picked[(v,m)] = key
    joined = d.loc[year>2020]
    together = (joined,*race_indices(joined),joined.win.to_numpy(float),np.log(joined.market.to_numpy()))
    benchmark = np.concatenate([p for p,_ in base_records])
    results = [evaluate("recalibrated_bsp",benchmark,together,benchmark),
               evaluate("raw_bsp",np.concatenate([p for p,_ in raw_base_records]),together,benchmark)]
    for (v,m),key in picked.items():
        results.append(dict(evaluate(v+"_"+m,np.concatenate(fold[key]),together,benchmark),penalty=key[2]))
    choice = min((k for k in picked.values() if k[1]=="blend"),
                 key=lambda k:(by_score[k],len(columns(k[0])),variants.index(k[0])))
    blind_choice = min((k for k in picked.values() if k[1]=="blind"),
                       key=lambda k:(by_score[k],len(columns(k[0])),variants.index(k[0])))
    all_rows = np.ones(len(d),dtype=bool)
    full = setup(d,all_rows)
    alpha = alpha_fit(full[4],full[3],full[1],full[2])
    frozen = {}
    for title, key in (("primary_blend",choice),("secondary_blind",blind_choice)):
        _, info = candidate(f,key[0],key[2],all_rows,all_rows,full,full,alpha)
        frozen[title] = dict(info, variant=key[0], penalty=key[2], output_mode=key[1])
    return dict(raw_markets=raw, races=d.race.nunique(), runners=len(d), ambiguous_same_day_rows=excluded_identity,
                by_year={str(y): [int((year==y).sum()),d.loc[year==y,"race"].nunique()] for y in range(2020,2024)},
                depth={str(n):int(f.depth.ge(n).sum()) for n in (1,3,5,10)},
                coverage={c:int(f[c].notna().sum()) for c in (*BASE,"depth","prior_bsp_residual","beaten_fav","distance_change")},
                omissions={"01":"exact previous finishing rank absent; no ordered finish invented"},
                validation=results, frozen=frozen, alpha=alpha,
                development_roster_sha256=hashlib.sha256(pd.util.hash_pandas_object(
                    d[["date","race","horse","tab"]],index=False).to_numpy().tobytes()).hexdigest())


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("db",type=Path)
    print(json.dumps(run(ap.parse_args().db),indent=2,allow_nan=False))
