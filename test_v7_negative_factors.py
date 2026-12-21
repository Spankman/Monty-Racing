import copy
import math
import numpy as np
from operations.v7_negative_factors import TRACK, DISTANCE, REVISION, augment, counterfactuals


def test_counterfactual_exact_weight_zero_and_missing_neutral():
    logits = np.array([.4, .0, -.3])
    contributions = np.array([[.2,.1], [-.1,.2], [.0,-.1]])
    observed = np.ones((3,2), dtype=bool)
    out = counterfactuals(logits,contributions,[TRACK,DISTANCE],[TRACK,DISTANCE],observed)
    for purpose, ix in [('top',[0]),('roughie',[0,1])]:
        expected = np.exp(logits-contributions[:,ix].sum(axis=1))
        np.testing.assert_allclose(out[purpose][1], expected/expected.sum())
    observed[0,0] = False
    out = counterfactuals(logits,contributions,[TRACK,DISTANCE],[TRACK,DISTANCE],observed)
    assert 'top' not in out and out['roughie'][0] == [DISTANCE]


def test_augmentation_reproduces_native_ablation_and_preserves_v6(monkeypatch):
    monkeypatch.setenv('MONTY_V7_NEGATIVE_FACTORS','on')
    rows = [dict(number=str(i), bookmaker='TAB', probability=p,
                 negative_factor_counterfactual={'top':dict(revision=REVISION,terms=[TRACK],probability=q)})
            for i,p,q in zip(range(1,4),[.5,.3,.2],[.4,.35,.25])]
    overlay = {r['number']:dict(pi_probability=r['probability'],signals=[]) for r in rows}
    race = dict(data_completeness=dict(active_runners=3),market_integrity=dict(complete_price_vector=True))
    before = copy.deepcopy(rows)
    assert augment(race,rows,overlay,'V6','top') is overlay
    out = augment(race,rows,overlay,'V7','top')
    assert rows == before
    assert all(math.isclose(out[str(i)]['pi_probability'],q) for i,q in enumerate([.4,.35,.25],1))
    rows[0]['negative_factor_counterfactual'] = {}
    assert augment(race,rows,overlay,'V7','top') is overlay
    monkeypatch.setenv('MONTY_V7_NEGATIVE_FACTORS','off')
    assert augment(race,rows,overlay,'V7','top') is overlay
