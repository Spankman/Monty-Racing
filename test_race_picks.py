"""Owner 2 Jan 2027: every rated race has a Sweet Spot, a roughie and an exotic on the one-race screen."""
import json

from operations import race_index
from operations.race_picks import race_picks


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
