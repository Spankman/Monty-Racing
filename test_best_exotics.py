"""Owner 15 Dec 19:04: BEST EXOTICS (one quinella, one trifecta) and roughie 'paired with'."""
import datetime as dt

from operations import best_exotics as be
from operations.ticket_png import render_png, render_text

NOW = dt.datetime(2026, 12, 15, 23, 0, tzinfo=dt.timezone.utc)
START = '2026-12-16T04:00:00+00:00'


def field(meeting, race, rows):
    return dict(country='AU', meeting=meeting, race=str(race), scheduled_start=START,
                runners=[dict(number=n, horse=f'Horse {meeting[0]}{n}', odds=o, probability=p,
                              price_observed_at='2026-12-15T22:10:00+00:00') for n, o, p in rows])


FIELDS = [field('Doomben', 1, [(1, 1.9, .45), (2, 5.0, .18), (3, 3.5, .20), (4, 12.0, .07), (5, 20.0, .10)]),
          field('Eagle Farm', 2, [(1, 2.4, .35), (2, 3.2, .28), (3, 6.0, .15), (4, 15.0, .12), (5, 30.0, .10)]),
          field('Ascot', 3, [(1, 5.0, .25), (2, 6.0, .22), (3, 7.0, .20), (4, 11.0, .18), (5, 13.0, .15)])]
RUNS = [dict(captured_at='2026-12-15T22:10:00+00:00', pool=dict(black_book_fields=FIELDS))]


def test_pick_quinella_trifecta_and_pairing():
    rough = dict(country='AU', meeting='Ascot', race='3', number=4, horse='Horse A4', odds=11.0, ruffy_score=70,
                 scheduled_start=START)
    merged, view = dict(sweet_spot=[], roughies=[rough]), dict(daily_ruffies=[dict(rough)])
    be.attach('2026-12-16', RUNS, NOW, merged, view)
    q, t = merged['best_exotics']
    assert q['kind'] == 'QUINELLA' and q['meeting'] == 'Doomben' and [x['number'] for x in q['legs']] == [1, 2]
    assert t['kind'] == 'TRIFECTA' and t['meeting'] == 'Eagle Farm' and len(t['legs']) == 3
    assert t['legs'][2]['odds'] >= 4 and [x['number'] for x in t['legs'][:2]] == [1, 2]
    assert merged['roughies'][0]['paired_with']['number'] == 1          # Ascot is a roughie race: no exotic there
    assert all(r['meeting'] != 'Ascot' for r in merged['best_exotics'])


def test_not_before_16_dec_and_first_of_day_kept():
    merged, view = dict(sweet_spot=[], roughies=[]), {}
    be.attach('2026-12-15', RUNS, NOW, merged, view)
    assert 'best_exotics' not in merged
    a = dict(kind='QUINELLA', meeting='A'); b = dict(kind='QUINELLA', meeting='B'); t = dict(kind='TRIFECTA', meeting='C')
    assert be.first_of_day([dict(best_exotics=[a]), dict(best_exotics=[b, t])]) == [a, t]


def test_slip_renders_section_and_pair_note():
    rough = dict(country='AU', meeting='Ascot', race='3', number=4, horse='Horse A4', odds=11.0, ruffy_score=70,
                 scheduled_start=START, qualification='STANDARD')
    merged, view = dict(sweet_spot=[], roughies=[rough]), dict(daily_ruffies=[dict(rough)])
    be.attach('2026-12-16', RUNS, NOW, merged, view)
    view.update(date='2026-12-16', version='V6', races=[], sweet_spot=[], win_strategy=True, status_text='')
    text = render_text(view, NOW, historical=True)
    assert 'BEST EXOTICS' in text and 'BEST QUINELLA · 2-horse box · $1' in text
    assert 'BEST TRIFECTA · 3-horse box · $6 (6 × $1)' in text and '+ #1 Horse A1' in text and 'Pair with' in text
    assert render_png(view, NOW, historical=True)[:4] == b'\x89PNG'
    view['best_exotics'] = []
    assert 'No qualifying race.' in render_text(view, NOW, historical=True)


