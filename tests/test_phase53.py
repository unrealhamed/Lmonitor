"""v1.23.0 - the "Your PC" Home page: drawing, live readings, detail pictures, settings, cost.

- Home shows Your PC by default; Personalize > Home page switches back to Classic.
- Motion: like Windows / full / reduced; everything that moves runs from one capped timer that
  stops when the page is not on screen (no per-frame animation that redraws at 144 Hz).
- Every value on the page is a real reading (None -> "—"); per-core loads from Windows' times."""
import os as _os, sys, glob, re
from collections import namedtuple
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

import lmonitor.engine as E

# ---- settings
cfg = E.Settings._clean(dict(E.Settings.DEFAULTS, home_style="weird", motion="x"))
chk("home style defaults to Your PC", E.Settings.DEFAULTS["home_style"] == "yourpc" and cfg["home_style"] == "yourpc")
chk("motion defaults to Full (1.41.0: two choices)", E.Settings.DEFAULTS["motion"] == "full" and cfg["motion"] == "full")
cfg = E.Settings._clean(dict(E.Settings.DEFAULTS, home_style="classic", motion="reduced"))
chk("classic is kept; the old 'reduced' becomes Power saver", cfg["home_style"] == "classic" and cfg["motion"] == "saver")
chk("the old 'auto' becomes Full", E.Settings._clean(dict(E.Settings.DEFAULTS, motion="auto"))["motion"] == "full")
chk("both are saved", "home_style" in E.Settings.EXTRA_KEYS and "motion" in E.Settings.EXTRA_KEYS)

main = read(*Q, "Main.qml")
# 1.40.0: both are pages of the Home group; the setting picks the one that opens first
chk("Home loads Your PC or Classic", 'src: "yourpc/YourPcPage.qml", group: "home"' in main and 'src: "pages/Dashboard.qml", group: "home"' in main
    and 'property int page: backPage >= 0 ? backPage : classicHome ? 1 : 0' in main)
chk("motion clock only while Home is on screen", 'target: Motion; property: "active"' in main and "win.shown && !backend.covered && win.page === 0" in main)
pers = read(*Q, "pages", "PersonalizePage.qml")
chk("Personalize: Home page switch", 'backend.setSetting("home_style"' in pers)
chk("Personalize: motion choice", 'backend.setSetting("motion"' in pers)

# ---- files of the page
need = ["YourPcPage.qml", "LaptopScene.qml", "DesktopScene.qml", "Panel.qml", "DetailHost.qml", "draw.js", "fmt.js",
        "parts/Fan.qml", "parts/Glow.qml", "parts/LeaderLabel.qml", "parts/Part.qml", "parts/Airflow.qml", "parts/Wind.qml", "parts/Lift.qml", "parts/Level.qml", "parts/Slab.qml", "parts/Still.qml",
        "parts/DLabel.qml", "parts/HeatDash.qml", "parts/Sketch.qml",
        "details/LaptopLift.qml", "details/DesktopLift.qml", "details/RamLift.qml", "details/DriveLift.qml",
        "details/BatteryLift.qml", "details/PsuLift.qml", "details/Opened.qml", "details/LiftTag.qml", "details/FanOpen.qml"]
chk("all page files exist", all(_os.path.exists(_os.path.join(ROOT, *Q, "yourpc", *f.split("/"))) for f in need))
host = read(*Q, "yourpc", "DetailHost.qml")
chk("every detail picture is listed", '["FanOpen"]' in host and 'fans: "FanOpen"' in read(*Q, "yourpc", "YourPcPage.qml"))
page = read(*Q, "yourpc", "YourPcPage.qml")
chk("Esc closes a part", "Keys.onEscapePressed: close()" in page)
_part = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "yourpc", "parts", "Part.qml"), encoding="utf-8").read()
chk("a part under the mouse is drawn as it is, only its glow comes from a picture taken once (user, 2026-12-28)", "layer.enabled" not in _part and "live: false" in _part and "brightness" not in _part)
chk("the zoomed picture is not drawn twice (1.43.0: a live layer asks for every picture again)", "layer.enabled" not in page and page.count("clip: true") >= 2)
chk("no pointer tilt (1.28.0: a perspective redraw on every mouse move)", "rotX" not in page and "tiltHover" not in page)

