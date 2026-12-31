"""1.47.0, Settings > Phone: "Remove access" while a code is on the screen (the list was made anew every second, the question was gone before the "Yes"),
and the help for a public network. Run on another desktop (tools/desk.py). LMONITOR_WINDOW = the C++ window; SHOTS = a folder for pictures."""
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
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tests", "ui_smoke")]
import smoke
from test_phase138 import CORE, hidden

rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()


class Texts(unittest.TestCase):
    def test_both_languages(self):
        fa = rd("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
        page = rd("lmonitor", "qt", "qml", "pages", "PhonePage.qml")
        for t in re.findall(r'Tr\.t\("((?:[^"\\\\]|\\\\.)*)"\)', page):
            self.assertIn('"%s":' % t, fa)


def find(name, what):
    """The first item with this name that can be seen, and something about it."""
    return ("(function(){function f(i){if(!i||!i.visible)return null;if(i.objectName===%r)return i;var c=i.children||[];for(var k=0;k<c.length;++k){var r=f(c[k]);if(r)return r}return null}"
            "var o=f(contentItem);return o?JSON.stringify(%s):'null'})()" % (name, what))


@unittest.skipUnless(hidden() and os.path.exists(CORE), "shows a window: tools/desk.py")
class Page(unittest.TestCase):
    def open(self, net="private", phones=2, **sets):
        self.d = tempfile.mkdtemp(prefix="lm_phone_page_")
        self.f = os.path.join(self.d, "Lmonitor")
        os.makedirs(self.f)
        ver = re.search(r'VERSION = "([^"]+)"', rd("lmonitor", "engine", "appinfo.py")).group(1)
        self.put("settings.json", dict({"on": False, "hud_on": False, "phone_on": True, "language": "en", "intro": "off", "err_offer": False, "safe_mode": "off", "welcomed": True,
                                        "seen_version": ver, "scan_ver": ver, "intro_version": ver}, **sets))
        self.put("phones.json", {"phones": [{"id": "%016x" % (i + 1), "key": "%064x" % (i + 7), "added": 1, "seen": time.time() - 90000 * (i + 1), "name": "Phone %d" % (i + 1)} for i in range(phones)]})
        self.put("phone_net.txt", {"net": net})
        self.p = subprocess.Popen([CORE, "/quiet", "/data", self.d, "/window", subprocess.list2cmdline(smoke.window("--window"))], creationflags=0x08000000)
        self.addCleanup(self.end)
        self.w = smoke.Window(self.d)
        self.w.proc = self.p
        t = time.time()
        while time.time() - t < 25:
            try:
                if self.w.js("!!backend.dashboard") is True:
                    break
            except Exception:                    # noqa: BLE001 - it is still opening
                time.sleep(.3)
        time.sleep(1.5)
        self.w.send("page Phone")
        time.sleep(3)

    def end(self):
        subprocess.run([CORE, "/quit", "/data", self.d], creationflags=0x08000000, timeout=15)
        self.p.wait(15)
        time.sleep(1)
        shutil.rmtree(self.d, ignore_errors=True)

    def put(self, name, d):
        with open(os.path.join(self.f, name), "w", encoding="utf-8") as f:
            json.dump(d, f)

    def ask(self, name, what):
        return json.loads(self.w.js(find(name, what)))

    def shot(self, name):
        if os.environ.get("SHOTS"):
            self.w.send("shot " + os.path.join(os.environ["SHOTS"], name + ".png").replace("\\", "/"))

    def click(self, name, last=False):
        x, y = self.ask(name, "(function(){var p=o.mapToItem(null,%s,o.height/2);return [p.x,p.y]})()" % ("o.width*0.75" if last else "o.width/2"))
        self.w.send("click %d %d" % (x, y))

    def test_remove(self):
        self.open()
        self.w.js("backend.phone.newCode()")
        time.sleep(1.5)
        self.assertTrue(self.w.js("!!backend.phone.state.code"), "the code is on the screen")
        self.click("phoneRemove")
        time.sleep(3.2)                          # the countdown of the code has moved on three times
        self.assertIs(self.ask("phoneRemove", "o.asking"), True, "the question is still there")
        self.shot("remove")
        x, y = self.ask("phoneRemove", "(function(){var r=o.children[1],b=r.children[1],p=b.mapToItem(null,b.width/2,b.height/2);return [p.x,p.y]})()")
        self.w.send("click %d %d" % (x, y))
        time.sleep(2.5)
        left = json.load(open(os.path.join(self.f, "phones.json"), encoding="utf-8"))["phones"]
        self.assertEqual([p["name"] for p in left], ["Phone 2"], "one question, one Yes: the phone is gone")
        self.assertEqual(self.ask("phoneRow", "o.title"), "\u2068Phone 2\u2069")
        self.assertEqual(self.w.errors(), "")

    def test_public(self):
        for lang, mode in (("en", "dark"), ("fa", "light")):
            self.open(net="public", phones=0, language=lang, ui_mode=mode)
            self.assertGreater(self.ask("phonePrivate", "o.height"), 100)
            self.shot("public_" + lang)
            self.put("phone_net.txt", {"net": "private"})
            self.assertEqual(self.w.errors(), "")
            self.doCleanups()


if __name__ == "__main__":
    unittest.main(verbosity=2)
