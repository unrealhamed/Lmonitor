"""1.45.0, the phone's page, round 3: "I just had lag" gives the same cause as "Why was it like this?" in Sessions; the five minutes of readings; the look of the files."""
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
NODE, HIDE = shutil.which("node"), 0x08000000


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


HARNESS = r"""
#include "causes.h"
static char bg[4096][96];
static const char* look(const void*, int i) { return bg[i]; }
int main() {
    int n, k; static float rows[4096 * Keys::KEYS]; static double at[4096], marks[8];
    while (scanf("%d %d", &n, &k) == 2) {
        for (int i = 0; i < k; ++i) scanf("%lf", marks + i);
        for (int i = 0; i < n; ++i) { scanf("%lf", at + i); for (int j = 0; j < Keys::KEYS; ++j) { char t[32]; scanf("%31s", t); rows[i * Keys::KEYS + j] = *t == '-' && !t[1] ? NAN : float(atof(t)); } char t[96]; scanf(" %95[^\n]", t); strcpy(bg[i], *t == '-' ? "" : t); }
        Causes c(rows, at, n, look, 0); Causes::Why w[8]; c.look(marks, w, k);
        for (int i = 0; i < k; ++i) printf("%s|%s|%.0f|%.0f|%s\n", Causes::name(w[i].kind), w[i].why, isfinite(w[i].low) ? w[i].low : -1, isfinite(w[i].ref) ? w[i].ref : -1, w[i].app);
    }
}
"""


def made_up(r):
    """A session like a real one, with everything that can happen in it; every value is exact in 32 bits."""
    from lmonitor.engine import SessionRecorder
    n = r.randint(20, 220)
    usual, step = r.choice([30, 48, 60, 60, 90, 144]), r.choice([1.0, 2.0, 2.0])
    capped, few = r.random() < 0.5, lambda p, a, b=None: a if r.random() < p else b
    c = {k: [None] * n for k in SessionRecorder.KEYS}
    base, plugged, clock, load = r.randint(40, 98), r.random() < 0.85, r.choice([3600, 4200]), r.randint(20, 80)
    for i in range(n):
        x = dict(t=100 + step * i, fps=float(usual) if capped else usual + r.randint(-24, 24) / 8, c_use=load + r.randint(-9, 9), c_temp=70 + r.randint(-4, 4), c_clk=clock + r.randint(-60, 60), g_use=min(99, max(1, base + r.randint(-6, 6))),
                 vram=4.0, vram_total=8.0, ram=60, avail=6.5, g_plim=0, g_therm=0, core=min(100, load + 15 + r.randint(0, 9)), fg=True, ac=plugged, io=r.randint(0, 9), hitch=0, rfps=None, gen=None)
        for k, v in x.items():
            c[k][i] = v
    for _ in range(r.randint(0, 5)):
        kind = r.choice(["drop", "drop", "drop", "hitch", "away", "menu", "load", "blind"])
        a, m = r.randrange(n), 30 if kind == "blind" else r.randint(1, 6)
        why = r.choice(["thermal_drv", "thermal_cpu", "battery", "power_drv", "ram", "bg", "win", "stream", "vram", "cpu", "gpu", "none", "none"])
        for i in range(a, min(n, a + m)):
            if kind in ("drop", "menu", "load"):
                c["fps"][i] = usual * r.randint(1, 13) / 16
            if kind == "hitch":
                c["hitch"][i] = 2
            if kind == "away":
                c["fg"][i], c["fps"][i] = False, few(0.5, None, 20.0)
            if kind == "menu":
                c["fps"][i], c["g_use"][i] = usual / 2, 9
            if kind == "load":
                c["io"][i] = 90
            if kind == "blind":
                c["fps"][i] = None
            for k, v in {"thermal_drv": {"g_therm": 1}, "thermal_cpu": {"c_temp": 95, "c_clk": 2000, "c_use": 70}, "battery": {"ac": False}, "power_drv": {"g_plim": 1}, "ram": {"ram": 94}, "stream": {"io": 60}, "vram": {"vram": 7.75},
                         "cpu": {"core": r.choice([92, 99]), "g_use": r.randint(20, 90)}, "gpu": {"g_use": 99}}.get(why, {}).items():
                c[k][i] = v
        if why in ("bg", "win"):
            c["bg"][min(n - 1, a + r.randint(0, 3))] = [r.choice(["OneDrive.exe", "steam.exe"] if why == "bg" else ["MsMpEng.exe", "TiWorker.exe"]), r.randint(5, 60), r.randint(0, 60)]
    if r.random() < 0.15:
        for i in range(n):
            c["rfps"][i], c["gen"][i], c["fps"][i] = c["fps"][i], 0.5, (c["fps"][i] or 0) * 2 or None
    for k in ("g_use", "core", "avail", "c_clk"):
        if r.random() < 0.08:
            c[k] = [None] * n
    end = step * (n - 1)
    return c, sorted(r.randint(0, int(end * 8) - 25) / 8 for _ in range(r.randint(1, 3)))


