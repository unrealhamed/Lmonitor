"""1.45.0, the app for Android: what the PC tells a phone whose app is closed (native/core/guard.h), the way it asks ("watch"), the app's file from the PC, the new record, and that the app has no page of its own."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests")]
CORE = os.path.join(ROOT, "native", "core", "LmonitorCore.exe")
NODE, HIDE = shutil.which("node"), 0x08000000


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "guard.h"
int main() {      // a line: t game paused played fps cpu gpu down pct plugged ("-" = no reading); "=" starts a new story
    char w[10][32]; static Guard g; g = Guard(); long long said = 0; auto v = [](const char* s) { return *s == '-' && !s[1] ? NAN : atof(s); };
    while (scanf("%31s", w[0]) == 1) {
        if (w[0][0] == '=') { g = Guard(); said = 0; puts("="); continue; } for (int i = 1; i < 10; ++i) scanf("%31s", w[i]);
        Guard::In n; n.t = v(w[0]); n.game = atoi(w[1]); n.paused = atoi(w[2]); n.played = v(w[3]); n.fps = v(w[4]); n.cpu = v(w[5]); n.gpu = v(w[6]); n.down = v(w[7]); n.pct = atoi(w[8]); n.plugged = atoi(w[9]); g.step(n);
        for (; said < g.told; ++said) printf("%s %.0f %g %g %d\n", Guard::name(g.ev[said % 16].kind), n.t, g.ev[said % 16].a, g.ev[said % 16].b, g.live);
    }
}
"""


