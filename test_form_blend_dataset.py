"""Synthetic checks for research/form_blend_dataset.py: as-of histories, admission rules, collision guard."""
import csv
import gzip
import json
import os

from research import form_blend_dataset as fb

FIELDS = ['LOCAL_MEETING_DATE', 'SCHEDULED_RACE_TIME', 'TRACK', 'STATE_CODE', 'RACE_NO', 'WIN_MARKET_ID',
          'RACING_TYPE', 'DISTANCE', 'TAB_NUMBER', 'SELECTION_NAME', 'WIN_RESULT', 'PLACE_RESULT',
          'BEST_AVAIL_BACK_AT_SCHEDULED_OFF', 'BACK_MARKET_PERCENTAGE_AT_SCHEDULED_OFF']


def bf_race(day, track, no, mid, runners, state='QLD', dist=1200, pct=110):
    return [dict(LOCAL_MEETING_DATE=day, SCHEDULED_RACE_TIME=f'{day} 13:00', TRACK=track, STATE_CODE=state,
                 RACE_NO=no, WIN_MARKET_ID=mid, RACING_TYPE='Thoroughbred', DISTANCE=dist, TAB_NUMBER=t,
                 SELECTION_NAME=f'{t}. {n}', WIN_RESULT=res, PLACE_RESULT='WINNER' if res == 'WINNER' else 'LOSER',
                 BEST_AVAIL_BACK_AT_SCHEDULED_OFF=price, BACK_MARKET_PERCENTAGE_AT_SCHEDULED_OFF=pct)
            for t, n, res, price in runners]


def krok_race(day, track, no, runners, rid):
    return dict(id=rid, race_type='T', local_date=day, track=track, race_no=no, going='Good 4',
                runners=[dict(tab_number=t, name=n, jockey=j, trainer='T Smith', weight='57.5',
                              margin=m, is_scratched=False) for t, n, j, m in runners])


def write(tmp, bf_rows, krok_days):
    bf = tmp / 'bf'
    bf.mkdir()
    with gzip.open(bf / 'ANZ_Thoroughbreds_2021_03.csv.gz', 'wt', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(bf_rows)
    kr = tmp / 'krok'
    for day, races in krok_days.items():
        (kr / day).mkdir(parents=True)
        (kr / day / 'results-1.json').write_text(json.dumps(dict(data=races)))
    return str(bf), str(kr)


def run(tmp, bf_rows, krok_days):
    bf, kr = write(tmp, bf_rows, krok_days)
    rows = list(fb.replay(bf, fb.Krok(kr, lambda b: b)))
    return rows, fb.replay.stats


A = [('1', 'Alpha', 'WINNER', 3.0), ('2', 'Bravo', 'LOSER', 2.5), ('3', 'Charlie', 'LOSER', 6.0)]
KA = [(1, 'Alpha', 'J Brown', 0), (2, 'Bravo', 'K Lee', 1.5), (3, 'Charlie', 'J Brown', 4.0)]


def test_histories_are_as_of_earlier_dates(tmp_path):
    bf = bf_race('2021-03-01', 'Doomben', 1, 'm1', A) + bf_race('2021-03-08', 'Doomben', 2, 'm2', A, dist=1300)
    kd = {'2021-03-01': [krok_race('2021-03-01', 'Doomben', 1, KA, 'k1')],
          '2021-03-08': [krok_race('2021-03-08', 'Doomben', 2, KA, 'k2')]}
    rows, stats = run(tmp_path, bf, kd)
    assert stats['admitted'] == 2
    first = [r for r in rows if r['market_id'] == 'm1']
    second = {r['tab']: r for r in rows if r['market_id'] == 'm2'}
    assert all(r['h_starts'] == 0 and r['prep_run'] == 1 and r['j_rides'] == 0 for r in first)
    a = second['1']
    assert (a['h_starts'], a['h_wins'], a['dist_starts'], a['trk_starts'], a['days_since'], a['prep_run']) == (1, 1, 1, 1, 7, 2)
    assert a['j_rides'] == 2 and a['j_wins'] == 1          # J Brown rode Alpha (won) and Charlie on day 1
    assert second['3']['l3_margin_mean'] == 4.0
    assert abs(sum(r['market_prob'] for r in first) - 1) < 1e-5
    assert a['split'] == 'development' and a['going'] == 'good 4'


def test_admission_rules(tmp_path):
    bad_pct = bf_race('2021-03-01', 'Doomben', 1, 'm1', A, pct=140)
    no_krok = bf_race('2021-03-01', 'Eagle Farm', 1, 'm2', A)
    wrong_names = bf_race('2021-03-01', 'Doomben', 2, 'm3', A)
    uk = bf_race('2021-03-01', 'Ascot', 1, 'm4', A, state='GB')
    kd = {'2021-03-01': [krok_race('2021-03-01', 'Doomben', 1, KA, 'k1'),
                         krok_race('2021-03-01', 'Doomben', 2, [(1, 'Zulu', 'X', 0), (2, 'Yankee', 'X', 1),
                                                                (3, 'Charlie', 'X', 2)], 'k2')]}
    rows, stats = run(tmp_path, bad_pct + no_krok + wrong_names + uk, kd)
    assert rows == []
    assert stats['market_pct_outside_100_125'] == 1 and stats['no_krok_race'] == 1
    assert stats['krok_match_below_80pct'] == 1 and stats['not_au_nz'] == 1


def test_same_day_name_collision_is_missing(tmp_path):
    twin = [('1', 'Alpha', 'LOSER', 3.0), ('2', 'Delta', 'WINNER', 2.5), ('3', 'Echo', 'LOSER', 6.0)]
    bf = bf_race('2021-03-01', 'Doomben', 1, 'm1', A) + bf_race('2021-03-01', 'Doomben', 2, 'm2', twin)
    kd = {'2021-03-01': [krok_race('2021-03-01', 'Doomben', 1, KA, 'k1'),
                         krok_race('2021-03-01', 'Doomben', 2, [(1, 'Alpha', 'X', 1), (2, 'Delta', 'X', 0),
                                                                (3, 'Echo', 'X', 2)], 'k2')]}
    rows, _ = run(tmp_path, bf, kd)
    alpha = [r for r in rows if r['tab'] == '1']
    assert len(alpha) == 2 and all(r['horse_missing'] == 1 and 'h_starts' not in r for r in alpha)


def test_market_pct_fraction_or_percent():
    assert fb.pct(1.08) == 108 and fb.pct(108.0) == 108.0 and fb.pct(None) is None


def test_spell_resets_prep(tmp_path):
    starts = [(100, 'x', 1200, 0, 0, None), (110, 'x', 1200, 0, 0, None)]
    assert fb.horse_features(starts, 130, 'x', 1200)['prep_run'] == 3
    assert fb.horse_features(starts, 210, 'x', 1200)['prep_run'] == 1


def test_csv_has_no_names():
    body = fb.to_csv([dict(split='development', date='2021-03-01', tab='1', y=1)]).decode()
    assert body.splitlines()[0].split(',') == fb.COLUMNS and 'Alpha' not in body
