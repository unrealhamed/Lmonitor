"""v1.24.0 - 3D view (off by default), shaped like the model family / motherboard size, design M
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
from lmonitor import hardware_layout as hl

# ---- setting: off by default, only true when chosen
chk("3D view off by default", E.Settings.DEFAULTS["view3d"] is False and "view3d" in E.Settings.EXTRA_KEYS)
chk("3D view: only True counts", E.Settings._clean(dict(E.Settings.DEFAULTS, view3d="yes"))["view3d"] is False
    and E.Settings._clean(dict(E.Settings.DEFAULTS, view3d=True))["view3d"] is True)
pers = read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
chk("Personalize has the 3D view switch (not with the software renderer)", 'backend.setSetting("view3d", v)' in pers and "GraphicsInfo.Software" in pers)
page = read(*Q, "YourPcPage.qml")
chk("the page picks 3D only when chosen and drawable", "cfg.view3d === true && GraphicsInfo.api !== GraphicsInfo.Software" in page
    and '"Laptop3D.qml"' in page and '"../intro3d/StageSlot.qml"' in page)      # desktop 1.27.0: the intro's PC scene
chk("3D: shapes use the renderer that works in perspective", 'target: Motion; property: "plainShapes"' in page
    and "Motion.plainShapes" in read(*Q, "parts", "Sketch.qml"))

# ---- the shape from the model / the motherboard
t = hl.load_chassis()
chk("layout table loads", "asus-tuf-f15" in t["laptop"] and "atx" in t["desktop"])
chk("ASUS TUF Gaming F15 -> its family layout", hl.chassis("laptop", "ASUS TUF Gaming F15", "ASUS TUF Gaming F15 FX507ZI4_FX507ZI", 2)[0] == "asus-tuf-f15")
chk("ROG Strix SCAR -> three fans", hl.chassis("laptop", "ROG Strix SCAR 16", "G634JY", None)[0] == "three-fan")
chk("unknown laptop, 1 fan reported -> one-fan", hl.chassis("laptop", "", "Some Laptop 14", 1)[0] == "one-fan")
chk("unknown laptop -> common two-fan", hl.chassis("laptop", "", "Some Laptop 15", None)[0] == "two-fan")
chk("desktop: no laptop layout", hl.chassis("desktop", "", "", None) == (None, None))
for name, size in (("B650M AORUS ELITE", "matx"), ("TUF GAMING B550M-PLUS", "matx"), ("B760I AORUS PRO", "itx"),
                   ("ROG STRIX X670E-I GAMING", "itx"), ("PRIME Z790-P", "atx"), ("MAG B550 TOMAHAWK", "atx")):
    chk("board size %s -> %s" % (name, size), hl.board_size(name) == size)
L = hl.build({"chassis": [10], "sys": [{"Manufacturer": "ASUSTeK", "Model": "ASUS TUF Gaming F15 FX507ZI4", "SystemFamily": "ASUS TUF Gaming F15"}],
              "board": [{"Product": "FX507ZI4"}], "ram": [], "cpu": []}, None, None, None, False)
chk("layout carries the model and the chosen shape", L["system"]["family"] == "ASUS TUF Gaming F15" and L["chassis"]["key"] == "asus-tuf-f15"
    and L["chassis"]["laptop"]["fans"])
chk("the layout table is in the build", "lmonitor\\data;lmonitor\\data" in read("build_qt.bat"))

# ---- 3D math (the same formulas as m3d.js)
m3 = read(*Q, "m3d.js")
chk("perspective with depth flattened (no clipping), camera, picking",
    "function persp(d, cx, cy)" in m3 and "0, 0, 0, 0, 0, 0, -1 / d, 1" in m3 and "function inPoly" in m3 and "function cameraTower" in m3)
lap = read(*Q, "Laptop3D.qml")
chk("3D laptop: cover lifts off, scan, take apart, drag / wheel / double-click", all(k in lap for k in
    ('property real cover', 'property real scan', 'property real apart', 'onWheel', 'onDoubleClicked', 'function focusPart(k)')))
chk("3D laptop uses the family layout", "hw.chassis && hw.chassis.laptop" in lap and "the usual layout of this model family" in lap)
# 1.27.0: the desktop's 3D view is intro3d/PcScene.qml (the old Desktop3D.qml is retired)
chk("3D tower retired for the one PC model", not _os.path.exists(_os.path.join(ROOT, *Q, "Desktop3D.qml")))
chk("3D picking is done on the screen (no item mapping through perspective)", "function partAt(px, py)" in lap)

# ---- design M cards
lp = read(*Q, "LivePanel.qml")
chk("design M: name + model, readings, big load, a plain line", "fillTop: 0" in lp and "F.join([uc.name, uc.model])" in lp)
chk("the last-session card only when it fits", "colA.height + colB.height + 8 + height <= lp.height" in lp)

e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.24.0")
chk("What's new 1.24.0", len(e["slides"]) == 3 and e["slides"][0]["art"] == "exploded")
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k in fa for k in ("3D view", "Take apart", "Put together", "Layout: ", "Your PC in 3D")))
chk("version 1.24.0 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 24, 0))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
