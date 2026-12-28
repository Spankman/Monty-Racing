import unittest

from operations import results_ticket as rt


def race(meeting, number, placings, exotics=(), status='final'):
    return dict(venue=meeting, race_number=number, country='AU', status=status,
                placings=[dict(number=n, position=i + 1, win_price=w) for i, (n, w) in enumerate(placings)],
                dividends=dict(exotics=[dict(code=c, amount=a) for c, a in exotics]))


def slip():
    q = dict(kind='QUINELLA', meeting='Mornington', race='3', combinations=1, scheduled_start='2026-12-16T05:15:00Z',
             legs=[dict(number='1', horse='Ruptured'), dict(number='5', horse='Verismo')])
    t = dict(kind='TRIFECTA', meeting='Ipswich', race='3', combinations=6, scheduled_start='2026-12-16T04:00:00Z',
             legs=[dict(number='2', horse='Epic'), dict(number='6', horse='Venus Invicta'), dict(number='3', horse='Hand In Hand')])
    bb = dict(meeting='Ascot', race='6', number=7, horse='Neap Tide')
    return dict(runs=[dict(best_exotics=[q, t], black_book=[]), dict(best_exotics=[q, t], black_book=[bb])])


def results():
    return [race('Mornington', 3, [(5, 4.4), (1, 1.35), (7, 9.0)], [('QN', 2.5)]),
            race('Ipswich', 3, [(2, 1.65), (9, 12.0), (6, 2.6), (3, 8.0)], [('TF', 40.0)]),
            race('Ascot', 6, [(3, 5.0), (7, 13.0), (1, 4.0)])]


def test_exotics_and_black_book_sections_and_money():
    doc = rt.build('2026-12-16', [], results(), slip_ledger=slip())
    sections = dict(doc['sections'])
    exotics = sections['BEST EXOTICS']
    assert exotics[1]['extra'] == ['1. Ruptured · 2nd', '5. Verismo · 1st']
    assert exotics[0]['extra'] == ['2. Epic · 1st', '6. Venus Invicta · 3rd', '3. Hand In Hand · 4th']
    assert [(p['meeting'], p['result'], p['paid']) for p in exotics] == [
        ('Ipswich R3', 'LOST', '—'), ('Mornington R3', 'WON', '$2.50')]
    assert exotics[0]['note'] == '6 × $1'
    assert [(p['selection'], p['result']) for p in sections['BLACK BOOK']] == [('7. Neap Tide', '2nd')]
    # Owner 28 Dec: Black Book is a $1 win bet (Neap Tide ran 2nd: $1 bet, nothing back).
    assert '1 placed · from 1' in doc['summary']
    assert 'exotics 1/2 hit · $8 bet · $2.50 back · −$5.50' in doc['summary']
    assert 'BEST EXOTICS' in rt.text(doc) and '(not bet)' not in rt.text(doc)
    assert rt.png(doc)[:4] == b'\x89PNG'


def test_no_slip_ledger_keeps_old_ticket():
    doc = rt.build('2026-12-16', [], results())
    assert doc['sections'] == [] and 'exotics' not in doc['summary']


class ResultsTicketFinancialTests(unittest.TestCase):
    def test_unpublished_exotic_and_dividend_due_do_not_enter_ticket_profit(self):
        ledger = slip()
        extra = dict(ledger['runs'][0]['best_exotics'][0], meeting='Elsewhere')
        ledger['runs'][1]['best_exotics'] = [extra]
        result_rows = results()
        result_rows[0]['dividends']['exotics'] = []
        doc = rt.build('2026-12-16', [], result_rows, slip_ledger=ledger)
        picks = dict(doc['sections'])['BEST EXOTICS']
        assert [p['meeting'] for p in picks] == ['Ipswich R3', 'Mornington R3']
        assert picks[1]['paid'] == 'div due'
        assert ' $7 bet · $0.00 back · −$7.00' in doc['summary']   # owner 28 Dec: + $1 Black Book bet
        assert not doc['settled']


def test_final_race_with_an_unplaced_leg_is_lost_not_pending():
    """Owner 17 Dec 18:48: Gosford R7 quinella 7/2 with #2 outside the listed placings showed NO RESULT YET."""
    q = dict(kind='QUINELLA', meeting='Gosford', race='7', combinations=1, scheduled_start='2026-12-17T05:00:00Z',
             legs=[dict(number='7', horse='Wanda'), dict(number='2', horse='Stratafy')])
    t = dict(kind='TRIFECTA', meeting='Gosford', race='7', combinations=6, scheduled_start='2026-12-17T05:00:00Z',
             legs=[dict(number='7', horse='Wanda'), dict(number='6', horse='Noble'), dict(number='2', horse='Stratafy')])
    results = [race('Gosford', 7, [(7, 2.0), (6, 5.0), (13, 9.0), (9, 12.0)], [('QN', 3.1), ('TF', 50.4)])]
    doc = rt.build('2026-12-17', [], results, slip_ledger=dict(runs=[dict(best_exotics=[q, t], black_book=[])]))
    assert [(p['result'], p['paid']) for p in dict(doc['sections'])['BEST EXOTICS']] == [('LOST', '—'), ('LOST', '—')]
    assert 'exotics 0/2 hit · $7 bet · $0.00 back' in doc['summary'] and 'pending' not in doc['summary']


