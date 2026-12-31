"""1.47.0, reported by the user on 2026-12-31: from the graphs overlay to another one and back, by the menu or the key, the lines of the graphs came back in pieces.
The built core with made-up readings of a game; /quiet: nothing is seen on the screen. SHOTS = a folder for pictures, LMONITOR_CORE = another core to try."""
import json
import os
import shutil
import struct
import sys
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import test_phase130 as P130
from test_phase130 import game_rows, start, stop

P130.CORE = os.environ.get("LMONITOR_CORE") or P130.CORE
ITEMS = ["fps", "ft", "g_use", "g_temp", "g_pow", "c_use", "c_temp", "c_pow", "fans"]
MIDDLES = [28, 50, 86, 108, 130, 166, 188, 210, 246, 268]     # of the ten lines, in the small size on a screen of 100 %
GRAPH = {"on": False, "hud_on": True, "ov_preset": "graph", "hud_items": ITEMS, "hud_size": "s", "hud_pos": "tl", "motion": "full", "profiles_on": False}
BAR = {"on": True, "hud_on": False, "ov_preset": "custom", "ov_design": "bar", "show": {n: True for n in ("fps", "low", "g_use", "g_temp", "c_use", "c_temp", "r_use")}}


def pieces(size, px):
    """For each line: (how many pieces, how much of its place it fills)."""
    w, h = size
    k = w / 277
    x0, x1 = int(98 * k), int(187 * k)
    out = []
    for m in MIDDLES:
        on = [any(max(q) - min(q) > 60 for y in range(int((m - 9) * k), min(h, int((m + 9) * k))) for q in (px[(y * w + x) * 4:(y * w + x) * 4 + 3],)) for x in range(x0, x1)]
        out.append((sum(b and not a for a, b in zip([False] + on, on)), sum(on) / (x1 - x0)))
    return out


class Back(unittest.TestCase):
    def go(self, name, window, away, secs):
        id_ = "Back%d%s" % (os.getpid(), name)
        base = dict(GRAPH, hud_window=window)
        tmp = os.path.join(os.environ.get("TEMP", "."), "lm_" + id_)
        d, p = start(base, id_, "/shot", tmp, rows=game_rows())
        f, shot = os.path.join(d, "Lmonitor", "settings.json"), tmp + ".1"

        def put(**ch):
            with open(f + ".t", "w", encoding="utf-8") as o:
                json.dump(dict({"language": "en", "err_offer": False, "safe_mode": "off"}, **dict(base, **ch)), o)
            os.replace(f + ".t", f)

        def picture():
            for _ in range(60):
                try:
                    with open(shot, "rb") as o:
                        b = o.read()
                    size = struct.unpack("ii", b[:8])
                    if len(b) == 8 + size[0] * size[1] * 4:
                        return size, b[8:]
                except (OSError, struct.error):
                    pass
                time.sleep(.01)
            raise AssertionError("no picture of the graphs")
        got = {}
        try:
            time.sleep(11)
            got["before"] = picture()
            put(**away)
            time.sleep(3)
            if os.path.exists(shot):
                os.remove(shot)
            put()
            t = time.time()
            while not os.path.exists(shot) and time.time() - t < 6:
                time.sleep(.01)
            t = time.time()
            for s in secs:
                time.sleep(max(0, t + s - time.time()))
                got[s] = picture()
        finally:
            stop(d, p, id_)
            shutil.rmtree(d, ignore_errors=True)
            for n in (0, 1):
                if os.path.exists(tmp + ".%d" % n):
                    os.remove(tmp + ".%d" % n)
        if os.environ.get("SHOTS"):
            from PIL import Image
            for k, (size, b) in got.items():
                Image.alpha_composite(Image.new("RGBA", size, (40, 60, 70, 255)), Image.frombytes("RGBa", size, b, "raw", "BGRa").convert("RGBA")).save(os.path.join(os.environ["SHOTS"], "back_%s_%s.png" % (name, k)))
        self.got[name] = {k: pieces(*v) for k, v in got.items()}

    def test_no_pieces(self):
        self.got = {}
        plan = [("bar", 0, BAR, (.1, 1, 2.5, 5)), ("dashboard", 0, dict(BAR, ov_preset="card", ov_design="card"), (.1, 1, 2.5, 5)), ("off", 0, {"hud_on": False}, (.1, 1, 2.5, 5)), ("minute", 60, BAR, (4, 8))]
        every = [threading.Thread(target=self.go, args=a) for a in plan]
        for t in every:
            t.start()
        for t in every:
            t.join()
        self.assertEqual(len(self.got), len(plan))
        for name, shots in self.got.items():
            for at, lines in shots.items():
                print(name, at, " ".join("%d:%.0f%%" % (n, 100 * x) for n, x in lines))
        for name, shots in self.got.items():
            for at, lines in shots.items():
                self.assertLessEqual(max(n for n, _ in lines), 1, (name, at, lines))
        self.assertLess(max(x for _, x in self.got["off"][.1]), .5, "after a pause it comes with a new picture, not with the one it left with")
        for name in ("bar", "dashboard"):               # and what the other overlay read too goes on: the line is whole at once
            for i in range(8):
                self.assertGreater(self.got[name][.1][i][1], .85 * self.got[name]["before"][i][1], (name, ITEMS[i], self.got[name]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
