"""v1.27.0 (round 3) - performance and the 3D view: the 2D start intro, the 3D intro only with the
3D view (replayed when it is turned on, freed when it is turned off), the warm-up, no per-frame
redraws on a still Home page, weak PCs, part picking and opening in 3D."""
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
Q = ("lmonitor", "qt", "qml")

# ---- the 2D intro: light, its own clocks per part, no effects
i2 = read(*Q, "intro2d", "Intro2D.qml")
chk("2D intro: no layers, effects, shaders or 3D", "layer.enabled" not in i2 and "MultiEffect" not in i2 and "QtQuick3D" not in i2 and "lite: true" in i2)
chk("2D intro: each part on its own clamped clock", all(k in i2 for k in ("readonly property real flyT:", "readonly property real openT:", "readonly property real keyT:", "readonly property real camT:")))
chk("2D intro: waits on the dark background until the app has its first data", "property bool appReady" in i2 and "root.calm >= 4" in i2)
chk("2D intro: lands on Home's schematic, skip to the handoff", "targetRect()" in i2 and "t = handoffAt" in i2)
chk("2D intro: grid floor is a picture made once", _os.path.isfile(_os.path.join(ROOT, *Q, "intro2d", "floor.png")))
main = read(*Q, "Main.qml")
chk("Main: 2D intro at the start; the app behind is not drawn while an intro covers it", "Intro2D {" in main and "opacity: win.introCover ? 0 : 1" in main)
chk("Main: 3D intro only with the 3D view, replayed when it is turned on", 'source: win.view3dOn ? "intro3d/Intro3D.qml" : ""' in main and "play3d = true" in main)
ov = read(*Q, "intro3d", "IntroOverlay2D.qml")
chk("overlay: lite mode drops the blur / glow layers", "readonly property bool fx: !lite" in ov and ov.count("ov.fx") >= 3)

# ---- the 3D intro: warm-up, no re-creation mid-animation
i3 = read(*Q, "intro3d", "Intro3D.qml")
chk("3D intro: warm-up draws every stage before the clock starts", "warmTimes" in i3 and "root.warmStep++" in i3 and "sceneT" in i3)
chk("3D intro: replay restarts the clock", "onIntroOnChanged: if (introOn) restart()" in i3)
sc = read(*Q, "intro3d", "LaptopScene.qml")
chk("fan blur copies made once (shown / hidden by speed)", "model: 5                       // made once" in sc and "visible: index < lf.ns" in sc)
chk("scene kept drawn before the fly-in (no re-upload freeze)", "property bool keep" in sc and "keep: root.playing && root.t < 2.36" in i3 and "keep: v3.keep" in read(*Q, "intro3d", "Stage3D.qml"))

# ---- loading and freeing the 3D view
br = read("lmonitor", "qt", "bridge.py")
chk("Qt Quick 3D loaded only when the 3D view is turned on", "def prepare3d(self)" in br and 'key == "view3d" and value and not self.prepare3d()' in br)
chk("turned off: Python's meshes / textures freed, memory given back", "def _release3d" in br and "intro3d.release()" in br and "WinApi.trim_memory()" in br)
app = read("lmonitor", "qt", "app.py")
chk("app: nothing 3D at the start; shader pipeline cache on disk", "intro3d.prewarm" not in app and "QSG_RHI_PIPELINE_CACHE_SAVE" in app)
chk("no real graphics card: Qt's software renderer (partial redraws), no 3D", 'os.environ["QT_QUICK_BACKEND"] = "software"' in app and "gpu_pick.real_gpu()" in app)
from lmonitor.qt import gpu_pick
chk("real_gpu() answers without error", isinstance(gpu_pick.real_gpu(), bool))

# ---- no redraw at the screen's full rate on a still Home page
lp = read(*Q, "yourpc", "LivePanel.qml")
chk("panel numbers and bars glide on the page's 50 Hz clock (no animation of their own)",
    "function onStepped(dt)" in lp and "Behavior on v" not in lp and "Glide { id: bg" in lp and "Behavior on width" not in lp)
chk("heat glow in 5 % steps", "Math.round(strength * 20) / 20" in read(*Q, "yourpc", "parts", "Glow.qml"))
chk("classic dashboard bars in 2 % steps", "Math.round(Math.max(0, Math.min(1, root.bar)) * 50) / 50" in read(*Q, "components", "MetricTile.qml"))
chk("weak PC: the page clock steps 30 times a second", "interval: m.lowEnd || m.slow ? 33 : 20" in read(*Q, "Lmonitor", "Motion.qml") and "def lowEnd(self)" in br)

# ---- 3D Home: picking and opening
chk("ray picking against each part's box (nearest hit wins)", "function rayBox(a, b, half, pad)" in i3 and "mapTo3DScene" in i3 and "mapPositionFromScene" in i3)
chk("every part has a click box", all(h in sc for h in ("id: hCpu", "id: hGpu", "id: hFan0", "id: hFan1", "id: hRam", "id: hSsd", "id: hBat")))
chk("opening a part: camera closes in, its group lifts and stays lit, the rest dims", "function dimK(g)" in sc and 'sc.fl("fans")' in sc and "focusK: root.focusE" in i3 and "focusK: v3.focusK" in read(*Q, "intro3d", "Stage3D.qml"))
chk("no 2D drawing / fade to black in 3D (the fan black screen)", "ownDetail: true" in read(*Q, "intro3d", "StageSlot.qml") and "root.openK, .35, 1" not in i3)
chk("hover: label stands out with a ring, the part's group lit", "property string hot" in read(*Q, "intro3d", "Labels.qml") and "hoverPart: root.openPart" in i3 and "hover: v3.hoverPart" in read(*Q, "intro3d", "Stage3D.qml"))
chk("click with a part open: back (Home closes it)", "onCloseAsked() { page.close() }" in read(*Q, "yourpc", "YourPcPage.qml"))

# ---- hardware: the new sources are collected
eng = read("lmonitor", "engine.py")
chk("drives: device path and spindle speed collected", "Win32_DiskDrive | Select-Object Index,PNPDeviceID" in eng and "SpindleSpeed" in eng)
chk("graphics: every adapter with its PCI id", "self.gpu_adapters.append" in eng)
hl = read("lmonitor", "hardware_layout.py")
chk("layout: the discrete card picked from all adapters, fans counted from real sources", "hw_ident.pick_gpu(ads)" in hl and 'layout["fans"] = hw_ident.fan_census' in hl)
bk = read("lmonitor", "backend.py")
chk("live: a fan that turned once stays listed; fan census each tick", "_fan_max" in bk and '"fan_info": fan_info' in bk)
chk("drive labels: unknown is 'Drive', never a guessed SSD", "function driveLabel(k)" in read(*Q, "yourpc", "fmt.js"))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
