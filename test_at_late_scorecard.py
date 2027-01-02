"""Owner 2 Jan 2027: after a late update, the second slip is scored on its last picks and the main slip on what it printed."""
from operations.results_ticket import build_at
from operations.scorecard import owner_picks, score


def pick(number, odds, **more):
    return dict(dict(meeting='Testville', race='6', number=str(number), horse=f'H{number}', odds=odds, tag='AT'), **more)


RESULT = dict(country='AU', venue='Testville', race_number=6, status='final',
              placings=[dict(number=n, name=f'H{n}', position=p) for p, n in enumerate((6, 5, 1), 1)], dividends=dict(straight=[]))


def rows(ledger):
    return [(r['source'], r['numbers'], r['odds']) for r in score([], [RESULT], owner=owner_picks(ledger), day='2027-01-02')[0]]


def test_dropped_main_pick_counts_on_the_main_slip_only():
    ledger = dict(picks=[pick(6, 21.0)], replaced=[pick(5, 23.0, main=True, replaced_at='x'), pick(9, 23.0, replaced_at='x')])
    assert rows(ledger) == [('owner_system', [5], 23.0), ('owner_system_slip', [6], 21.0)]
    assert [p['selection'] for p in build_at('2027-01-02', [RESULT], ledger)['sections'][0][1]] == ['6. H6']


def test_kept_main_pick_is_scored_at_each_slips_own_price():
    assert rows(dict(picks=[pick(5, 24.0, main=True, first_odds=21.0)])) == [('owner_system', [5], 21.0), ('owner_system_slip', [5], 24.0)]


def test_days_without_a_late_update_are_unchanged():
    assert rows(dict(picks=[pick(5, 23.0, main=True), pick(6, 19.0)])) == [
        ('owner_system', [5], 23.0), ('owner_system_slip', [5], 23.0), ('owner_system_slip', [6], 19.0)]
