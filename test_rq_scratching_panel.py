import unittest

from operations.public_sources import rq_scratchings, rq_facts, rq_declaration


class RaceScratchingPanelTests(unittest.TestCase):
    def test_abandoned_current_meeting_cannot_verify_a_live_field(self):
        base=b'<h1>Sunshine Coast Poly Track 29 Nov</h1>1000m Synthetic 3.25pm'
        headers=[b'<p class="c-race-header__club"><span class="e-info">Abandoned</span></p>',
                 b'<div class="c-race-header__update-time">****Meeting Abandoned*****</div>']
        for header in headers:
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, 'meeting abandoned'):
                rq_declaration(base+header,b'not a PDF','2026-11-29','Sunshine Coast Poly Track',7)

    def test_historical_abandonment_does_not_change_current_meeting_status(self):
        body=(b'<h1>Sunshine Coast 29 Nov</h1>1000m Soft 6 Turf 3.25pm'
              b'<p class="c-race-header__club"><span class="e-info">TAB</span></p>'
              b'<aside>Previous meeting abandoned</aside>')
        facts=rq_facts(body,'2026-11-29','Sunshine Coast',7)
        self.assertEqual(facts['distance_m'],1000)
        self.assertFalse(facts['field_verified'])

    def panel(self, entries, race=7):
        runners = ''.join(f'<span class="c-race-stratchings__horse">{entry}</span>' for entry in entries)
        return ('<a>Scratchings</a><div data-js-expandable="RaceDetailsScratchings">'
                f'<div class="c-race-scratchings__race"><span class="c-race-scratchings__race-number">{race}</span>'
                f'<div class="c-race-scratchings__horses">{runners}</div></div></div>'
                '<a>Stewards Summary</a><aside>Late Scratchings</aside>').encode()

    def test_race_local_rows_survive_repeated_labels(self):
        self.assertEqual([x['number'] for x in rq_scratchings(self.panel(['2. A Horse', '3. Other']), 7)], ['2', '3'])

    def test_empty_wrong_and_duplicate_rows_fail_closed(self):
        for body in (self.panel([]), self.panel(['2. A', '2. B']), self.panel(['2. A'], race=6),
                     self.panel(['Unrelated text'])):
            with self.subTest(body=body), self.assertRaises(ValueError):
                rq_scratchings(body, 7)
