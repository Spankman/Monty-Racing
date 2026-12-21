import unittest
from research.pace_position_gate import inspect
class PositionGate(unittest.TestCase):
    def test_explicit(self):
        c=inspect(b'<Race><Runner><Sectional><DistanceFromStart>400</DistanceFromStart><Rank>2</Rank></Sectional><Finish><Rank>1</Rank></Finish></Runner></Race>')
        self.assertEqual(c['explicit_early_rank_values'],1)
        self.assertEqual(c['section_rank_parents'],1)
    def test_generic_and_remaining_are_not_early(self):
        for name in ('Distance','DistanceRemaining','DistanceToFinish'):
            c=inspect(f'<Race><Sectional><{name}>400</{name}><Rank>1</Rank></Sectional></Race>'.encode())
            self.assertEqual(c['explicit_early_rank_values'],0)
    def test_bad_rank_and_dtd(self):
        c=inspect(b'<Race><Section><DistanceFromStart>200</DistanceFromStart><Rank>0</Rank></Section></Race>')
        self.assertEqual(c['invalid_early_rank'],1)
        with self.assertRaises(ValueError):inspect(b'<!DOCTYPE r><r/>')
