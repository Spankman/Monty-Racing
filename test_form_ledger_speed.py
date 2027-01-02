"""Owner 2 Jan 2027: Betfair's free speed map goes in the ledger, only ever as it stood before the race."""
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from operations import form_ledger as ledger

START = datetime(2026, 12, 20, 2, 0, tzinfo=timezone.utc)


def runner(name, **values):
    return dict(dict(name=name, speedcat='Leader', early_speed='0.33', late_speed='2.0', race_speed='Fast'), **values)


class SpeedMap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def save(self, stamp, runners, folder='feeds', day='2026-12-20'):
        path = self.root / folder / '2026-12-20' / stamp / f'betfair-hub-{day}.json.gz'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps(dict(meetings=[dict(name='EAGLE FARM', races=[dict(number=4, runners=runners)])])).encode()))

    def fill(self, number=3, horse="O'Sheamus"):
        row = {}
        maps = ledger.speed_index(self.root, '2026-12-20')
        ledger.fill_speed(row, maps['eaglefarm', 4, ledger.horse_key(number, horse)], START)
        return row

    def test_last_copy_before_the_jump_wins_and_a_later_one_is_ignored(self):
        self.save('20261219T220000Z', [runner('3. Osheamus', speedcat='Midfield')])
        self.save('20261220T010000Z', [runner('3. Osheamus')])
        self.save('20261220T020000Z', [runner('3. Osheamus', speedcat='Backmarker')])
        row = self.fill()
        self.assertEqual((row['speed_position'], row['race_pace'], row['early_speed'], row['late_speed']), ('Leader', 'Fast', .33, 2.0))
        self.assertEqual(row['speed_time'], '2026-12-20T01:00:00+00:00')
        self.assertIn('20261220T010000Z', row['speed_source'])

    def test_copies_fetched_after_the_races_are_never_read(self):
        self.save('20261220T010000Z', [runner('3. Osheamus')], folder='feeds-fetched-later')
        self.assertEqual(self.fill(), {})

    def test_no_data_is_blank_and_its_filler_numbers_are_dropped(self):
        self.save('20261220T010000Z', [runner('3. Osheamus', speedcat='No Data', early_speed='0.0', late_speed='Unknown')])
        row = self.fill()
        self.assertIsNone(row['speed_position'])
        self.assertNotIn('early_speed', row)
        self.assertEqual(row['race_pace'], 'Fast')

    def test_number_and_name_must_both_match_but_a_country_suffix_does_not_matter(self):
        self.save('20261220T010000Z', [runner('8. Wine Barron')])
        self.assertEqual(self.fill(8, 'Wine Barron (Nz)')['speed_position'], 'Leader')
        self.assertEqual(self.fill(7, 'Wine Barron'), {})
        self.assertEqual(self.fill(8, 'Other Horse'), {})

    def test_one_broken_copy_does_not_lose_the_others(self):
        self.save('20261220T010000Z', [runner('3. Osheamus')])
        bad = self.root / 'feeds/2026-12-20/20261220T013000Z/betfair-hub-2026-12-20.json.gz'
        bad.parent.mkdir(parents=True)
        bad.write_bytes(b'broken')
        self.assertEqual(self.fill()['speed_position'], 'Leader')

    def test_every_older_ledger_layout_still_reads(self):
        for number, fields in enumerate((ledger.FIELDS_V1, ledger.FIELDS_V2, ledger.FIELDS)):
            path = self.root / f'{number}.csv.gz'
            path.write_bytes(gzip.compress((','.join(fields) + '\n' + ','.join('' for _ in fields) + '\n').encode()))
            self.assertEqual(len(ledger.read_rows(path)), 1)


if __name__ == '__main__':
    unittest.main()
