"""v1.27.0 (round 3; the 3D parts were removed in 1.28.0) - the 2D start intro, no per-frame redraws
on a still Home page, weak PCs, the hardware sources."""
import os as _os, sys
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
Q = ("lmonitor", "qt", "qml")

# ---- the 2D intro: light, its own clocks per part, no effects
i2 = read(*Q, "intro2d", "Intro2D.qml")
chk("2D intro: no layers, effects, shaders or 3D", "layer.enabled" not in i2 and "MultiEffect" not in i2 and "QtQuick3D" not in i2 and "lite: true" in i2)
chk("2D intro: each part on its own clamped clock", all(k in i2 for k in ("readonly property real flyT:", "readonly property real openT:", "readonly property real keyT:", "readonly property real camT:")))
chk("2D intro: waits on the empty background until the app has its first data", "property bool appReady" in i2 and "root.calm >= 4" in i2)
chk("2D intro: lands on Home's schematic, skip to the handoff", "targetRect()" in i2 and "t = handoffAt" in i2)
chk("2D intro: grid floor is a picture made once", _os.path.isfile(_os.path.join(ROOT, *Q, "intro2d", "floor.png")))
main = read(*Q, "Main.qml")
chk("Main: 2D intro at the start; the app behind is not drawn while an intro covers it", "Intro2D {" in main and "opacity: win.introCover ? 0 : 1" in main)
chk("Main: no 3D intro, no 3D layer", "intro3d" not in main and "view3dOn" not in main and "play3d" not in main)
ov = read(*Q, "intro2d", "IntroOverlay2D.qml")
chk("overlay: lite mode drops the blur / glow layers", "readonly property bool fx: !lite" in ov and ov.count("ov.fx") >= 3)

# 1.40.0: light mode started on a black stage and jumped to a white app (the user's "goes black for a moment").
# The stage is the app's own background, and every dark color of the computer has a light one.
import re
chk("intro stage = the app's own background, light and dark", "color: Tokens.bg0" in ov and "Wallpaper {" in ov and "RadialGradient" not in ov and "#0B0E13" not in ov)
dark = [l for l in i2.splitlines() if re.search(r'#(0[0-9A-F]|1[0-9A-F]|2[0-9A-F]|3[0-9A-F])[0-9A-F]{4}"|"black"', l)
        and "root.lt" not in l and "#0E1217" not in l and "still turning up" not in l and not re.search(r"#(3AB0FF|2DD4A0)", l)]
chk("light mode: no dark color without its light one in the intro", not dark)
chk("the handoff: camera landed (5.95 + 0.8 s) before it, stage and copy go at once, no fade that dims the drawing",
    "handoffAt: laptop ? 6.76 : 7.66" in i2 and "E.prog(camT, 5.95, 0.8" in i2 and "E.prog(dCamT, 6.85, 0.8" in i2 and "fadeK: root.gone ? 1 : 0" in i2)
chk("the toolbar comes in with the sidebar", "win.sideIn" in main.split("id: toolbar")[1][:500])
# 1.41.1: the laptop's screen boots Lmonitor in the app's own colours (no picture of one laptop's Home per mode / language)
chk("the laptop's screen: Lmonitor's boot screen in every mode and language", '"../Lmonitor/logo.png"' in read(*Q, "intro2d", "Intro2D.qml")
    and _os.path.isfile(_os.path.join(ROOT, *Q, "intro2d", "floor_light.png")))

# ---- 1.28.0: the 3D layer and its loading code are gone
br = read("lmonitor", "qt", "bridge.py")
app = read("lmonitor", "qt", "app.py")
chk("no 3D folder, no 3D Python modules", not _os.path.exists(_os.path.join(ROOT, *Q, "intro3d"))
    and not any(_os.path.exists(_os.path.join(ROOT, "lmonitor", "qt", f)) for f in ("intro3d.py", "intro3d_pc.py", "mesh3d.py")))
chk("bridge / app: nothing loads Qt Quick 3D", "prepare3d" not in br and "_release3d" not in br and "QtQuick3D" not in app and "has3d" not in app)
chk("app: pipeline cache on disk (for the 2D shapes / effects)", "QSG_RHI_PIPELINE_CACHE_SAVE" in app)
chk("no real graphics card: Qt's software renderer (partial redraws)", 'os.environ["QT_QUICK_BACKEND"] = "software"' in app and "gpu_pick.real_gpu()" in app)
from lmonitor.qt import gpu_pick
chk("real_gpu() answers without error", isinstance(gpu_pick.real_gpu(), bool))

# ---- no redraw at the screen's full rate on a still Home page
lp = read(*Q, "yourpc", "LivePanel.qml")
chk("panel numbers and bars glide on the page's clock (no animation of their own)",
    "function onStepped(dt)" in lp and "Behavior on v" not in lp and "component Glide" in lp and "Glide { id: ug;" not in lp and "Behavior on width" not in lp)
chk("heat glow in 5 % steps", "Math.round(strength * 20) / 20" in read(*Q, "yourpc", "parts", "Glow.qml"))
chk("the page clock: every frame, 30 a second on a weak PC", "running: m.active && !m.reduced && !m.lowEnd" in read(*Q, "Lmonitor", "Motion.qml") and "def lowEnd(self)" in br)

# ---- hardware: the new sources are collected
eng = engine_source()
chk("drives: device path and spindle speed collected", "Win32_DiskDrive -EA SilentlyContinue | Select-Object Index,PNPDeviceID" in eng and "SpindleSpeed" in eng)
chk("graphics: every adapter with its PCI id", "self.gpu_adapters.append" in eng)
hl = read("lmonitor", "hardware", "hardware_layout.py")
chk("layout: the discrete card picked from all adapters, fans counted from real sources", "hw_ident.pick_gpu(ads)" in hl and 'layout["fans"] = hw_ident.fan_census' in hl)
bk = read("lmonitor", "backend.py")
chk("live: a fan that turned once stays listed; fan census each tick", "_fan_max" in bk and '"fan_info": fan_info' in bk)
chk("drive labels: unknown is 'Drive', never a guessed SSD", "function driveLabel(k)" in read(*Q, "yourpc", "fmt.js"))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