def story(secs, start=0, **k):
    """One line a second; a value may be a function of the second."""
    base = dict(game=0, paused=0, played=0, fps="-", cpu=50, gpu=45, down=0, pct=-1, plugged=0)
    base.update(k)
    return [" ".join([str(start + i)] + [str(int(x) if isinstance(x, bool) else x) for x in (v(i) if callable(v) else v for v in base.values())]) for i in range(secs)]


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from build_core import zig
        z = zig()
        if not z:
            raise unittest.SkipTest("needs the C++ compiler")
        cls.d = tempfile.mkdtemp(prefix="lm_guard_")
        with open(os.path.join(cls.d, "g.cpp"), "w") as f:
            f.write(HARNESS)
        r = subprocess.run([*(z if isinstance(z, list) else [z]), "c++", "-O1", "-std=c++20", "-w", "-target", "x86_64-windows-gnu", "-I", os.path.join(ROOT, "native", "core"), os.path.join(cls.d, "g.cpp"), "-o", os.path.join(cls.d, "g.exe")], capture_output=True, text=True, creationflags=HIDE)
        assert r.returncode == 0, r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def told(self, lines):
        r = subprocess.run([os.path.join(self.d, "g.exe")], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=30, creationflags=HIDE)
        return [(k, int(t), float(a), float(b), int(live)) for k, t, a, b, live in (x.split() for x in r.stdout.splitlines() if x != "=")]

    def test_heat(self):
        t = self.told(story(5, cpu=95) + story(20, 5, cpu=70) + story(60, 25, cpu=93))
        self.assertEqual([x[:2] for x in t], [("heat", 35)])                          # five seconds are nothing, ten are; and not again at once
        self.assertEqual([(x[0], x[2], x[3]) for x in self.told(story(30, gpu=84))], [("heat", 1, 84)])

    def test_drop(self):
        t = self.told(story(30, game=1, fps=60) + story(20, 30, game=1, fps=22))
        self.assertEqual([x[:2] for x in t], [("drop", 36)])
        self.assertEqual(self.told(story(30, game=1, fps=30)), [])                    # a game that was never faster has not dropped
        self.assertEqual(self.told(story(30, game=1, fps=60) + story(20, 30, game=1, paused=1, fps=22)), [])
        t = self.told(story(30, game=1, fps=60) + story(5, 30) + story(30, 35, game=1, fps=25))
        self.assertEqual([x[0] for x in t], ["end"])                                    # the next game starts from nothing

    def test_charger_and_battery(self):
        t = self.told(story(5, pct=90, plugged=1) + story(5, 5, pct=90))
        self.assertEqual([x[0] for x in t], ["unplug"])
        t = self.told(story(100, pct=lambda i: 70 + i // 5, plugged=1))
        self.assertEqual([(x[0], x[1], x[2]) for x in t], [("batt", 50, 80)])
        self.assertEqual(self.told(story(60, pct=95, plugged=1)), [])                 # it was full before: nothing is reached

    def test_download(self):
        big = story(100, down=8e6)
        t = self.told(big + story(60, 100, down=2e4))
        self.assertEqual([x[0] for x in t], ["down"])
        self.assertTrue(118 <= t[0][1] <= 122 and 0.75 < t[0][2] < 0.85, t)
        self.assertEqual(self.told(big + story(8, 100, down=0) + story(60, 108, down=8e6)), [])                                    # a short break
        self.assertEqual(self.told(story(300, down=lambda i: 6e6 if i % 12 < 3 else 1e4) + story(60, 300)), [])                    # a film comes in bursts
        self.assertEqual(self.told(story(100, down=1e6) + story(60, 100)), [])                                                      # 100 MB is not a large one

    def test_cool(self):
        t = self.told(story(200, game=1, fps=60, cpu=85) + story(200, 200, cpu=lambda i: max(46, 85 - i // 2)))
        self.assertEqual([x[0] for x in t], ["end", "cool"])
        self.assertTrue(t[1][2] <= 50 and t[1][3] == 85, t)
        t = self.told(story(200, cpu=85) + story(300, 200, cpu=lambda i: max(58, 85 - i)))
        self.assertEqual([x[0] for x in t], ["cool"])                                   # a warm room: as cool as it gets
        self.assertEqual(self.told(story(60, cpu=85) + story(200, 60, cpu=45)), [])   # a minute of heat is no event

    def test_break(self):
        t = self.told(["%d 1 0 %d 60 60 60 0 -1 0" % (i, i * 10) for i in range(1500)])
        self.assertEqual([(x[0], x[2]) for x in t], [("brk", 2), ("brk", 4)])

    def test_nothing_old_is_told(self):
        """Nobody listened for an hour: what happened meanwhile is not told as if it were new."""
        self.assertEqual(self.told(story(100, down=8e6, pct=70, plugged=1, game=1, fps=60) + story(60, 3700, pct=90)), [])


@unittest.skipUnless(NODE and os.path.exists(CORE), "needs node and the built core")
class Watch(unittest.TestCase):
    def test_talk(self):
        from test_phase130 import start, stop
        d, p = start({}, "Watch133")
        try:
            time.sleep(1.5)
            with open(os.path.join(d, "Lmonitor", "Lmonitor.apk"), "wb") as f:
                f.write(os.urandom(3_000_000))
            r = subprocess.run([NODE, os.path.join(ROOT, "tests", "phone", "watch.mjs"), d, "Watch133", sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py")], capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=HIDE)
            lines = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
            self.assertEqual([x for x in lines if not x["ok"]], [], r.stderr)
            self.assertGreater(len(lines), 12, r.stdout + r.stderr)
        finally:
            stop(d, p, "Watch133")


class App(unittest.TestCase):
    K = ("android", "app", "src", "main", "java", "io", "github", "unrealhamed", "lmonitor")

    def test_one_page_for_both(self):
        g = rd("android", "app", "build.gradle.kts")
        self.assertIn('"../../native/core/phone"', g)
        self.assertEqual(sorted(os.listdir(os.path.join(ROOT, "android", "app", "src", "main", "assets"))), ["shell.css", "shell.js"])
        self.assertIn("lmonitor/engine/appinfo.py", g)                                # one version for both

    def test_only_the_home_network(self):
        code = {n: rd(*self.K, n) for n in os.listdir(os.path.join(ROOT, *self.K))}
        for n, s in code.items():
            if n != "Lan.kt":
                self.assertIsNone(re.search(r"openConnection|Socket\(|URL\(", s), n)     # Lan.kt is the only door
        self.assertIn("blockNetworkLoads = true", code["MainActivity.kt"])
        self.assertIn("NET_CAPABILITY_NOT_VPN", code["Lan.kt"])
        self.assertIsNone(re.search(r"https?://(?!schemas\.android)[a-z]", "".join(code.values()).replace("https://${", "")))
        m = rd("android", "app", "src", "main", "AndroidManifest.xml")
        self.assertNotIn("LOCATION", m)
        self.assertIn('android:allowBackup="false"', m)

    def test_no_key_in_the_repository(self):
        r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, creationflags=HIDE).stdout.split("\n")
        self.assertEqual([f for f in r if re.search(r"\.(jks|keystore|apk|key)$|lmonitor-android\.properties", f)], [])

    def test_words_of_the_app(self):
        s = rd("android", "app", "src", "main", "assets", "shell.js")
        words = dict(re.findall(r"(\w+): (\[\"(?:[^\"\\]|\\.)*\", \"(?:[^\"\\]|\\.)*\"\])", s))
        used = set(re.findall(r'\bT\("(\w+)"', s)) - {"" }
        web = rd("native", "core", "phone", "words.js")
        for k in used:
            self.assertTrue(k in words or re.search(r"\b%s: \[" % k, web), k)
        for k, v in words.items():
            en, fa = json.loads(v)
            self.assertRegex(fa, "[\u0600-\u06ff]", k)
            self.assertNotRegex(fa, "[\u06f0-\u06f9]", k)                             # the digits of the app are Latin
            self.assertEqual(en.count("{}"), fa.count("{}"), k)


if __name__ == "__main__":
    unittest.main()