def test_min_field_size_from_17_dec():
    from operations import best_exotics as be

    def field(n, name):
        odds = [2.0, 5.0, 6.0] + [20.0] * (n - 3)
        ps = [0.45, 0.25, 0.15] + [0.15 / (n - 3)] * (n - 3)
        return dict(country='AU', meeting=name, race='1', scheduled_start='2026-12-17T03:00:00Z',
                    runners=[dict(number=str(i + 1), horse=f'H{i}', odds=o, p=p) for i, (o, p) in enumerate(zip(odds, ps))])

    def kinds(n, day):
        return sorted(r['kind'] for r in be.pick({('AU', 'x', '1'): field(n, 'X')}, set(), day))

    assert kinds(6, '2026-12-17') == []                   # 6 starters: no exotics from 17 Dec
    assert kinds(6, '2026-12-16') == ['QUINELLA']         # earlier days unchanged
    assert kinds(9, '2026-12-17') == ['QUINELLA']         # 9 starters: quinella only
    assert kinds(12, '2026-12-17') == ['QUINELLA']        # one race: quinella first, trifecta never in the same race
    three = {('AU', 'a', '1'): field(9, 'A'), ('AU', 'b', '1'): field(12, 'B'), ('AU', 'c', '1'): field(12, 'C')}
    trifectas = [r['meeting'] for r in be.pick(three, set(), '2026-12-17') if r['kind'] == 'TRIFECTA']
    assert len(trifectas) == 1 and trifectas[0] != 'A'      # trifecta needs 10+ starters


def test_value_pick_from_17_dec_balances_chance_and_value():
    from operations import best_exotics as be

    def field(name, mine, odds):
        return dict(country='AU', meeting=name, race='1', scheduled_start='2026-12-17T03:00:00Z',
                    runners=[dict(number=str(i + 1), horse=f'{name}{i}', p=p, odds=o)
                             for i, (p, o) in enumerate(zip(mine, odds))])
    n = 10
    fair = [0.30, 0.20, 0.12] + [0.38 / (n - 3)] * (n - 3)
    market_odds = [1 / p for p in fair]
    # Race A: Monty agrees with the market. Race B: Monty rates #2 higher than the market does (value).
    a = field('A', fair, market_odds)
    mine_b = [0.32, 0.30, 0.12] + [0.26 / (n - 3)] * (n - 3)
    b = field('B', mine_b, market_odds)
    rows = be.pick({('AU', 'a', '1'): a, ('AU', 'b', '1'): b}, set(), '2026-12-17')
    q = next(r for r in rows if r['kind'] == 'QUINELLA')
    assert q['meeting'] == 'B' and {l['number'] for l in q['legs']} == {'1', '2'}
    assert q['value'] > 0 and q['chance'] >= be.MIN_CHANCE['QUINELLA']
    assert 'chance · value +' in be.label(q)
    # Monty == market -> projected return is 1 - takeout
    m = be.market_probs(a['runners'])
    assert abs(be.value_box('QUINELLA', a['runners'][:2], m)[1] - (1 - be.TAKEOUT['QUINELLA'])) < 1e-9


def test_value_pick_may_share_a_slip_race_from_17_dec():
    from operations import best_exotics as be
    n = 10
    ps = [0.45, 0.25, 0.15] + [0.15 / (n - 3)] * (n - 3)
    f = dict(country='AU', meeting='A', race='1', scheduled_start='2026-12-17T03:00:00Z',
             runners=[dict(number=str(i + 1), horse=f'H{i}', p=p, odds=1 / p) for i, p in enumerate(ps)])
    assert [r['kind'] for r in be.pick({('AU', 'a', '1'): f}, {('AU', 'a', '1')}, '2026-12-17')] == ['QUINELLA']


