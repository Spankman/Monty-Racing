"""Owner 26 Dec: no 0-7-7-9-7 types. Need a top-4 in the last 5 starts unless first/second-up or form unknown."""
from operations import form_filter as ff

DAY = '2026-12-26'


def runs(*items):
    return dict(runs=[dict(date=d, position=p, status='ran') for d, p in items])


def test_bad_recent_form_is_dropped():
    assert ff.verdict(runs(('2026-12-12', 7), ('2026-11-28', 9), ('2026-11-14', 7), ('2026-10-31', 7), ('2026-10-17', 10)), DAY) is False


def test_a_top_four_in_last_five_keeps():
    assert ff.verdict(runs(('2026-12-12', 7), ('2026-11-28', 4), ('2026-11-14', 7)), DAY) is True


def test_first_and_second_up_exempt_and_unknown_kept():
    assert ff.verdict(runs(('2026-09-01', 9), ('2026-08-10', 8)), DAY) is True            # first-up (spell)
    assert ff.verdict(runs(('2026-12-12', 9), ('2026-08-10', 8), ('2026-07-20', 7)), DAY) is True   # second-up
    assert ff.verdict(None, DAY) is True and ff.verdict(dict(runs=[]), DAY) is True


def test_keep_reads_sweet_spot_selection_numbers():
    from operations.scorecard import race_key
    forms = {(race_key('Ascot', '3'), 5): runs(('2026-12-12', 8), ('2026-11-28', 9), ('2026-11-14', 7))}
    assert ff.keep(dict(meeting='Ascot', race='3', selections=[dict(number=5)]), forms, DAY) is False
    assert ff.keep(dict(meeting='Ascot', race='3', number=6), forms, DAY) is True


def test_third_up_exempt_owner_27_dec():
    assert ff.verdict(runs(('2026-12-12', 9), ('2026-11-28', 8), ('2026-08-10', 7), ('2026-07-20', 9)), DAY) is True


def test_wet_form_flag_owner_27_dec():
    def runner(going, *runs_):
        return dict(today_going=going, runs=[dict(date='2026-12-0%d' % (i + 1), position=p, status='ran', track_condition=c)
                                             for i, (c, p) in enumerate(runs_)])
    assert ff.wet_note(runner('Good4', ('Heavy8', 9))) == ''                                    # dry today: no flag
    assert ff.wet_note(runner('Heavy8', ('SOFT (6)', 1), ('Heavy9', 3), ('GOOD (4)', 2))) == 'wet: 1 won, 2 placed from 2'
    assert ff.wet_note(runner('Soft7', ('Heavy8', 7), ('Soft6', 9), ('Soft5', 5))) == '⚠ never placed wet (0 from 3)'
    assert ff.wet_note(runner('Soft6', ('Good4', 1))) == 'unproven wet (no Soft/Heavy runs)'
    assert ff.rating('Synthetic') is None and ff.rating('HEAVY') == 9
