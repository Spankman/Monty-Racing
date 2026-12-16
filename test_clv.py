from operations import clv


def result(venue, no, sps):
    return dict(status='final', country='AU', venue=venue, race_number=no,
                runners=[dict(number=n, status='ran', sp=sp) for n, sp in sps.items()])


def test_clv_groups_and_markdown(tmp_path):
    results = [result('Doomben', 1, {1: 4.0, 2: 3.0, 3: 12.0})]
    rows = [dict(source='sweet_spot', model='V6', bet='WIN', numbers=[1], meeting='Doomben', race='1', odds=5.0),
            dict(source='daily_roughie_win', model='V6', bet='WIN', numbers=[3], meeting='Doomben', race='1', odds=10.0),
            dict(source='sweet_spot', model='V6', bet='WIN', numbers=[9], meeting='Doomben', race='1', odds=5.0)]
    tips = dict(races=[dict(meeting='Doomben', race=1, tip_total=3, consensus_top3=[2], monty_top3=[1],
                            market_top3=[2], odds={'1': 5.0, '2': 2.8})])
    doc = clv.build('2026-12-16', rows, results, tips)
    g = doc['groups']
    assert g['Sweet Spot V6'] == dict(picks=1, beat=1, clv_sum=0.25)       # scratched/unknown runner skipped
    assert g['Roughies V6']['beat'] == 0 and round(g['Roughies V6']['clv_sum'], 4) == round(10 / 12 - 1, 4)
    assert g['Experts top pick']['picks'] == 1 and g['Market favourite']['beat'] == 0
    (tmp_path / 'clv').mkdir()
    (tmp_path / 'clv' / '2026-12-15.json').write_text(__import__('json').dumps(doc | {'date': '2026-12-15'}))
    total, days = clv.cumulative(tmp_path, doc)
    assert days == 2 and total['Sweet Spot V6']['picks'] == 2
    assert '| Sweet Spot V6 | 2 | 100% | +25.0% |' in clv.markdown(total, 'T')