def test_shared_race_exotic_still_has_its_own_line_on_the_slip():
    """Owner 17 Dec 09:18: an exotic in a roughie race still shows as its own BEST EXOTICS line."""
    n = 10
    rows = [(i + 1, o, p) for i, (o, p) in enumerate(zip([1.9, 3.5, 6.0] + [20.0] * (n - 3),
                                                         [.48, .26, .12] + [.14 / (n - 3)] * (n - 3)))]
    big = field('Ascot', 3, rows)
    big['scheduled_start'] = '2026-12-17T04:00:00+00:00'
    now = dt.datetime(2026, 12, 16, 23, 0, tzinfo=dt.timezone.utc)
    runs = [dict(captured_at='2026-12-16T22:10:00+00:00', pool=dict(black_book_fields=[big]))]
    rough = dict(country='AU', meeting='Ascot', race='3', number=4, horse='Horse A4', odds=20.0, ruffy_score=70,
                 scheduled_start=big['scheduled_start'], qualification='STANDARD')
    merged, view = dict(sweet_spot=[], roughies=[rough]), dict(daily_ruffies=[dict(rough)])
    be.attach('2026-12-17', runs, now, merged, view)
    assert [r['meeting'] for r in merged['best_exotics']] == ['Ascot']
    view.update(date='2026-12-17', version='V6', races=[], sweet_spot=[], win_strategy=True, status_text='')
    text = render_text(view, now, historical=True)
    exotics = text.split('BEST EXOTICS', 1)[1]
    assert 'Ascot ↑ · BEST' in exotics and '#1 Horse A1' in exotics
    assert '#4 Horse A4' in text.split('BEST EXOTICS', 1)[0]     # the roughie keeps its own line too


def test_value_exotics_accumulate_across_runs():
    old_q = dict(kind='QUINELLA', meeting='Queanbeyan', race='1')
    old_t = dict(kind='TRIFECTA', meeting='Gosford', race='2')
    new_q = dict(kind='QUINELLA', meeting='Seymour', race='2', country='AU', value=-0.15)
    same_q = dict(kind='QUINELLA', meeting='Seymour', race='2', country='AU', value=-0.10)
    new_t = dict(kind='TRIFECTA', meeting='Gosford', race='7', country='AU', value=0.0)
    out = be.first_of_day([dict(best_exotics=[old_q, old_t]), dict(best_exotics=[new_q, new_t]),
                           dict(best_exotics=[same_q, new_t])])
    assert [(r['kind'], r['meeting'], r['race']) for r in out] == [
        ('QUINELLA', 'Queanbeyan', '1'), ('QUINELLA', 'Seymour', '2'), ('TRIFECTA', 'Gosford', '2'), ('TRIFECTA', 'Gosford', '7')]
    assert out[1] is new_q                                 # the first published value line stays, never swapped


def test_value_quinella_keeps_the_value_second_leg_rule():
    n = 10
    ps = [0.40, 0.25, 0.25] + [0.10 / (n - 3)] * (n - 3)
    odds = [2.2, 3.0, 6.0] + [20.0] * (n - 3)
    f = dict(country='AU', meeting='A', race='1', scheduled_start='2026-12-17T03:00:00Z',
             runners=[dict(number=str(i + 1), horse=f'H{i}', p=p, odds=o) for i, (p, o) in enumerate(zip(ps, odds))])
    q = [r for r in be.pick({('AU', 'a', '1'): f}, set(), '2026-12-17') if r['kind'] == 'QUINELLA']
    assert q and sorted(l['odds'] for l in q[0]['legs']) == [2.2, 6.0]       # never the $2.20 + $3.00 pair


def test_exotic_confidence_arrows_owner_22_dec():
    from operations.best_exotics import exotic_arrow
    assert exotic_arrow(dict(kind='TRIFECTA', chance=0.17, value=0.40)) == '↑'
    assert exotic_arrow(dict(kind='QUINELLA', chance=0.29, value=-0.06)) == '↓'
    assert exotic_arrow(dict(kind='QUINELLA', chance=0.18, value=0.30)) == '→'     # chance not above the floor
    assert exotic_arrow(dict(kind='QUINELLA', chance=0.30, value=0.05)) == '→'
    assert exotic_arrow(dict(kind='QUINELLA', legs=[])) == ''


def test_tipsters_agree_tag_owner_23_dec():
    from operations.ticket_png import agree_tag
    assert agree_tag(dict(tips=2)) == ''          # owner 27 Dec: not printed on the slip
    assert agree_tag(dict(tips=1)) == '' and agree_tag({}) == ''
