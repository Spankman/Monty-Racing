from copy import deepcopy
from hashlib import sha256
import json
import unittest

from form02_freeze import IDENTITIES, verify


class FreezeTest(unittest.TestCase):
    def setUp(self):
        self.artifacts = {key: key.encode() for key in IDENTITIES}
        hashes = {key: sha256(value).hexdigest() for key, value in self.artifacts.items()}
        self.lock = json.dumps(dict(locked_at='2026-12-07T23:00:00Z',
                                    starts_at='2026-12-08T00:00:00Z', artifacts=hashes)).encode()
        self.digest = sha256(self.lock).hexdigest()
        self.race = dict(race_id='example', scheduled_jump='2026-12-08T01:00:00Z',
                         field_verified=True, scratchings_verified=True, artifact_hashes=hashes,
                         prediction_published_at='2026-12-08T00:58:00Z',
                         oldest_market_observed_at='2026-12-08T00:56:00Z',
                         features=[dict(kind='FORM', available_at='2026-12-08T00:55:00Z',
                                        in_blind_component=True)])

    def test_complete_prospective_row(self):
        self.assertEqual(verify(self.lock, self.digest, self.artifacts, [self.race])['admitted'], 1)

    def test_artifact_and_lock_replacement(self):
        with self.assertRaisesRegex(ValueError, 'Freeze hash mismatch'):
            verify(self.lock + b' ', self.digest, self.artifacts, [self.race])
        with self.assertRaisesRegex(ValueError, 'Frozen artifact mismatch'):
            verify(self.lock, self.digest, dict(self.artifacts, model=b'other'), [self.race])

    def test_stale_and_duplicate_rows_rejected(self):
        with self.assertRaisesRegex(ValueError, 'outside time'):
            verify(self.lock, self.digest, self.artifacts,
                   [dict(self.race, oldest_market_observed_at='2026-12-08T00:53:00Z')])
        with self.assertRaisesRegex(ValueError, 'repeated'):
            verify(self.lock, self.digest, self.artifacts, [self.race, self.race])

    def test_future_and_market_blind_leakage_rejected(self):
        later = deepcopy(self.race)
        later['features'][0]['available_at'] = '2026-12-08T00:58:01Z'
        with self.assertRaisesRegex(ValueError, 'post-publication'):
            verify(self.lock, self.digest, self.artifacts, [later])
        later['features'][0].update(kind='MARKET', available_at='2026-12-08T00:55:00Z')
        with self.assertRaisesRegex(ValueError, 'market-blind'):
            verify(self.lock, self.digest, self.artifacts, [later])
