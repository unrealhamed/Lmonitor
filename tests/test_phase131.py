"""The logo: docs/brand is its only source, every other file comes from it (tools/make_logo.py), nothing of the one before is left."""
import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the tests run with an %APPDATA% of their own, and Pillow may lie in the user's real one (only the making of the pictures needs it, not the app)
OWN = os.path.join(os.path.expanduser("~"), "AppData", "Roaming", "Python", "Python%d%d" % sys.version_info[:2], "site-packages")
sys.path.append(OWN)


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class Logo(unittest.TestCase):
    def test_every_file_is_what_the_masters_give(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_logo.py"), "--check"], capture_output=True, text=True, timeout=60, creationflags=0x08000000, env=dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=OWN))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-600:])

    def test_sizes(self):
        from PIL import Image
        for name, want in (("Lmonitor", {16, 20, 24, 32, 40, 48, 64, 128, 256}), ("tray_dark", {16, 20, 24, 32}), ("tray_light", {16, 20, 24, 32})):
            self.assertLessEqual(want, {s[0] for s in Image.open(os.path.join(ROOT, "assets", name + ".ico")).info["sizes"]}, name)
        for f in ("icon-180.png", "mask-192.png", "mask-512.png"):       # a phone cuts these itself: no clear corners
            self.assertEqual(Image.open(os.path.join(ROOT, "native", "core", "phone", f)).mode, "RGB", f)
        self.assertEqual(Image.open(os.path.join(ROOT, "docs", "brand", "social-preview.png")).size, (1280, 640))
        for l in ("en", "fa"):
            self.assertEqual(Image.open(os.path.join(ROOT, "docs", "assets", "og-%s.png" % l)).size, (1200, 630))

    def test_the_mark_beside_the_clock_reads_on_both_taskbars(self):
        from PIL import Image
        for name, bar in (("tray_dark", 28), ("tray_light", 238)):
            for n in (16, 20, 24, 32):
                im = Image.open(os.path.join(ROOT, "assets", name + ".ico"))
                im.size = (n, n)
                im = im.convert("RGBA")
                got = [round(p[0] * p[3] / 255 + bar * (1 - p[3] / 255)) for p in im.getdata()]
                self.assertGreater(sum(abs(v - bar) > 150 for v in got) / n / n, 0.3, "%s %d: too pale" % (name, n))
                col = [im.getpixel((x, n - 4))[3] for x in range(3)]        # the straight left side: full, not half
                self.assertGreater(min(col[:1 if n < 20 else 2]), 240, "%s %d: its edge is not on a pixel" % (name, n))

    def test_small_sizes_use_the_small_master(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import make_logo as m
        self.assertEqual([m.of("logo", n) == m.master("logo-small") for n in (16, 20, 24, 32, 48)], [True] * 3 + [False] * 2)
        self.assertEqual([len(m.numbers(x)["pts"]) for x in (True, False)], [6, 7])
        for f in (("docs", "index.html"), ("docs", "fa", "index.html"), ("docs", "404.html")):
            self.assertRegex(rd(*f), r'rel="icon" href="[^"]*lmonitor-logo-small\.svg"')

    def test_the_programs_carry_it(self):
        rc, core, bat = rd("tools", "build_core.py"), rd("native", "core", "core.cpp"), rd("scripts", "build_app.bat")
        for f in ("tray_dark.ico", "tray_light.ico"):
            self.assertIn(f, rc)
            self.assertIn(f, bat)
        self.assertIn("SystemUsesLightTheme", core)
        self.assertIn("ImmersiveColorSet", core)
        ico = open(os.path.join(ROOT, "assets", "Lmonitor.ico"), "rb").read()          # the pictures themselves, inside each built program (LmonitorSensors.exe had none)
        for exe in (("native", "core", "LmonitorCore.exe"), ("native", "helper", "LmonitorSensors.exe")):
            f = os.path.join(ROOT, *exe)
            if os.path.exists(f):
                size, at = (int.from_bytes(ico[14 + i:18 + i], "little") for i in (0, 4))
                self.assertIn(ico[at:at + size], open(f, "rb").read(), exe[-1])
        self.assertIn("ChangesAssociations=yes", rd("installer", "Lmonitor.iss"))

    def test_phone_and_site(self):
        h, page = rd("native", "core", "phone.h"), rd("native", "core", "phone", "index.html")
        m = json.loads(rd("native", "core", "phone", "manifest.json"))
        self.assertEqual({i["purpose"] for i in m["icons"]}, {"any", "maskable"})
        for i in m["icons"]:
            self.assertIn('"%s", "image/png"' % i["src"], h)
        for s in re.findall(r'href="(/[^"]+)"', page):
            self.assertIn('{"%s"' % s, h)
        for i in json.loads(rd("docs", "site.webmanifest"))["icons"]:
            self.assertTrue(os.path.exists(os.path.join(ROOT, "docs", *i["src"].split("/"))), i["src"])

    def test_nothing_of_the_old_one(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, "docs", "brand", "lmonitor-mark-small.svg")))
        old = re.compile(r"mark-small|M96,86 V164|M78,62 V178|#17222E|A8\.4 8\.4|A4\.4 4\.4")
        for d, _s, files in os.walk(ROOT):
            if re.search(r"[\\/](\.git|_\w+|archive|third_party|node_modules|\.claude|reference|design|history)([\\/]|$)", d[len(ROOT):]):
                continue
            for f in files:
                if f.endswith((".py", ".svg", ".html", ".md", ".qml", ".js", ".h", ".cpp", ".iss", ".bat", ".json", ".rc")) and f != "test_phase131.py":
                    with open(os.path.join(d, f), encoding="utf-8", errors="ignore") as t:
                        self.assertIsNone(old.search(t.read()), os.path.join(d, f))


if __name__ == "__main__":
    unittest.main(verbosity=0)
