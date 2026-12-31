"""1.46.0, reported by the user on 2026-12-31: the overlay came and went without a visible motion; over the menu beside the clock the mouse kept the
four arrows. A real core on a desktop of its own (tools/desk.py): nothing is seen on the screen."""
import json, os, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "native", "core", "LmonitorCore.exe")


@unittest.skipUnless(os.path.exists(CORE), "no LmonitorCore.exe")
class Motion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "desk.py"), sys.executable, os.path.join(ROOT, "tools", "verify", "slide.py")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        line = [x for x in r.stdout.splitlines() if x.startswith("{")]
        assert line, r.stdout[-800:] + r.stderr[-800:]
        cls.got = json.loads(line[-1])

    def way(self, name, window, least, lo, hi):
        z = self.got[name][window]                      # [ms, visible, x, y] each time something changed
        z = [q for q in z if q[1]]
        self.assertGreaterEqual(len(z), least, (name, z))
        self.assertTrue(lo <= z[-1][0] - z[0][0] <= hi, (name, z))
        far = [abs(a[2] - b[2]) + abs(a[3] - b[3]) for a, b in zip(z, z[1:])]
        whole = abs(z[-1][2] - z[0][2]) + abs(z[-1][3] - z[0][3])
        self.assertGreater(whole, 40, (name, z))
        self.assertLessEqual(max(far), .3 * whole, (name, z))       # no jump: no single step is a big part of the way

    def test_custom(self):
        self.way("off", "bar", 8, 150, 700)
        self.way("on", "bar", 10, 250, 900)

    def test_graphs(self):
        self.way("dashboard to graphs", "graph", 10, 250, 900)
        self.way("dashboard to graphs", "bar", 8, 150, 700)

    def test_other_look_in_the_same_window(self):       # one leaves, then the other comes: before, it only changed its picture
        z = self.got["custom to dashboard"]["bar"]
        self.assertTrue(any(not q[1] for q in z), z)
        self.assertGreater(len([q for q in z if q[1]]), 18, z)

    def test_calm(self):                                # Lite, Power saver, Windows' animations off: it is simply there
        self.assertLessEqual(len(self.got["calm on"]["bar"]), 4, self.got["calm on"])

    def test_menu_pointer(self):
        self.assertEqual(self.got["pointer"], "arrow")


if __name__ == "__main__":
    unittest.main(verbosity=1)