class Causes(unittest.TestCase):
    def test_the_same_cause_as_in_sessions(self):
        import build_core
        from lmonitor.engine import SessionRecorder, SessionSmart
        z = build_core.zig()
        if not z:
            self.skipTest("no zig")
        head = re.search(r"enum \{ (T, FPS.*?), KEYS \}", rd("native", "core", "causes.h")).group(1)
        self.assertEqual([k.strip().lower() for k in head.split(",")], list(SessionRecorder.KEYS))
        r, all_, text = random.Random(132), [], []
        for _ in range(600):
            c, marks = made_up(r)
            n, num = len(c["t"]), lambda v: "-" if v is None else "%r" % float(v)
            text.append("%d %d %s" % (n, len(marks), " ".join(map(repr, marks))))
            for i in range(n):
                text.append("%r %s %s" % (c["t"][i], " ".join("-" if k == "bg" else num(c[k][i]) for k in SessionRecorder.KEYS), json.dumps(c["bg"][i]) if c["bg"][i] else "-"))
            all_.append((c, marks))
        d = tempfile.mkdtemp(prefix="lm_causes_")
        try:
            src, exe = os.path.join(d, "h.cpp"), os.path.join(d, "h.exe")
            with open(src, "w") as f:
                f.write(HARNESS)
            b = subprocess.run([*(z if isinstance(z, list) else [z]), "c++", "-target", "x86_64-windows-gnu", "-O2", "-std=c++20", "-w", "-I", os.path.join(ROOT, "native", "core"), src, "-o", exe], capture_output=True, text=True, timeout=240, creationflags=HIDE)
            self.assertEqual(b.returncode, 0, b.stderr[-1500:])
            got = subprocess.run([exe], input="\n".join(text) + "\n", capture_output=True, text=True, timeout=60, creationflags=HIDE).stdout.splitlines()
        finally:
            shutil.rmtree(d, ignore_errors=True)
        words, bad, seen = {en.split("%")[0]: k for k, (en, _fa) in SessionSmart.T.items()}, [], {}
        at = iter(got)
        for q, (c, marks) in enumerate(all_):
            for m in SessionSmart.moments(c, marks):
                kind, why, low, ref, app = next(at).split("|")
                en = m["text"][0]
                want = "blind" if en.startswith("FPS was not measured") else m["kind"]
                key = "" if want in ("none", "blind") else max((k for w, k in words.items() if w and w in en), key=lambda k: len(SessionSmart.T[k][0].split("%")[0]), default="?")
                seen[key or want] = seen.get(key or want, 0) + 1
                ok = kind == want and why == key and (kind != "fps" or (abs(int(low) - m["low"]) <= 1 and abs(int(ref) - m["ref"]) <= 1)) and (key != "bg" or app in en)
                if not ok:
                    bad.append((q, m, (kind, why, low, ref, app)))
        self.assertEqual(list(at), [])
        self.assertEqual(bad[:4], [], "%d of %d differ" % (len(bad), len(got)))
        self.assertGreaterEqual(set(seen), {"thermal_drv", "thermal_cpu", "battery", "power_drv", "ram", "bg", "win", "stream", "vram", "cpu", "gpu", "unknown", "none", "blind"}, seen)

    def test_each_cause_has_its_words(self):
        app = rd("native", "core", "phone", "app.js")
        from lmonitor.engine import SessionSmart
        reason = app[app.index("const REASON"):][:900]
        for k in set(re.findall(r'return "(\w+)"', rd("native", "core", "causes.h"))) - {"wait", "fps", "pause", "none", "blind"} | {"win"}:
            self.assertIn(k, SessionSmart.T)
            self.assertRegex(reason, r"\b%s\b" % k)


