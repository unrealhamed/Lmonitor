"""v1.28.0 - the 3D view removed; Disk / Network colours and the network details; the laptop drawing
follows the model's cooling layout (and says how sure it is); the power supply as a real part
(SMBIOS type 39 / a PSU that reports itself, else "not detectable"); the desktop map redesigned
around the motherboard; the desktop start animation in 2D; lighter clocks."""
import os as _os, sys, json, struct
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
def exists(*p): return _os.path.exists(_os.path.join(ROOT, *p))
Q = ("lmonitor", "qt", "qml")
import lmonitor.engine as E
from lmonitor.hardware import hardware_layout as hl, hw_ident

# ---- 1. the 3D view is gone, not hidden
for p in (("lmonitor", "qt", "qml", "intro3d"), ("lmonitor", "qt", "qml", "yourpc", "real3d"), ("lmonitor", "qt", "qml", "yourpc", "parts3d"),
          ("lmonitor", "qt", "qml", "yourpc", "Laptop3D.qml"), ("lmonitor", "qt", "qml", "yourpc", "m3d.js"),
          ("lmonitor", "qt", "intro3d.py"), ("lmonitor", "qt", "intro3d_pc.py"), ("lmonitor", "qt", "mesh3d.py"), ("tools", "make_3d_assets.py")):
    chk("removed: " + "/".join(p), not exists(*p))
bat, trim = read("scripts", "build_app.bat"), read("tools", "trim_build.py")
chk("build: no Qt Quick 3D imports", "QtQuick3D" not in bat and "mesh3d" not in bat and "intro3d" not in bat)
chk("trim: no Quick 3D / shader compiler kept, only the QML modules Lmonitor imports", "Quick3D" not in trim and "Qt6ShaderTools" not in trim
    and '"*.qmltypes"' not in trim and "QtQuick/Shapes/*.qmltypes" in trim)
qml = ""
for d, _, fs in _os.walk(_os.path.join(ROOT, *Q)):
    for f in fs:
        if f.endswith((".qml", ".js")):
            qml += open(_os.path.join(d, f), encoding="utf-8").read()
chk("no QML imports Qt Quick 3D, no 3D setting is read", "import QtQuick3D" not in qml and "view3d" not in qml and "real3dOk" not in qml)
chk("an old settings file's 3D switch is dropped", "view3d" not in E.Settings._clean(dict(E.Settings.DEFAULTS, view3d=True)))
# 1.41.1: the laptop's screen boots Lmonitor (logo, name, loading line) - no picture of one laptop's Home any more
chk("the 2D intro owns its overlay and helpers", all(exists(*Q, "intro2d", f) for f in ("IntroOverlay2D.qml", "ease.js"))
    and not exists(*Q, "intro2d", "screen_dark_fa.png") and '"../Lmonitor/logo.png"' in read(*Q, "intro2d", "Intro2D.qml"))

# ---- 2. Disk / Network colours, the network details
tok = read(*Q, "Lmonitor", "Tokens.qml")
lp = read(*Q, "yourpc", "LivePanel.qml")
chk("in = teal, out = amber, light and dark", "readonly property color ypIn: light ?" in tok and "readonly property color ypOut: light ?" in tok)
chk("the network row uses them (the disk is on the drawing, 1.41.1) (no purple / blue left there)", lp.count("Io { objectName: \"homeNet\"; a:") == 1 and "Tokens.ypWrite" not in lp.split("component Io")[1])
chk("the Network row opens the Network usage page", 'goTo("Network usage")' in lp)
nu = read(*Q, "pages", "NetUsagePage.qml")
chk("network page: live speeds, last minute, adapter, link speed, since start-up, today (IPv4 is on Hardware)",
    all(k in nu for k in ("id: liveCard", "LiveTrace", '"net_up"', "page.n.adapter", "page.n.link", '"Since start-up"', "page.d.dayName")))