def test_unplaced_leg_and_roughie_pair_finish():
    ex = dict(kind='QUINELLA', meeting='Gosford', race='7', combinations=1, scheduled_start='2026-12-17T05:00:00Z',
              legs=[dict(number='7', horse='Wanda'), dict(number='2', horse='Stratafy')])
    rough = dict(meeting='Seymour', race='4', number=11, horse='Asami', paired_with=dict(number='4', horse='Seinfeld'))
    results = [race('Gosford', 7, [(7, 2.0), (6, 5.0), (13, 9.0), (9, 12.0)], [('QN', 3.1)]),
               race('Seymour', 4, [(11, 13.0), (4, 2.4), (1, 5.0)])]
    rows = [dict(source='daily_roughie_win', bet='WIN', meeting='Seymour', race='4', numbers=[11], odds=13.0,
                 outcome='WIN')]
    doc = rt.build('2026-12-17', rows, results,
                   slip_ledger=dict(runs=[dict(best_exotics=[ex], black_book=[], roughies=[rough])]))
    s = dict(doc['sections'])
    assert s['BEST EXOTICS'][0]['extra'] == ['7. Wanda · 1st', '2. Stratafy · unplaced']
    rough_line = [p for title, ps in doc['sections'] for p in ps if title != 'BEST EXOTICS'][0]
    assert rough_line['extra'] == ['+ 4. Seinfeld · 2nd']
    assert '    + 4. Seinfeld · 2nd' in rt.text(doc)
    assert rt.png(doc)[:4] == b'\x89PNG'


def test_winner_shows_tote_but_money_uses_tipped_price():
    """Owner 18 Dec 09:47: Asami tipped $13, tote ~$25. Show both; money on the tipped $13."""
    r = race('Seymour', 4, [(11, 34.0), (7, 6.75), (12, 3.6)])
    r['dividends']['straight'] = [dict(market='WIN', product='MIDDIV', number=11, amount=23.4),
                                  dict(market='WIN', product='FIXED', number=11, amount=34.0)]
    rows = [dict(source='daily_roughie_win', bet='WIN', meeting='Seymour', race='4', numbers=[11], odds=13.0,
                 outcome='WIN')]
    doc = rt.build('2026-12-17', rows, [r])
    pick = dict(doc['sections'])[next(t for t, _ in doc['sections'])][0]
    assert pick['tote'] == 23.4 and pick['paid'] == '$13.00'
    assert '$1 bet · $13.00 back · +$12.00' in doc['summary']
    assert 'paid $23.40 tote (tipped $13.00)' in rt.text(doc)
    assert rt.png(doc)[:4] == b'\x89PNG'


def _roughie_doc(placings, exotics, odds=10.0, outcome='LOSE'):
    rough = dict(meeting='Alice Springs', race='2', number=2, horse='Shujinko',
                 paired_with=dict(number='3', horse='Secret Hell'))
    rows = [dict(source='daily_roughie_win', bet='WIN', meeting='Alice Springs', race='2', numbers=[2], odds=odds,
                 outcome=outcome)]
    return rt.build('2026-12-19', rows, [race('Alice Springs', 2, placings, exotics)],
                    slip_ledger=dict(runs=[dict(best_exotics=[], black_book=[], roughies=[rough])]))


def _pick(doc):
    return [p for title, ps in doc['sections'] for p in ps][0]


def test_roughie_second_pair_won_quinella_with_dividend():
    """Owner 20 Dec: Shujinko 2nd, pair Secret Hell won -> QUINELLA! $31.50; win bet unchanged."""
    doc = _roughie_doc([(3, 3.0), (2, 10.0), (5, 6.0)], [('QN', 31.5)])
    p = _pick(doc)
    assert p['result'] == '2nd' and p['quinella'] == 'QUINELLA! $31.50'
    assert '· 1 quinella ·' in doc['summary'] and '$1 bet · $0.00 back' in doc['summary']
    assert '    QUINELLA! $31.50' in rt.text(doc)
    assert 'pair quinellas $1 bet · $31.50 back · +$30.50' in doc['summary']
    assert doc['pair_quinellas'] == dict(bet=1, back=31.5, pending=0)
    assert rt.png(doc)[:4] == b'\x89PNG'


def test_roughie_won_pair_second_quinella_without_dividend():
    doc = _roughie_doc([(2, 10.0), (3, 3.0), (5, 6.0)], [], outcome='WIN')
    p = _pick(doc)
    assert p['result'] == 'WON' and p['paid'] == '$10.00' and p['quinella'] == 'QUINELLA!'
    assert '$1 bet · $10.00 back · +$9.00' in doc['summary'] and '1 quinella' in doc['summary']


def test_pair_third_is_no_quinella():
    doc = _roughie_doc([(2, 10.0), (5, 6.0), (3, 3.0)], [('QN', 20.0)], outcome='WIN')
    assert _pick(doc)['quinella'] is None
    assert ' quinella ·' not in doc['summary'] and 'QUINELLA!' not in rt.text(doc)
    assert 'pair quinellas $1 bet · $0.00 back · −$1.00' in doc['summary']      # owner 22 Dec: tracked $1 bet


def test_best_place_winner_shows_place_and_win():
    """Owner 28 Dec: on the place-only sheet a winner shows its place AND win dividend; money stays $1 place."""
    from unittest.mock import patch
    r = race('Ascot', 6, [(3, 5.0), (7, 13.0), (1, 4.0)])
    pick = dict(meeting='Ascot', race='6', number=3, horse='Edika', place_price=4.25, value=0.1, top3_probability=0.4, scheduled_start='2026-12-28T05:00:00Z')
    with patch('operations.best_place.first_of_day', return_value=[pick]), \
         patch('operations.best_place.settle', return_value=('1st', '$2.70', 1.0, 2.7)):
        doc = rt.build_place('2026-12-28', [r], {'runs': []})
    p = doc['sections'][0][1][0]
    assert p['win_div'] == 5.0
    assert 'paid $2.70 place · $5.00 win' in rt.text(doc)
    assert '+$1.70' in doc['summary']
    assert rt.png(doc)[:4] == b'\x89PNG'