# ---- cost: no per-frame animations, no endless animators inside the page
mo = read(*Q, "Lmonitor", "Motion.qml")
chk("motion clock: every frame while the page is open, 30/s on a weak PC (1.40.0)", "readonly property bool moving: active && !reduced && !resting" in mo and "Motion.step(" in read(*Q, "Lmonitor", "Clock.qml"))
chk("one beat for the charts and Home (1.43.0)", "property FrameAnimation frames" in read(*Q, "Lmonitor", "Clock.qml"))
loops = []
for f in glob.glob(_os.path.join(ROOT, *Q, "yourpc", "**", "*.qml"), recursive=True):
    s = open(f, encoding="utf-8").read()
    for m in re.finditer(r"loops: Animation\.Infinite", s):
        loops.append(_os.path.basename(f))
chk("no endless animation on the page (the loading text pulses on the page clock since 1.27.0)", loops == [])
chk("reduced motion stops the clock", "moving: active && !reduced && !resting" in mo and "beating: running || Motion.moving" in read(*Q, "Lmonitor", "Clock.qml"))

# ---- honesty
bat = read(*Q, "yourpc", "details", "BatteryLift.qml")
chk("charging only with a reported charge rate", "into: rate !== null && rate > 0.05" in bat and "F.known(b.rate_w) ? b.rate_w : null" in bat)
fmt = read(*Q, "yourpc", "fmt.js")
chk("unknown shows a dash", 'var DASH = "—"' in fmt and "function known(v)" in fmt)
chk("CPU + GPU power is labelled as such, never as the power supply", "CPU + GPU power" in read(*Q, "yourpc", "Panel.qml")
    and "lv.power" not in read(*Q, "yourpc", "DesktopScene.qml"))

# ---- per-core load from Windows' times
from lmonitor import backend as BK
T = namedtuple("T", "user system idle")
b = BK.Backend.__new__(BK.Backend)
b._layout = {"cpu": {"cores": 3, "p_cores": 1, "e_cores": 2}}
seq = [[T(0, 0, 0)] * 4, [T(0.5, 0, 0.5), T(0.2, 0, 0.8), T(0.1, 0, 0.9), T(1, 0, 0)]]
BK.psutil.cpu_times = lambda percpu=False: seq.pop(0)
b._yp_ct = None
chk("first reading: nothing yet", b._yp_cores() == [])
r = b._yp_cores()
chk("hybrid: P-core = its busiest thread, then E-cores", [c["load"] for c in r] == [50, 10, 100] and [c["kind"] for c in r] == ["P", "E", "E"])
seq[:] = [[T(0, 0, 0)] * 4, [T(0.5, 0, 0.5), T(0.9, 0, 0.1), T(0, 0, 1), T(0.3, 0, 0.7)]]
b._layout = {"cpu": {"cores": 2}}; b._yp_ct = None; b._yp_cores()
chk("two threads per core", [c["load"] for c in b._yp_cores()] == [90, 30])

# ---- the build keeps what the drawing needs (the trim once dropped QtQuick.Shapes)
tb = read("tools", "trim_build.py")
chk("build keeps QtQuick.Shapes", '"Qt6QuickShapes.dll"' in tb and "QtQuick/Shapes/qmlshapesplugin.dll" in tb and "QtQuick/Shapes/qmldir" in tb)
chk("build keeps QtQuick.Effects", "QtQuick/Effects/*" in tb and '"Qt6QuickEffects.dll"' in tb)

# ---- Persian and What's new
fa = read(*Q, "Lmonitor", "fa.js")
chk("Persian for the page", all('"%s":' % k in fa for k in ("Your PC", "Home page", "Classic", "Motion")))
chk("version 1.23.0 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 23, 0))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
