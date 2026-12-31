"""1.47.0, reported by the user on 2026-12-31: "Temperature now" of the cooling test took very long to load. The number was known after a second, but the row hid it until
six readings said whether it is steady. Run on another desktop (tools/desk.py). LMONITOR_WINDOW = the C++ window; SHOTS = a folder for pictures."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import test_phase139 as P139
from test_phase138 import CORE, hidden

ROW = ("(function(){function f(i){if(!i||!i.visible)return null;if(i.objectName==='coolIdle')return i;var c=i.children||[];for(var k=0;k<c.length;++k){var r=f(c[k]);if(r)return r}return null}"
       "var x=f(contentItem);if(!x)return '{}';var t=[];for(var k=0;k<x.children.length;++k)if(x.children[k].text&&x.children[k].visible)t.push(x.children[k].text);"
       "var i=tools.coolingPre.idle||{};return JSON.stringify({t:t,c:i.c,g:i.g,stable:i.stable})})()")


@unittest.skipUnless(hidden() and os.path.exists(CORE), "shows a window: tools/desk.py")
class Now(P139.Page):
    test_remove = test_public = None

    def start(self, lang):
        """The window with made-up readings, on the cooling page as soon as it answers."""
        self.d = tempfile.mkdtemp(prefix="lm_cool_now_")
        self.f = os.path.join(self.d, "Lmonitor")
        os.makedirs(self.f)
        ver = re.search(r'VERSION = "([^"]+)"', P139.rd("lmonitor", "engine", "appinfo.py")).group(1)
        self.put("settings.json", {"on": False, "hud_on": False, "language": lang, "intro": "off", "err_offer": False, "safe_mode": "off", "welcomed": True, "seen_version": ver, "scan_ver": ver, "intro_version": ver})
        rows = os.path.join(self.d, "rows.txt")
        with open(rows, "w") as f:
            f.write("8 47 12 1800 3 41 48 9 300 1.2 8 40 2100 2300 -\n")
        env = dict(os.environ, APPDATA=self.d, LMONITOR_DEV_CTL=os.path.join(self.d, "ctl.txt"))
        self.p = subprocess.Popen([CORE, "/quiet", "/data", self.d, "/replay", rows, "/window", subprocess.list2cmdline(P139.smoke.window("--window"))], env=env, creationflags=0x08000000)
        self.addCleanup(self.end)
        self.w = P139.smoke.Window(self.d)
        self.w.proc = self.p
        t = time.time()
        while time.time() - t < 25:
            try:
                self.w.send("page Cooling test")
                if self.w.js("!!backend.dashboard") is True:
                    return
            except Exception:                    # noqa: BLE001 - it is still opening
                time.sleep(.1)
        self.fail("no window")

    def test_at_once(self):
        for lang, word in (("en", "Checking..."), ("fa", "در حال بررسی...")):
            self.start(lang)
            early, seen, t = 0, [], time.time()
            while time.time() - t < 20:
                x = json.loads(self.w.js(ROW))
                if x.get("t") and (not seen or seen[-1][1] != x["t"][1]):
                    seen.append((round(time.time() - t, 1), x["t"][1]))
                    print(lang, *seen[-1], flush=True)
                if x.get("c") is not None or x.get("g") is not None:
                    self.assertIn("°C", x["t"][1], "a reading is there and the row shows it")
                    if x.get("stable") is None:
                        early += 1
                        self.assertIn(word, x["t"][1], "not yet known to be steady: it says so")
                        if early == 1:
                            self.shot("cool_early_" + lang)
                    else:
                        self.assertNotIn(word, x["t"][1])
                        break
                time.sleep(.1)
            self.shot("cool_done_" + lang)
            self.assertGreater(early, 0, "the page was open before six readings")
            self.assertTrue(re.search(r"\d", seen[-1][1]), seen)
            self.assertEqual(self.w.errors(), "")
            self.doCleanups()


del P139.Page                                           # (its own tests run in their own file)
if __name__ == "__main__":
    unittest.main(verbosity=2)
