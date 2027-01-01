"""Owner 23 Dec: BEST PLACE slip (place only, est. place price $4+, 8+ runners, min 3 with marked top-ups)."""
from datetime import datetime, timezone

from operations import best_place as bp, results_ticket as rt

NOW = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)


def race(meeting, number, odds, probs, start='2026-12-23T05:00:00Z'):
    runners = [dict(number=i + 1, horse=f'H{i + 1}', odds=o, probability=p) for i, (o, p) in enumerate(zip(odds, probs))]
    return dict(meeting=meeting, race=str(number), scheduled_start=start, country='AU', models=dict(V6=dict(ranked_runners=runners)))


def test_place_chances_sum_to_three():
    probs = [0.3, 0.2, 0.15, 0.1, 0.1, 0.08, 0.04, 0.03]
    assert abs(sum(bp.place_chances(probs)) - 3) < 1e-9


def test_rules_field_price_value_and_top_ups():
    odds = [2.5, 4, 6, 8, 12, 15, 21, 26, 34]
    market = [1 / o for o in odds]
    t = sum(market)
    # model likes runner 7 ($21) much more than the market does
    model = [m / t for m in market]
    model[6] *= 2.2
    small = race('Tiny', 1, odds[:7], model[:7])                                  # 7 runners: never used
    big = race('Big', 2, odds, model)
    started = race('Gone', 3, odds, model, start='2026-12-22T23:00:00Z')
    chosen = bp.picks(dict(races=[small, big, started]), NOW)
    assert {c['meeting'] for c in chosen} == {'Big'}                              # one per race, 8+, not started
    c = chosen[0]
    assert c['number'] == 7 and c['place_price'] >= 4 and c['value'] > 1 and not c['top_up']


def test_minimum_three_tops_up_just_under_four():
    odds = [2, 3.5, 5, 7, 9, 11, 13, 15]
    market = [1 / o for o in odds]
    t = sum(market)
    probs = [m / t for m in market]
    races = [race(f'M{i}', i, odds, probs) for i in range(3)]
    chosen = bp.picks(dict(races=races), NOW)
    assert len(chosen) == 3
    assert all(c['place_price'] >= 3.5 for c in chosen)
    assert any(c['top_up'] for c in chosen) or all(c['place_price'] >= 4 for c in chosen)


def test_settles_on_real_place_dividend_and_slip_renders():
    p = dict(meeting='Big', race='2', number=7, horse='H7', place_price=4.4, top_up=False, value=1.3, place_chance=0.3, win_odds=21)
    result = dict(venue='Big', race_number=2, country='AU', status='final', placings=[dict(number=3, position=1), dict(number=1, position=2),
                  dict(number=7, position=3)], dividends=dict(straight=[dict(market='PLC', product='MIDDIV', number=7, amount=5.1)]))
    assert bp.settle(p, result) == ('3rd', '$5.10', 1.0, 5.1)
    lost = dict(result, placings=[dict(number=3, position=1)], dividends=dict(straight=[dict(market='PLACE', product='MIDDIV', number=3, amount=1.5)]))
    assert bp.settle(p, lost)[0] == 'unplaced'
    assert bp.render_png('2026-12-23', [p], NOW, 1)[:4] == b'\x89PNG'
    assert 'BEST PLACE' in bp.render_text('2026-12-23', [p], NOW, 1)
    main = rt.build('2026-12-23', [], [result], slip_ledger=dict(runs=[dict(run_no=1, best_place=[p])]))
    assert all(title != 'BEST PLACE' for title, _ in main['sections'])            # owner 23 Dec: own sheet
    doc = rt.build_place('2026-12-23', [result], dict(runs=[dict(run_no=1, best_place=[p])]))
    assert doc['summary'] == '1 placed · from 1 · $1 bet · $5.10 back · +$4.10' and doc['best_place'] == dict(bet=1, back=5.1)
    assert 'BEST PLACE · PLACE ONLY' in rt.text(doc) and rt.png(doc)[:4] == b'\x89PNG'


