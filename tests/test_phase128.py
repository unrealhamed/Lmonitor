"""The check that measures how even a game's frames stand on the screen (native/core/sim_test.py): made-up frames whose answer is known."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "native", "core"))
import sim_test as S

BEAT = 1000 / 60


class TestEven(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.f = os.path.join(self.d, "f.txt"); self.was = S.refresh_ms; S.refresh_ms = lambda: 1000 / 144
        self.made = {n: n * BEAT for n in range(1, 301)}                      # handed over; the card has it finished 9.5 ms later, it is shown 1.6 ms before that is told
        self.rows = [[t, BEAT, 0, 1, n, 0, 0, 0, 9.5] for n, t in self.made.items()]
        self.seen = {n: t + 7.9 for n, t in self.made.items()}

    def tearDown(self):
        S.refresh_ms = self.was; shutil.rmtree(self.d, True)

    def write(self):
        with open(self.f + ".done", "w") as z:
            z.writelines("%d %.3f\n" % (n, t + 9.5) for n, t in self.made.items())
        with open(self.f + ".shown", "w") as z:
            z.writelines("%d %d %d %.3f\n" % (n, n, n, t) for n, t in self.seen.items())

    def bad(self):
        self.write(); return [round(t / BEAT) for t, b in S.steps(self.rows, self.f) if b]

    def test_even(self):
        self.assertEqual(self.bad(), []); self.assertEqual(S.on_screen(self.rows, self.f), 0)

    def test_moment_before_it_was_made(self):
        self.seen[100] -= 8.4                                                 # the picture before it once more: the frame itself came when it was finished
        self.assertEqual(self.bad(), [])

    def test_really_late(self):
        self.seen[100] += 7
        self.assertEqual(self.bad(), [100, 101])

    def test_pushed_back_by_another_picture(self):
        self.seen[100] -= 2.5 + 4                                             # a refresh 6.5 ms too early takes the place: the frame waits a whole one, .4 ms late
        self.assertEqual(self.bad(), [])
        self.seen[100] = self.made[100] + 7.9 - 2                             # inside what is usual: as Windows says
        self.assertEqual(self.bad(), [])

    def test_never_seen(self):
        del self.seen[100]
        self.assertEqual(self.bad(), [100, 101])

    def test_nothing_new_on_the_screen(self):
        self.seen[101] = self.seen[100]                                       # another frame, the same moment: nobody can say, that counts as uneven
        self.assertEqual(self.bad(), [101, 102])

    def test_pictures_that_disturb(self):
        self.seen[100] += 7; self.write(); hit, clean = self.made[100] - 5, self.made[200] - 5
        self.assertEqual(S.disturbed(self.rows, self.f, [hit, clean]), (2, 1, 0))
        self.assertEqual(S.disturbed(self.rows, self.f, []), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
