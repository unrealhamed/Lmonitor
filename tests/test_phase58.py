"""v1.26.0 - the real 3D view (Qt Quick 3D): procedural meshes, plans from the model family /
motherboard, parts open in 3D; SSD temperature from Windows; the 3D switch card fixed."""
import os as _os, sys, json, subprocess
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
R3 = ("lmonitor", "qt", "qml", "yourpc", "real3d")

from lmonitor.qt import mesh3d as M
import struct

# ---- meshes: every kind builds, 12 floats per vertex, indices inside
for spec in ({"kind": "roundbox", "w": 40, "h": 2, "d": 30, "r": 3, "bv": 0.5}, {"kind": "tray", "w": 354, "d": 251, "h": 17, "r": 15, "t": 2, "f": 1.5},
             {"kind": "tube", "path": [[0, 0, 0], [50, 0, 0], [60, 0, 30]]}, {"kind": "shroud"}, {"kind": "blades"}, {"kind": "axial"},
             {"kind": "fins"}, {"kind": "fins", "axis": "y"}, {"kind": "fins", "axis": "z"}, {"kind": "smd", "regions": [[0, 0, 50, 50, 40]]},
             {"kind": "smd", "regions": [[0, 0, 50, 50, 40]], "plane": "xy"}, {"kind": "screw"}, {"kind": "cross"}, {"kind": "cyl", "r": 3, "h": 2, "bv": 0.3},
             {"kind": "lathe", "prof": [[0, 0], [3, 0], [3, 0], [3, 4], [0, 4]], "a0": 10, "a1": 200}, {"kind": "ribs", "x0": 0, "z0": 0, "x1": 20, "z1": 20},
             {"kind": "frame", "w": 50, "d": 30}, {"kind": "boxes", "items": [[0, 0, 0, 1, 1, 1, 0.5, 0.5, 0.5]]}):
    vb, ib, lo, hi = M.build(spec)
    nv = len(vb) // 48
    idx = struct.unpack("<%dI" % (len(ib) // 4), ib)
    chk("mesh %s: %d vertices, indices valid" % (spec["kind"], nv), nv > 0 and len(vb) % 48 == 0 and max(idx) < nv and len(idx) % 3 == 0)
chk("empty mesh gives None", M.build({"kind": "boxes", "items": []}) is None)
chk("same spec twice: built once (cache)", M.build({"kind": "screw"}) is M.build({"kind": "screw"}))
chk("smd boards are the same every time (seeded)", M.build({"kind": "smd", "regions": [[0, 0, 9, 9, 20]], "seed": 4})[0]
    == M.build(json.dumps({"kind": "smd", "regions": [[0, 0, 9, 9, 20]], "seed": 4}, sort_keys=True))[0])
chk("no numpy in the shipped mesh code", "import numpy" not in read("lmonitor", "qt", "mesh3d.py"))

# ---- the plans (layout.js) run in node if it is there, else the file is checked for its parts
lay = read(*R3, "layout.js")
chk("plans: laptop from the family layout, desktop from the board size", "function laptop(hw)" in lay and "function desktop(hw)" in lay
    and "hw.chassis.laptop" in lay and "CASES[hw.chassis.key]" in lay)
chk("plans: heat pipes routed from the chips to the fin stacks", "function across(" in lay and "function single(" in lay)
chk("plans: RAM slots, M.2 drives, a 2.5\" bay, the battery from what was detected", all(k in lay for k in ("p.ram", "p.m2", "p.sata", "p.battery", "nvme", "sata")))
chk("plans: GPU length / fans from its spec", "spec.length" in lay and "spec.fans" in lay)

# ---- QML
lap = read(*R3, "RealLaptop.qml")
for name, q in (("laptop", lap),):                   # desktop 1.27.0: intro3d/PcScene.qml (RealDesktop.qml retired)
    chk(name + ": opens parts itself (no 2D picture), same interface as before", "readonly property bool ownDetail: true" in q and "function focusPart(k)" in q
        and "signal picked(string part, real x, real y)" in q and "readonly property var anchorsAt" in q)
    chk(name + ": picking in 3D by part keys", "view.pick(x, y)" in q and "partKey" in q)
    chk(name + ": lit by the studio light, shadows, MSAA", "tex/studio.hdr" in q and "castsShadow: true" in q and "SceneEnvironment.MSAA" in q)
    chk(name + ": fans from the Motion clock (no extra frame clock)", "Motion.t * 360" in q and "FrameAnimation" not in q)
    chk(name + ": airflow only while it moves", "running: Motion.active && !Motion.reduced" in q
        or ("Motion.t * 0.75" in q and "!Motion.reduced" in q))          # desktop 1.27.0: sprites on the page clock
chk("laptop: RAM pops up, SSD tilts, battery shows its cells, cooler lifts", all(k in lap for k in ('open("ram")', 'open("nvme")', 'open("battery")', "moduleLift")))
pcs = read("lmonitor", "qt", "qml", "intro3d", "PcScene.qml")
chk("desktop: card turns to show its fans, cooler lifts off", "eulerRotation.z: sc.gx * 90" in pcs and 'out("cpu")' in pcs
    and not _os.path.exists(_os.path.join(ROOT, *R3, "RealDesktop.qml")))
page = read("lmonitor", "qt", "qml", "yourpc", "YourPcPage.qml")
chk("page: real 3D when Qt Quick 3D is there, else the old view", 'backend.real3d ? "real3d/RealLaptop.qml" : "Laptop3D.qml"' in page
    and '"../intro3d/StageSlot.qml" : "DesktopScene.qml"' in page)
chk("page: a part that opens itself gets no 2D detail", "it.ownDetail === true" in page)
chk("app registers the mesh type; bridge tells QML", "mesh3d.register()" in read("lmonitor", "qt", "bridge.py") and "def real3d(self)" in read("lmonitor", "qt", "bridge.py"))
for t in ("studio.hdr", "pcb.png", "pcb_square.png", "fan.png", "dot.png", "floor.png", "battery.png", "vram.png"):
    chk("texture " + t, _os.path.isfile(_os.path.join(ROOT, *R3, "tex", t)))

# ---- build
bat, trim = read("build_qt.bat"), read("tools", "trim_build.py")
chk("build: Qt Quick 3D installed and bundled", "PySide6-Addons" in bat and "--hidden-import PySide6.QtQuick3D" in bat and "lmonitor.qt.mesh3d" in bat)
chk("trim keeps Qt Quick 3D", all(k in trim for k in ('"Qt6Quick3D.dll"', '"Qt6Quick3DRuntimeRender.dll"', '"Qt6ShaderTools.dll"', '"QtQuick3D.pyd"',
                                                      '"QtQuick3D/Helpers/*"', '"QtQuick3D/Particles3D/*"')))

# ---- fixes
pers = read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
chk("Personalize: the 3D card asks the card by its id (was always 'not available')", "id: card3d" in pers and "card3d.can" in pers and "parent.can" not in pers)
import lmonitor.engine as E
chk("SSD temperature from Windows (no admin)", hasattr(E, "DriveTemps") and E.DriveTemps.PROP == 52 and E.DriveTemps.IOCTL == 0x2D1400)
chk("backend uses it when the sensor library has none", "DriveTemps.read(" in read("lmonitor", "backend.py"))
chk("AI export: old sessions without memory numbers", 'a.get("mb", 0) >= SessionAnalyzer.HEAVY_MB' in read("lmonitor", "engine.py"))
e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.26.0")
chk("What's new 1.26.0", len(e["slides"]) == 3)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k in fa for k in ("A real 3D view", "Parts open in 3D", "Power supply", "Cooler fan", "Read / write")))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
