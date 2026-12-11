import unittest

from operations.black_book import nominate, track


class BlackBookTests(unittest.TestCase):
    def test_nominations_require_original_fresh_standard_pick_and_identity(self):
        pick = dict(qualification='STANDARD', country='AU', horse_identity_verified=True,
                    canonical_horse_id='registry-1', horse='Example', meeting='Wyong', race=2,
                    odds=10, number=4, scheduled_start='2026-12-11T04:00:00Z',
                    price_valid_until='2026-12-11T02:05:00Z')
        receipt = dict(rendered_at='2026-12-11T02:01:00Z', daily_selection_rule='test',
                       date='2026-12-11', run_id='a')
        receipt['daily_roughie_tracking'] = {'V6': [pick, dict(pick, canonical_horse_id=None),
                 dict(pick, odds=9.99), dict(pick, qualification='RELAXED')],
                 'V7': [dict(pick, canonical_horse_id='research-only')]}
        self.assertEqual(len(nominate(receipt)), 1)
        self.assertEqual(nominate(receipt), nominate(receipt))
        receipt['rendered_at'] = pick['price_valid_until']
        self.assertEqual(nominate(receipt), [])

    def test_tracking_refuses_ambiguous_or_unverified_next_start(self):
        candidate = dict(recorded_at='2026-12-11T02:01:00Z', canonical_horse_id='horse', nomination_id='n',
                         status='AWAITING_VERIFIED_NEXT_START')
        official = dict(actual_start='2026-12-22T04:00:00Z', canonical_horse_id='horse', nomination_id='n',
                       first_start_after_nomination_verified=True, australian_thoroughbred_flat=True,
                       decision_field_verified=True, result_verified=True, position=1, source_reference='authority',
                       race_identity=['2026-12-22', 'wyong', '1'])
        self.assertEqual(list(track([candidate], [official]))[0]['status'], 'RESEARCH_RESULT_VERIFIED')
        self.assertEqual(list(track([candidate], [official, dict(official, position=2)])), [candidate])
        self.assertEqual(list(track([candidate], [dict(official, result_verified=False)])), [candidate])
        same_race = dict(candidate, nominated_race=official['race_identity'])
        self.assertEqual(list(track([same_race], [official])), [same_race])

    def test_cached_followup_reconciles_without_any_race_settlement_snapshot(self):
        import json
        import tempfile
        from pathlib import Path
        from operations.black_book import cached_followups
        day = '2026-12-11'
        nomination = dict(recorded_at='2026-12-11T02:01:00Z', canonical_horse_id='horse',
                          nomination_id='n', status='AWAITING_VERIFIED_NEXT_START')
        start = dict(actual_start='2026-12-22T04:00:00Z', canonical_horse_id='horse', nomination_id='n',
                     first_start_after_nomination_verified=True, australian_thoroughbred_flat=True,
                     decision_field_verified=True, result_verified=True, position=1, source_reference='authority',
                     race_identity=['2026-12-22', 'wyong', '1'])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'black-book').mkdir()
            path = root/'black-book'/f'{day}.json'
            path.write_text(json.dumps(dict(date=day, research_only=True, nominations=[nomination])))
            (root/'black-book'/f'{day}-verified-starts.json').write_text(json.dumps(dict(date=day, starts=[start])))
            key = f'black-book/{day}.json'
            updates = cached_followups(root)
            self.assertTrue(updates)
            self.assertEqual(json.loads(updates[key])['nominations'][0]['finishing_position'], 1)
            self.assertEqual(cached_followups(root, skip=[day]), {})
            path.write_bytes(updates[key])
            self.assertEqual(cached_followups(root), {})
