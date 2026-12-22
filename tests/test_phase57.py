"""v1.25.0 - the launch intro: full / short / off, skipped in the tray or without Windows
animations, the brand read instantly, the handoff to the unchanged Home page."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
I = ("lmonitor", "qt", "qml", "intro")

import lmonitor.engine as E
from lmonitor.hardware import intro_info as ii

# ---- setting
chk("intro is short by default", E.Settings.DEFAULTS["intro"] == "short" and "intro" in E.Settings.EXTRA_KEYS)
chk("intro: only full / short / off", E.Settings._clean(dict(E.Settings.DEFAULTS, intro="loud"))["intro"] == "short"
    and E.Settings._clean(dict(E.Settings.DEFAULTS, intro="off"))["intro"] == "off")

# ---- brand names
for raw, want in (("ASUSTeK COMPUTER INC.", "ASUS"), ("LENOVO", "LENOVO"), ("HP", "HP"), ("Hewlett-Packard", "HP"),
                  ("Micro-Star International Co., Ltd.", "MSI"), ("Dell Inc.", "DELL"), ("System manufacturer", ""),
                  ("To Be Filled By O.E.M.", ""), ("Gigabyte Technology Co., Ltd.", "GIGABYTE")):
    chk("brand %r -> %r" % (raw, want), ii.brand(raw) == want)
chk("family strips the brand and the _suffix", ii.family("ASUS TUF Gaming F15", "FX507ZI4_FX507ZI", "ASUS") == "TUF Gaming F15"
    and ii.family("", "FX507ZI4_FX507ZI", "ASUS") == "FX507ZI4")
info = ii.read("NVIDIA GeForce RTX 4070 Laptop GPU")
chk("read() gives every field", all(k in info for k in ("brand", "family", "model", "cpu", "gpu", "laptop")))
chk("GPU name shortened", info["gpu"] == "RTX 4070" and info["laptop"] is True)


# ---- the plan
import lmonitor.backend as BK
class B:
    gpu = type("G", (), {"display_name": lambda self: "RTX"})()
    anim = True
    def windows_animations(self): return self.anim
    intro_plan = BK.Backend.intro_plan
    intro_played = BK.Backend.intro_played
class S(dict):
    saved = 0
    def save(self): self.saved += 1
b = B()
b.settings = S(intro="short", intro_version="")
chk("on (any value but off): the intro plays at every start (1.27.0)", b.intro_plan()["mode"] == "full")
b.intro_played("full")
chk("after it the version is still saved", b.settings["intro_version"] == E.AppInfo.VERSION and b.settings.saved == 1)
chk("still full at the next start", b.intro_plan()["mode"] == "full")
chk("started in the tray: none", b.intro_plan(True)["mode"] == "none")
b.settings["intro"] = "off"
chk("off: none", b.intro_plan()["mode"] == "none")
b.settings["intro"] = "full"
chk("full: always full", b.intro_plan()["mode"] == "full")
b.anim = False
chk("Windows animations off: none", b.intro_plan()["mode"] == "none")
chk("bridge decides once, tray start from --startup", '"--startup" in sys.argv' in read("lmonitor", "qt", "bridge.py"))

# ---- QML: the 1.25 intro files were replaced by intro3d/ in 1.27.0 (tests/test_phase59.py)
main = read("lmonitor", "qt", "qml", "Main.qml")
chk("Main: What's new waits for the intro", "&& !introOn" in main)
chk("Main: sidebar slides in at the handoff", "win.sideIn" in main and "function introHandoff()" in main)
page = read("lmonitor", "qt", "qml", "yourpc", "YourPcPage.qml")
chk("Home: waits for the handoff", "introHolding === true" in page and "function handoffEntrance()" in page)
lp = read("lmonitor", "qt", "qml", "yourpc", "LivePanel.qml")
chk("panel: rows 70 ms apart, numbers count up 0.9 s", "function entrance()" in lp and "i * 0.07" in lp and "duration: 900" in lp)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts", '"Found: "' in fa)
e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.25.0")
chk("What's new 1.25.0 with its art", e["slides"][0]["art"] == "intro" and 'art.kind === "intro"' in read("lmonitor", "qt", "qml", "components", "WhatsNewArt.qml"))
chk("version 1.25.0 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 25, 0))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
