"""Owner 1 Jan 2027: jockey silks beside each pick, drawn from the registered colours."""
import json
import unittest
from datetime import datetime, timedelta, timezone

from operations import silks

RED, WHITE, BLACK, GOLD, YELLOW, BROWN = '#d3202a', '#ffffff', '#161616', '#e0a92a', '#f9dc2b', '#68402a'


class Reading(unittest.TestCase):
    def test_plain_and_shared_colours(self):
        got = silks.read('BLACK, GOLD CROSSED SASHES, GOLD CAP')
        self.assertEqual((got['body'], got['sleeve'], got['cap'], got['body_marks']), (BLACK, BLACK, GOLD, [['sashes', GOLD]]))

    def test_marks_follow_the_part_named_before_them(self):
        got = silks.read('RED, WHITE STAR, YELLOW SLEEVES, BROWN STARS, YELLOW CAP, BROWN HOOPS, WHITE PEAK')
        self.assertEqual(got['sleeve_marks'], [['stars', BROWN]])
        self.assertEqual(got['cap_marks'], [['hoops', BROWN]])
        self.assertEqual((got['body_marks'], got['peak']), ([['star', WHITE]], WHITE))

    def test_and_cap(self):
        self.assertEqual(silks.read('RED, WHITE SASH, HOOPED SLEEVES AND CAP')['cap_marks'], [['hoops', WHITE]])   # repeats
        got = silks.read('GOLD, BLACK HOOPS, ARMBANDS AND CAP')                                                     # plain
        self.assertEqual((got['cap'], got['cap_marks'], got['sleeve_marks']), (BLACK, [], [['armbands', BLACK]]))

    def test_words_it_cannot_draw_give_no_jacket(self):
        for words in ('', 'STEWART TARTAN, WHITE SLEEVES AND CAP', 'WHITE, RED GATECRASHER', 'RED, WHITE AND BLACK THIRDS'):
            self.assertIsNone(silks.read(words), words)
            self.assertIsNone(silks.jacket(words, 30))

    def test_a_logo_name_is_not_read_as_a_colour(self):
        self.assertEqual(silks.read('RED, BLACK CAVIAR GOLD LOGO, WHITE CAP')['body_marks'], [['emblem', BLACK]])

    def test_crosses_and_checked_quarters_keep_their_own_shape(self):
        for words, want in (('BLACK, HOT PINK MALTESE CROSS AND SLEEVES, BLACK CAP', 'maltese'), ('RED, WHITE CROSS OF LORRAINE', 'lorraine'),
                            ('PINK, BLACK CROSS LORRAINE', 'lorraine'), ('PURPLE, GREY SOUTHERN CROSS, GREY CAP', 'southern'), ('BLACK, PINK CROSS, PINK CAP', 'cross'),
                            ('ROYAL BLUE, WHITE CHECKED QUARTERS', 'checkquarters'), ('BLACK, ORANGE QUARTERS', 'quarters'), ('AQUA, BLACK CROSSED SASHES', 'sashes')):
            self.assertEqual([m[0] for m in silks.read(words)['body_marks']], [want], words)
        self.assertEqual(silks.read('RED, BLACK AND WHITE CHECKS QUARTERS, WHITE CAP')['body_marks'], [['checkquarters', WHITE, BLACK]])

    def test_every_pattern_draws(self):
        for name, _ in silks.PATTERNS:
            self.assertEqual(silks._paint((40, 60), (0, 0, 40, 60), RED, [(name, WHITE)]).size, (40, 60))


class Matching(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        self.canvas = Image.new('RGB', (60, 60), 'white')
        silks.CARD.clear()
        silks.CARD['mornington|2'] = {'4': ['Brandon Bay (NZ)', 'RED, WHITE CAP', 2.4]}
        self.addCleanup(silks.CARD.clear)

    def test_number_and_name_must_both_match(self):
        self.assertTrue(silks.draw(self.canvas, 0, 0, 36, 'Mornington R2', '+ 4. Brandon Bay'))
        for race, pick in (('Mornington R2', '4. Other Horse'), ('Mornington R2', '5. Brandon Bay'), ('Mornington R3', '4. Brandon Bay'),
                           ('Ascot R2', '4. Brandon Bay'), ('', '')):
            self.assertFalse(silks.draw(self.canvas, 0, 0, 36, race, pick))


class Saving(unittest.TestCase):
    class Sink:
        def __init__(self):
            self.files, self.commits = {}, 0
        def read(self, path):
            return self.files.get(path)
        def commit(self, files, message=''):
            self.files.update(files)
            self.commits += 1

    def setUp(self):
        self.addCleanup(silks.CARD.clear)

    def test_krok_is_asked_once_then_the_saved_file_is_used(self):
        sink, calls = self.Sink(), []
        def fetcher(day):
            calls.append(day)
            return {'mornington|2': {'4': ['Brandon Bay', 'RED', 2.4]}}
        for _ in range(3):
            self.assertEqual(silks.prepare('2027-01-02', sink, [('Mornington', '2')], fetcher), 1)
        silks.prepare('2027-01-02', sink, [('Canterbury', '3')], fetcher)       # missing race, but asked within the hour
        self.assertEqual((len(calls), sink.commits), (1, 1))
        doc = json.loads(sink.files['silks/2027-01-02.json'])
        doc['captured_at'] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        sink.files['silks/2027-01-02.json'] = json.dumps(doc).encode()
        silks.prepare('2027-01-02', sink, [('Canterbury', '3')], fetcher)
        self.assertEqual(len(calls), 2)

    def test_krok_failure_never_reaches_the_slip(self):
        def broken(day):
            raise OSError('down')
        self.assertEqual(silks.prepare('2027-01-02', self.Sink(), [('Mornington', '2')], broken), 0)

    def test_only_local_gallops_are_kept(self):
        runner = dict(number=1, name='A', silk_colours='RED', tote_win=dict(price=3.1))
        race = [dict(number=1, runners=[runner])]
        got = silks.compact(dict(data=[dict(type='T', venue='Ascot', country='AU', races=race), dict(type='G', venue='Dapto', country='AU', races=race),
                                       dict(type='T', venue='Kempton', country='GB', races=race)]))
        self.assertEqual(got, {'ascot|1': {'1': ['A', 'RED', 3.1]}})


if __name__ == '__main__':
    unittest.main()