def test_at_results_sheet_settles_every_pick_at_the_tipped_price():
    result = dict(venue='Mount Gambier', race_number=4, country='AU', status='final',
                  placings=[dict(number=2, position=1), dict(number=5, position=2), dict(number=9, position=3)])
    ledger = dict(picks=[dict(meeting='Mount Gambier', race='4', number=2, horse='A', odds=23.0, tag='★'),
                         dict(meeting='Mount Gambier', race='4', number=7, horse='B', odds=26.0, tag='↓')])
    doc = rt.build_at('2026-12-20', [result], ledger)
    assert [p['result'] for p in doc['sections'][0][1]] == ['WON', 'LOST (unplaced)']
    assert doc['summary'].startswith('1 won · from 2')
    assert doc['summary'].endswith('$2 bet · $23.00 back · +$21.00')
    assert rt.build_at('2026-12-20', [result], dict(picks=[])) is None


def test_genuine_place_only_owner_23_dec():
    """15%+ chance of a top 3 and win price $31 or less: no $61/$81 long shots."""
    odds = [2.2, 4, 6, 9, 13, 21, 41, 61, 81]
    market = [1 / o for o in odds]
    t = sum(market)
    model = [m / t for m in market]
    model[8] *= 1.6            # the $81 shot looks like "value" but is not a genuine place bet
    chosen = bp.picks(dict(races=[race('Wang', 5, odds, model)]), NOW)
    assert all(c['win_odds'] <= 31 and c['place_chance'] >= 0.15 for c in chosen)


def test_tied_group_rule_owner_27_dec():
    """Whole equal-value groups go in together until at least 3: five identical races = one tied group of 5."""
    odds = [2.5, 4, 6, 8, 12, 15, 16, 21, 34]
    t = sum(1 / o for o in odds)
    probs = [(1 / o) / t for o in odds]
    probs[6] *= 1.6
    chosen = bp.picks(dict(races=[race(f'M{i}', i, odds, probs) for i in range(5)]), NOW)
    assert len(chosen) == 5 and len({c['value'] for c in chosen}) == 1
    distinct = [race('A', 1, odds, probs), race('B', 2, odds, [p * (1.02 if i == 6 else 1) for i, p in enumerate(probs)])]
    distinct += [race(f'C{i}', 3 + i, odds, [p * (1 + 0.05 * (i + 1) if j == 6 else 1) for j, p in enumerate(probs)]) for i in range(3)]
    assert len(bp.picks(dict(races=distinct), NOW)) == 3


def test_single_race_run_does_not_hide_the_rest_of_the_card():
    """1 Jan 2027: an RM6 on one race landed just before the RMA and the slip only saw that race."""
    import json
    from operations import best_place

    race = lambda m, n, tag: dict(country='AU', meeting=m, race=n, tag=tag)
    files = {'runs/2027-01-01/a/forecast.json': dict(captured_at='2027-01-01T01:35:00+00:00', races=[race('Gatton', '6', 'old'), race('Canterbury', '2', 'old')]),
             'runs/2027-01-01/b/forecast.json': dict(captured_at='2027-01-01T01:41:00+00:00', races=[race('Gatton', '6', 'new')])}

    class Sink:
        branch = 'x'
        def read(self, path):
            return json.dumps(files[path]).encode() if path in files else None
        def api(self, path, optional=False):
            return [dict(type='dir', name=n) for n in ('b', 'a', 'rebuild-1')]

    got = best_place.forecast_for(Sink(), '2027-01-01', 'runs/2027-01-01/rebuild-1/')
    assert {(r['meeting'], r['tag']) for r in got['races']} == {('Gatton', 'new'), ('Canterbury', 'old')}
    assert got['captured_at'] == '2027-01-01T01:41:00+00:00'