be = read("lmonitor", "backend.py")
chk("backend: upload history, today split, IPv4 (read every 30 s)", "def _net_details(" in be and '"hist_up"' in be and '"ipv4"' in be and "now_t - x[0] > 30" in be)

# ---- 3. laptop: the model's cooling layout, and how sure it is
tab = hl.load_chassis()
lap = tab["laptop"]
chk("layouts: one, two, three fans, a model family, a mirrored one", all(k in lap for k in ("one-fan", "one-fan-left", "two-fan", "three-fan", "asus-tuf-f15")))
for k in ("one-fan", "two-fan", "three-fan", "asus-tuf-f15"):
    t = lap[k]
    chk("layout %s: fans, fins, pipes for both cases, chips, battery" % k, t["fans"] and t["fins"] and t["pipes"] and t["pipes_igpu"] and t["cpu"] and t["battery"])
I = hl._ident
key, t, lvl, name = hl.chassis("laptop", I("LENOVO", "", "82JU", "Legion 5 15ACH6H"), None, True)
chk("Lenovo: the readable name is in Version (Model is a type code)", (key, lvl) == ("lenovo-legion-5-2021", "family") and "Legion" in name)
chk("a family's fan count gives way to what the laptop reports", hl.chassis("laptop", I("ASUSTeK", "X540LJ"), 2)[:3:2] == ("neutral", "reported"))
chk("thin laptop family: its one-fan layout", hl.chassis("laptop", I("ASUSTeK", "VivoBook_ASUSLaptop X515EP_X515EP"), None, False)[:3:2] == ("asus-vivobook-15-x515", "family"))
chk("nothing known: a guess, and marked as one", hl.chassis("laptop", I("Acme", "Book"), None, False)[2] == "estimate")
m = hl._template(lap, "one-fan-left")
chk("mirrored layout: fan and pipes flipped (x -> 600 - x)", m["fans"][0][0] == 600 - lap["one-fan"]["fans"][0][0] and m["pipes"][0].startswith("M270,144"))
chk("inventory reads SKU and the product version too", "SystemSKUNumber" in hl.SCRIPT and "Win32_ComputerSystemProduct" in hl.SCRIPT)
ls = read(*Q, "yourpc", "LaptopScene.qml")
chk("2D laptop drawn from the layout (fans / pipes / chips / battery)", "model: sc.fanList" in ls and "lay.pipes" in ls and "sc.cpuR[0]" in ls and "sc.batR[0]" in ls)
chk("the drawing says how sure it is", "This drawing shows the usual layout of this laptop model. It was not drawn from your own device." in ls and "their places are a guess" in ls and "the places of the fans (?) are not sure" in ls)

# ---- 4. the power supply: real sources only
def smbios(*structs):
    out = b""
    for t, fmt, strs in structs:
        out += bytes([t, len(fmt) + 4, 0, 0]) + fmt + b"".join(s.encode() + b"\0" for s in strs) + (b"\0" if strs else b"\0\0")
    return out + bytes([127, 4, 0, 0]) + b"\0\0"
t39 = bytes([1, 1, 2, 3, 0, 0, 4, 0]) + struct.pack("<HH", 850, 0)            # unit group, location, name, maker, serial, asset, model, rev, watts
raw = smbios((1, bytes([1, 2, 0, 0]), ["Maker", "PC"]), (39, t39, ["PSU1", "Main", "Seasonic", "FOCUS GX-850"]))
chk("SMBIOS type 39: maker, model, rated watts", hw_ident.smbios_psus(raw) == [{"maker": "Seasonic", "model": "FOCUS GX-850", "name": "Main", "watts": 850}])
t39u = bytes([1, 1, 2, 3, 0, 0, 4, 0]) + struct.pack("<HH", 0x8000, 0)
chk("SMBIOS: placeholder texts and unknown watts are 'not reported'",
    hw_ident.smbios_psus(smbios((39, t39u, ["To Be Filled By O.E.M.", "To Be Filled By O.E.M.", "Default string", "Default string"]))) == [])
