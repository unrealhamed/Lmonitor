"""v1.24.0 (3D parts removed in 1.28.0) - shaped like the model family / motherboard size, design M
cards, storage row, CPU <-> GPU inside the laptop picture."""
import os as _os, sys, json
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml", "yourpc")

import lmonitor.engine as E
from lmonitor.hardware import hardware_layout as hl

# ---- 1.28.0: the 3D view was removed (setting, switch, page path)
chk("no 3D view setting any more", "view3d" not in E.Settings.DEFAULTS and "view3d" not in E.Settings.EXTRA_KEYS
    and "view3d" not in E.Settings._clean(dict(E.Settings.DEFAULTS, view3d=True)))
pers = read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
chk("Personalize has no 3D view switch", "view3d" not in pers and "3D view" not in pers)
page = read(*Q, "YourPcPage.qml")
chk("the page draws the 2D pictures only", 'source: page.laptop ? "LaptopScene.qml" : "DesktopScene.qml"' in page and "view3d" not in page)
chk("no perspective switch for shapes", "plainShapes" not in read(*Q, "parts", "Sketch.qml") and "plainShapes" not in read("lmonitor", "qt", "qml", "Lmonitor", "Motion.qml"))

# ---- the shape from the model / the motherboard
t = hl.load_chassis()
chk("layout table loads", "asus-tuf-f15" in t["laptop"] and "atx" in t["desktop"])
I = hl._ident
chk("ASUS TUF Gaming F15 -> its family layout", hl.chassis("laptop", I("ASUSTeK", "ASUS TUF Gaming F15", "ASUS TUF Gaming F15 FX507ZI4_FX507ZI"), 2)[0] == "asus-tuf-f15")
chk("1.40.2: a model with no teardown layout -> the neutral drawing", hl.chassis("laptop", I("ASUSTeK", "ROG Strix SCAR 16", "G634JY"), None)[0] == "neutral")
chk("unknown laptop, 1 fan reported -> neutral, 'reported'", hl.chassis("laptop", I("Acme", "Some Laptop 14"), 1)[:3:2] == ("neutral", "reported"))
chk("unknown laptop with a graphics card -> neutral, no guessed fans", hl.chassis("laptop", I("Acme", "Some Laptop 15"), None, True)[:3:2] == ("neutral", "estimate"))
chk("desktop: no laptop layout", hl.chassis("desktop", "", None) == (None, None, None, None))
for name, size in (("B650M AORUS ELITE", "matx"), ("TUF GAMING B550M-PLUS", "matx"), ("B760I AORUS PRO", "itx"),
                   ("ROG STRIX X670E-I GAMING", "itx"), ("PRIME Z790-P", "atx"), ("MAG B550 TOMAHAWK", "atx")):
    chk("board size %s -> %s" % (name, size), hl.board_size(name) == size)
L = hl.build({"chassis": [10], "sys": [{"Manufacturer": "ASUSTeK", "Model": "ASUS TUF Gaming F15 FX507ZI4", "SystemFamily": "ASUS TUF Gaming F15"}],
              "board": [{"Product": "FX507ZI4"}], "ram": [], "cpu": []}, None, None, None, False)
chk("layout carries the model and the chosen shape", L["system"]["family"] == "ASUS TUF Gaming F15" and L["chassis"]["key"] == "asus-tuf-f15"
    and L["chassis"]["laptop"]["fans"])
chk("the layout table is in the build", "lmonitor\\data;lmonitor\\data" in read("scripts", "build_app.bat"))

# ---- 1.28.0: the pseudo-3D views are gone too
for f in ("m3d.js", "Laptop3D.qml", "Desktop3D.qml", "parts3d", "real3d"):
    chk("removed: yourpc/" + f, not _os.path.exists(_os.path.join(ROOT, *Q, f)))

# ---- design M cards
lp = read(*Q, "LivePanel.qml")
chk("design M: name + model, readings, big load, a plain line", "fillTop: 0" in lp and "text: uc.model" in lp and "text: uc.name" in lp)
chk("the panel scrolls when it does not fit; the last session only when there is one", "contentHeight > height" in lp and "visible: lp.last !== null" in lp)

e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.24.0")
chk("What's new 1.24.0 (its 3D slide removed in 1.41.0)", len(e["slides"]) == 2 and not any("3D" in x["title"] for x in e["slides"]))
chk("no retired 3D slide is kept anywhere", not any(x.get("gone") or "3D" in x["title"] for w in E.WhatsNew.ENTRIES for x in w["slides"]))
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k in fa for k in ("Drawing: ", "Shaped like your model")) and '"Your PC in 3D":' not in fa)
chk("version 1.24.0 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 24, 0))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