@unittest.skipUnless(NODE, "needs node")
class Charts(unittest.TestCase):
    """The store and the axes alone, without a browser (tests/phone/pages.mjs looks at them on the page)."""
    JS = r"""const fs=require("fs"),vm=require("vm");const c=vm.runInNewContext(fs.readFileSync(process.argv[1],"utf8")+";({Store,niceRange})",{Math,isNaN,isFinite,Number,Infinity,NaN,performance});const S=c.Store,out={};
const row=(t,f)=>[t,f,50,16,70,30,40,60,68,80,90,3000,t];const rows=[];for(let t=1000;t<1400;++t)rows.push(row(t,60));
S.take(1,rows.slice(0,300));S.take(301,rows.slice(300,310));out.full=[S.t.length,S.t[0],S.t.at(-1)];S.take(302,rows.slice(301,310));out.twice=S.t.every((t,i)=>!i||t>S.t[i-1]);
S.take(311,rows.slice(310));out.end=[S.t.length,S.t.at(-1),S.v.fps.length];S.take(1,[row(5000,30)]);out.again=[S.t.at(-1),S.v.fps.at(-1)];
out.r=[[59,61,20],[30,61,20],[0,100,30],[74,77,20],[144,240,20],[60,60,20],[5,5,20]].map(a=>{const r=c.niceRange(a[0],a[1],a[2]);return [a,r.lo,r.hi,r.step]});console.log(JSON.stringify(out))"""

    def test_store_and_axes(self):
        r = subprocess.run([NODE, "-e", self.JS, os.path.join(ROOT, "native", "core", "phone", "chart.js")], capture_output=True, text=True, encoding="utf-8", timeout=20, creationflags=HIDE)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        x = json.loads(r.stdout)
        self.assertTrue(x["twice"])
        self.assertLessEqual(x["full"][0], 310)
        self.assertEqual((x["full"][2], x["end"][1]), (1309, 1399))
        self.assertEqual(x["end"][0], x["end"][2])
        self.assertEqual(x["again"], [5000, 30])
        for (lo, hi, need), a, b, step in x["r"]:
            self.assertTrue(a <= lo and b >= hi, (lo, hi, a, b))
            self.assertLessEqual(b - a, 2.2 * max(need, hi - lo), (lo, hi, a, b))
            self.assertAlmostEqual((b - a) / step, round((b - a) / step))
            self.assertGreaterEqual(a, 0)

    def test_nothing_heavy_and_nothing_foreign(self):
        import build_core
        self.assertIn("chart.js", build_core.PHONE)
        self.assertIn("chart.js", rd("native", "core", "phone", "index.html"))
        files = ("app.js", "app.css", "chart.js", "map.js", "words.js", "index.html")
        size = sum(len(build_core.phone_file(f)) for f in files)  # what the phone gets
        print("the phone gets %d bytes" % size)
        self.assertLess(size, 160 * 1024)                       # no libraries
        with open(build_core.core(build_core.version()), "rb") as f:
            exe = f.read()
        for f in files:                                         # and that is what is in the program
            self.assertIn(build_core.phone_file(f), exe, f)
            self.assertNotIn(b"`" if f == "app.css" else b"\r", build_core.phone_file(f))
            self.assertFalse([ln for ln in rd("native", "core", "phone", f).splitlines() if ln.count("`") % 2], f + ": a text over several lines would lose its spaces")
        css = rd("native", "core", "phone", "app.css")
        self.assertIn("env(safe-area-inset-top)", css)
        self.assertIn("prefers-reduced-motion", rd("native", "core", "phone", "app.js") + css)


if __name__ == "__main__":
    unittest.main()