chk("the laptop's own firmware table reads without error", isinstance(hw_ident.smbios_psus(), list))
eng = engine_source()
chk("power supplies that report themselves (LibreHardwareMonitor Psu group)", '"IsPsuEnabled"' in eng and 'if kind == "Psu":' in be and "def _psu_reading(" in be)
from lmonitor.backend import Backend
p = Backend._psu_reading(None, "Corsair HX1000i", "Power", "Power Total", 312.4)
p = Backend._psu_reading(p, "Corsair HX1000i", "Temperature", "Temperature #1", 41.2)
chk("PSU readings: output power, temperature", p["name"] == "Corsair HX1000i" and p["out_w"] == 312 and p["temp"] == 41 and p["in_w"] is None)
pn = read(*Q, "yourpc", "Panel.qml")
psu = pn.split('if (p === "psu") {')[1].split('if (p === "board")')[0]
chk("PSU panel: model or 'not detectable', never the CPU + GPU power", "Model cannot be found out" in psu and "yp.power" not in psu and "cpu.power" not in psu)
ds = read(*Q, "yourpc", "DesktopScene.qml")
chk("desktop map: the PSU is a part with its own name / watts or 'not detectable'", 'name: "Power supply"' in ds and "Model cannot be found out" in ds and "lv.power" not in ds)

# ---- 5. the desktop map
chk("built around the motherboard (a part of its own, with its model)", 'part: "board"' in ds and '"MOTHERBOARD"' in ds and 'if (p === "board")' in pn)
chk("values on the parts, no label column / leader lines", "component Tag" in ds and "LeaderLabel" not in ds)
chk("case fans only as reported (1.28.1: real fan channels, none drawn when none reported)", "caseFans" in ds and "the motherboard says nothing about them" in ds)
chk("every part clickable, small ones on top", ds.index('["board", sc.boardB[0]') < ds.index('["cpu", sc.cpuB[0]') < ds.index('[sc.m2Parts[0] || "nvme", sc.m2B[0]'))
page = read(*Q, "yourpc", "YourPcPage.qml")
chk("Home lands the intro on the drawing's own case", "it.caseRect" in page)

# ---- 6. the desktop start animation, in 2D
i2 = read(*Q, "intro2d", "Intro2D.qml")
chk("desktop intro: plain 2D items, no layers / effects / 3D", "id: desk" in i2 and "layer.enabled" not in i2 and "MultiEffect" not in i2 and "QtQuick3D" not in i2)
chk("desktop intro: lands, powers on, glass door on its back hinge, scan, parts apart and back, onto Home",
    all(k in i2 for k in ("readonly property real doorA", "origin.x: root.bw", 'property: "apart"', "dScene.item", "../yourpc/DesktopScene.qml")))
chk("the desktop drawing can move its parts apart", "property real apart: 0" in ds and "ox: -60 * sc.apart" in ds and "property real ox: 0" in read(*Q, "yourpc", "parts", "Part.qml"))

# ---- 7. lighter
chk("Home clock every frame (30 / s on a weak PC); charts 30 / s on a weak PC", "running: m.active && !m.reduced && !m.lowEnd" in read(*Q, "Lmonitor", "Motion.qml")
    and "interval: 33" in read(*Q, "Lmonitor", "Clock.qml"))
chk("no pointer tilt of the drawing", "rotX" not in page)

# ---- version, What's new, Persian
chk("version 1.28.0 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 28, 0))
w = E.WhatsNew.pending("1.23.2", "1.28.0")
chk("What's new: 1.28.0 first; retired 3D slides never shown", w["slides"][0]["title"] == "A clearer desktop map" and not any("3D" in s["title"] for s in w["slides"]))
fa = read(*Q, "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k in fa for k in ("Usage history and details", "IPv4 address", "Model cannot be found out", "Case fans",
                                                     "This drawing shows the usual layout of this laptop model. It was not drawn from your own device.", "A clearer desktop map", "MOTHERBOARD")))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
