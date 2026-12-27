"""Astra audit 18 Dec, slip/results batch (owner 21 Dec Y): surface-named results, dead heats, started races."""
from datetime import datetime, timezone

from operations import results_ticket as rt
from operations import scorecard as sc
from operations import slip_runs


def race(venue, placings, src=None, exotics=(), straight=()):
    return dict(venue=venue, race_number=9, country='AU', status='final', source=src,
                placings=[dict(number=n, position=pos) for n, pos in placings],
                dividends=dict(exotics=[dict(code=c, amount=a) for c, a in exotics], straight=list(straight)))


def test_primary_surface_result_beats_backup_copy():
    """18 Dec: Devonport Synthetic (main feed, tote $52.70) vs a FormFav 'Devonport' copy with no dividends."""
    tote = [dict(market='WIN', product='MIDDIV', number=6, amount=52.7)]
    main = race('Devonport Synthetic', [(6, 1), (2, 2), (1, 3)], straight=tote)
    backup = race('Devonport', [(6, 1), (2, 2), (1, 3)], src='formfav')
    assert sc.index_results([main, backup])[sc.race_key('Devonport', 9)] is main
    differ = race('Devonport', [(3, 1), (2, 2)], src='formfav')     # different winner: don't guess
    assert sc.index_results([main, differ])[sc.race_key('Devonport', 9)] is differ


def test_dead_heat_win_pays_half_on_ticket():
    r = race('Seymour', [(4, 1), (7, 1), (2, 3)])
    row = dict(numbers=[4], outcome='WIN', odds=6.0)
    assert rt.settle(row, r) == ('WON', '$3.00')


def test_dead_heat_for_second_quinella_hits():
    r = race('Seymour', [(1, 1), (2, 2), (3, 2)], exotics=[('QN', 8.4)])
    assert sc.exotic_hit(r, [1, 2], 2) is True
    assert sc.exotic_hit(r, [2, 3], 2) is False
    assert sc.settle_bet(r, 'QUINELLA BOXED', [1, 2])[0] == 'HIT'
    e = dict(kind='QUINELLA', legs=[dict(number='1'), dict(number='2')], combinations=1)
    assert rt.settle_exotic(e, r)[0] == 'WON'
    e3 = dict(kind='QUINELLA', legs=[dict(number='1'), dict(number='9')], combinations=1)
    assert rt.settle_exotic(e3, r)[0] == 'LOST'


def test_new_run_never_adds_a_started_race():
    now = datetime(2026, 12, 21, 2, 0, tzinfo=timezone.utc)
    started = dict(country='AU', meeting='M', race='1', number=1, scheduled_start='2026-12-21T01:30:00Z')
    later = dict(country='AU', meeting='M', race='5', number=2, scheduled_start='2026-12-21T05:30:00Z')
    ledger = slip_runs.add_run(None, dict(path='b', sweet=[started, later], roughies=[]), 9, now)
    assert [r['race'] for r in ledger['runs'][0]['sweet']] == ['5']


def test_sponsored_meeting_name_finds_plain_venue_result():
    """27 Dec: Falcon Lair (slip 'Beaumont Newcastle' R6) won but stayed NO RESULT YET; results say 'Newcastle'."""
    plain = race('Newcastle', [(2, 1), (13, 2)])
    idx = sc.index_results([plain])
    assert idx.get(sc.race_key('Beaumont Newcastle', 9)) is plain
    assert idx.get(sc.race_key('Newcastle', 9)) is plain
    assert idx.get(sc.race_key('Maitland', 9)) is None


def test_ticket_settles_sponsored_meeting_winner():
    res = [dict(venue='Newcastle', race_number=6, country='AU', status='final',
                placings=[dict(number=2, position=1), dict(number=13, position=2)],
                dividends=dict(straight=[dict(market='WIN', product='MIDDIV', number=2, amount=21.0)]))]
    rows = [dict(source='daily_roughie_win', bet='WIN', meeting='Beaumont Newcastle', race='6', numbers=[2], odds=20.0, outcome='WIN')]
    doc = rt.build('2026-12-27', rows, res)
    assert doc['summary'].startswith('1 won') and '$20.00 back' in doc['summary']
