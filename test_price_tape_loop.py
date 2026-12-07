import unittest
from datetime import datetime, timedelta, timezone
from operations import price_tape_loop as L

UTC = timezone.utc


class Loop(unittest.TestCase):
    def run_loop(self, start):
        t = [start]; tapes = []; handed = []
        def tape(argv):
            hours = float(argv[1]); tapes.append((t[0], hours, int(argv[5])))
            t[0] += timedelta(hours=hours)
        L.main(clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + timedelta(seconds=s)),
               tape=tape, handoff=lambda: handed.append(t[0]))
        return tapes, handed

    def test_evening_start_sleeps_and_hands_over(self):
        tapes, handed = self.run_loop(datetime(2026, 12, 7, 11, 10, tzinfo=UTC))   # 21:10 Brisbane
        self.assertEqual(tapes, [])
        self.assertEqual(len(handed), 1)

    def test_day_is_covered_within_cap_across_handovers(self):
        t = datetime(2026, 12, 7, 11, 10, tzinfo=UTC)
        spent = 0; reads_hours = 0
        for _ in range(5):                                   # chain of runs through to the next evening
            tapes, handed = self.run_loop(t)
            spent += sum(b for _, _, b in tapes); reads_hours += sum(h for _, h, _ in tapes)
            t = handed[0]
        self.assertLessEqual(spent, 48 + 2)                   # one boundary read at most
        self.assertAlmostEqual(reads_hours, 6, delta=0.3)     # the whole 12:04-18:04 window is taped

    def test_window_math(self):
        start, end = L.window(datetime(2026, 12, 8, 1, 0, tzinfo=UTC))   # 11:00 Brisbane
        self.assertEqual((start.hour, start.minute, end.hour), (2, 4, 8))


if __name__ == '__main__':
    unittest.main()
