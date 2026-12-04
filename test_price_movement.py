"""Drifter signal: first-seen price reference and comparison (no provider calls)."""
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from operations import price_movement as pm
from operations import provisional_intelligence as pi


class Sink:
    def __init__(self, files=None):
        self.files, self.commits = dict(files or {}), []

    def read(self, path):
        return self.files.get(path)

    def commit(self, files, message=''):
        self.files.update(files)
        self.commits.append(message)


T0 = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc)


def snap(odds):
    return dict(runners=[dict(meeting='Doomben', race='1', number=str(n), horse=f'Horse {n}', odds=o)
                         for n, o in enumerate(odds, 1)])


class PriceMovement(unittest.TestCase):
    def test_first_seen_then_drift_flag(self):
        sink = Sink()
        first = snap([3.0, 10.0, 5.0])
        audit = pm.enrich(first, '2026-12-05', sink=sink, now=T0)
        self.assertEqual(audit['references_added'], 3)
        self.assertNotIn('pi_drifter', first['runners'][0])          # nothing to compare yet
        later = snap([3.8, 9.0, 5.5])
        audit = pm.enrich(later, '2026-12-05', sink=sink, now=T0 + timedelta(hours=2))
        self.assertEqual([r.get('pi_drifter') for r in later['runners']], [1.0, 0.0, 0.0])
        self.assertEqual((audit['runners_compared'], audit['runners_drifting'], audit['references_added']), (3, 1, 0))
        self.assertEqual(len(sink.commits), 1)                         # reference only written when new runners appear
        ref = json.loads(sink.files['price-reference/2026-12-05.json'])
        self.assertEqual(ref['Doomben|1|1|HORSE1'][0], 3.0)            # first-seen never overwritten

    def test_too_soon_is_neutral(self):
        sink = Sink()
        pm.enrich(snap([3.0]), '2026-12-05', sink=sink, now=T0)
        again = snap([5.0])
        pm.enrich(again, '2026-12-05', sink=sink, now=T0 + timedelta(minutes=10))
        self.assertNotIn('pi_drifter', again['runners'][0])

    def test_disabled_by_default_and_never_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(pm.enrich(snap([3.0]), '2026-12-05')['status'], 'DISABLED')

        class Broken(Sink):
            def read(self, path):
                raise OSError('archive down')
        self.assertEqual(pm.enrich(snap([3.0]), '2026-12-05', sink=Broken())['status'], 'PRICE_MOVEMENT_UNAVAILABLE')

    def test_signal_lowers_a_drifter(self):
        config = json.load(open(os.path.join(os.path.dirname(pi.__file__), 'provisional_intelligence.json')))
        self.assertTrue(config['signals']['drifter']['enabled'])
        self.assertLess(config['signals']['drifter']['weight'], 0)
        race = dict(pi_runner_inputs={'1': dict(drifter=1.0), '2': dict(drifter=0.0)})
        self.assertEqual(pi.SIGNALS['drifter'](race, dict(number='1'), {})[0], 1)
        self.assertEqual(pi.SIGNALS['drifter'](race, dict(number='2'), {})[0], 0)
        self.assertEqual(pi.SIGNALS['drifter'](dict(), dict(number='3'), {})[0], 0)


if __name__ == '__main__':
    unittest.main()
