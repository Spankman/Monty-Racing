"""Owner 2 Jan 2027: every rated race has a Sweet Spot, a roughie and an exotic on the one-race screen."""
import json

from operations import race_index
from operations.race_picks import best_arrows, race_picks


def race(prices, bet='QUINELLA BOXED', legs=(1, 2), **more):
    total = sum(1 / p for p in prices)
    ranked = [dict(number=str(n), horse=f'H{n}', odds=p, probability=1 / p / total) for n, p in enumerate(prices, 1)]
    return dict(dict(status='SCORED', ranked_runners=ranked, progression_bet_type=bet,
                     ordered_selections=[r for r in ranked if int(r['number']) in legs], roughies=[]), **more)


def test_top_rated_runner_in_each_price_band():
    got = race_picks(race([3.5, 3.7, 4.2, 5.5, 12.0, 15.0], 'TRIFECTA BOXED', (1, 2, 3)))
    assert got['sweet']['number'] == '3' and got['roughie']['number'] == '5'
    assert got['exotic']['kind'] == 'TRIFECTA' and [x['number'] for x in got['exotic']['legs']] == ['1', '2', '3']
    assert 0 < got['exotic']['chance'] < 1 and isinstance(got['exotic']['value'], float)


def test_every_one_is_low_confidence():
    assert {p['arrow'] for p in race_picks(race([3.5, 3.7, 4.2, 12.0])).values()} == {'↓'}


def test_a_ten_dollar_horse_is_never_both():
    got = race_picks(race([1.8, 3.0, 10.0, 21.0]))
    assert (got['sweet']['number'], got['roughie']['number']) == ('3', '4')


def test_win_only_race_still_gets_an_exotic():
    got = race_picks(race([4.0, 4.4, 5.0, 6.0, 20.0], 'BB', (1,)))['exotic']
    assert got['kind'] == 'TRIFECTA' and [x['number'] for x in got['legs']] == ['1', '2', '3']


def test_first_four_has_a_chance_but_no_projected_value():
    got = race_picks(race([2.3, 2.8, 3.8, 10.0, 21.0], 'FIRST FOUR BOXED', (1, 2, 3, 4)))['exotic']
    assert got['kind'] == 'FIRST FOUR' and len(got['legs']) == 4 and 'value' not in got


def test_nothing_is_invented():
    assert race_picks(race([2.0, 3.0], status='EXPIRED')) == {}
    got = race_picks(race([1.5, 2.5, 3.5]))
    assert 'sweet' not in got and 'roughie' not in got and got['exotic']['kind'] == 'QUINELLA'
    assert 'exotic' not in race_picks(race([1.5, 2.5]))


def test_index_keeps_monty_s_own_win_pick_and_adds_picks_beside_it():
    result = race([3.5, 3.7, 4.2, 12.0], 'TRIFECTA BOXED', (1, 2, 3))
    before = json.dumps(result)
    rows = race_index.entries(dict(date='2027-01-02', captured_at='2027-01-02T01:00:00+00:00', races=[
        dict(meeting='Testville', race='1', scheduled_start='2027-01-02T02:00:00Z', models=dict(V6=result))]), 'run')
    assert rows[0]['bet_type'] == 'WIN' and len(rows[0]['selections']) == 1 and rows[0]['roughies'] == []
    assert set(rows[0]['picks']) == {'sweet', 'roughie', 'exotic'} and json.dumps(result) == before


def engines(v6, v7, top6='1', top7='1'):
    """Each engine's chance for runners 1 and 2 against a market of 30% and 20%."""
    def build(chances, top):
        ranked = [dict(number=str(n), horse=f'H{n}', odds=3.0, probability=p, market_probability=m) for n, p, m in zip((1, 2), chances, (.3, .2))]
        return dict(status='SCORED', ranked_runners=ranked, ordered_selections=[r for r in ranked if r['number'] == top])
    return dict(V6=build(v6, top6), V7=build(v7, top7))


def test_best_bet_arrow_says_whether_both_engines_beat_the_market():
    assert best_arrows(engines((.35, .2), (.33, .2))) == {'V6': '↑', 'V7': '↑'}
    assert best_arrows(engines((.28, .2), (.33, .2))) == {'V6': '→', 'V7': '→'}
    assert best_arrows(engines((.28, .2), (.3, .2))) == {'V6': '↓', 'V7': '↓'}


def test_best_bet_needs_both_engines_for_an_up_arrow():
    assert best_arrows(engines((.35, .25), (.33, .34), top7='2')) == {'V6': '→', 'V7': '→'}
    one = engines((.35, .2), (.35, .2)); one['V7']['status'] = 'EXPIRED'
    assert best_arrows(one) == {'V6': '→'}


def test_best_bet_arrow_is_blank_without_a_market_and_reaches_the_index():
    models = engines((.35, .2), (.33, .2))
    rows = race_index.entries(dict(date='2027-01-02', captured_at='2027-01-02T01:00:00+00:00', races=[dict(meeting='T', race='1', models=models)]), 'run')
    assert [r['selections'][0]['arrow'] for r in rows] == ['↑', '↑'] and 'arrow' not in models['V6']['ordered_selections'][0]
    for result in models.values():
        for r in result['ranked_runners']: r.pop('market_probability')
    assert best_arrows(models) == {}
