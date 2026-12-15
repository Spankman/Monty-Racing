import json
import tempfile
import unittest
from pathlib import Path

from operations import tips_factor as tf


def runner(number, p, odds):
    return dict(number=str(number), probability=p, odds=odds, horse=f'H{number}')


def forecast(captured, race=1, start='2026-12-14T04:00:00Z'):
    v7 = [runner(1, 0.40, 2.5), runner(2, 0.36, 3.0), runner(3, 0.24, 5.0)]
    v6 = [runner(1, 0.50, 2.5), runner(2, 0.30, 3.0), runner(3, 0.20, 5.0)]
    return dict(races=[dict(meeting='Orange', race=race, scheduled_start=start, captured_at=captured,
                            models=dict(V7=dict(ranked_runners=v7), V6=dict(ranked_runners=v6)))])


def tip(number, source, published='2026-12-13T08:00:00+00:00', race=1):
    return dict(date='2026-12-14', meeting='Orange', race=race, number=number, horse='x', source=source,
                published_at=published, captured_at=published)


class TipsFactor(unittest.TestCase):
    def test_two_tips_flip_a_close_v7_pick_and_v6_is_untouched(self):
        doc = tf.build('2026-12-14', [forecast('2026-12-13T22:10:00Z')],
                       [tip(2, 'justhorseracing'), tip(2, 'betfair-hub')])
        race = doc['races'][0]
        self.assertEqual((race['v6_top'], race['v7_top'], race['v7_tips_top']), (1, 1, 2))   # .9*.36+.1 > .9*.40
        self.assertEqual(race['tips'], {2: 2})
        self.assertEqual(doc['status'], 'RESEARCH ONLY · V6 unchanged')

    def test_late_tips_and_post_start_assessments_are_ignored(self):
        doc = tf.build('2026-12-14', [forecast('2026-12-13T22:10:00Z'), forecast('2026-12-14T04:05:00Z')],
                       [tip(2, 'justhorseracing', published='2026-12-14T04:01:00+00:00')])
        race = doc['races'][0]
        self.assertEqual((race['tip_total'], race['assessed_at']), (0, '2026-12-13T22:10:00Z'))

    def test_settle_counts_only_races_with_tips_and_a_final_result(self):
        doc = tf.build('2026-12-14', [forecast('2026-12-13T22:10:00Z', race=1), forecast('2026-12-13T22:10:00Z', race=2)],
                       [tip(2, 'a'), tip(2, 'b')])
        results = [dict(country='AU', venue='Orange', race_number=1, status='final',
                        placings=[dict(number=2, position=1), dict(number=1, position=2)]),
                   dict(country='AU', venue='Orange', race_number=2, status='final',
                        placings=[dict(number=1, position=1)])]
        done = tf.settle(doc, results)
        self.assertEqual(done['settled']['v7_tips_top'], dict(picks=1, wins=1, staked=1.0, returned=3.0, profit=2.0, strike=1.0))
        self.assertEqual(done['settled']['v7_top']['profit'], -1.0)
        self.assertEqual(done['picks_changed_by_tips'], 1)
        self.assertIn('V7 + tips 10% (research): 1/1 won', tf.markdown(done))

    def test_load_tips_reads_every_capture_for_the_day(self):
        with tempfile.TemporaryDirectory() as root:
            for stamp, rows in (('a', [tip(1, 's')]), ('b', [tip(2, 's'), dict(tip(3, 's'), date='2026-12-15')])):
                path = Path(root, 'feeds', '2026-12-14', stamp)
                path.mkdir(parents=True)
                (path / 'tips.json').write_text(json.dumps(dict(rows=rows)))
            self.assertEqual(sorted(r['number'] for r in tf.load_tips(root, '2026-12-14')), [1, 2])


if __name__ == '__main__':
    unittest.main()


def test_consensus_monty_market_finish_card():
    v6 = {1: dict(p=0.40, odds=2.5), 2: dict(p=0.30, odds=3.5), 3: dict(p=0.20, odds=6.5), 4: dict(p=0.10, odds=12.0)}
    pure = {n: r['p'] for n, r in v6.items()}
    picks = tf.top3({}, pure, {4: 3, 3: 1}, 4, v6, '2026-12-16')
    assert picks['consensus_top3'] == [4, 3]
    assert picks['market_top3'] == [1, 2, 3]
    assert picks['monty_top3'][0] == 1
    card = tf.empty_card()
    tf.add_card(card, picks, {4: 1, 1: 2, 2: 3})
    assert card['consensus_top3']['1']['won'] == 1 and card['consensus_top3']['2']['unplaced'] == 1
    assert card['market_top3']['1']['second'] == 1 and card['market_top3']['3']['unplaced'] == 1
    total, days = tf.cumulative([dict(finish_card=card), dict(finish_card=card), {}])
    assert days == 2 and total['consensus_top3']['1']['won'] == 2
    text = tf.card_markdown(total, 'X')
    assert '| Experts 1st | 2 | 0 | 0 | 0 |' in text and '| Market 3rd | 0 | 0 | 0 | 2 |' in text
