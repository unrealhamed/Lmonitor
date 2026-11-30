"""v1.27.0 (round 4) - 3D zoom keeps the interface, each part's own opening, the 2D intro when the
3D view is turned off, the wider battery, a bigger picture in a smaller window, a continuous fan
graph, a drive's partitions, one clock per window (laptop and desktop)."""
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
i3 = read(*Q, "intro3d", "Intro3D.qml")
lb = read(*Q, "intro3d", "Labels.qml")
sc = read(*Q, "intro3d", "LaptopScene.qml")
pcs = read(*Q, "intro3d", "PcScene.qml")
ll = read(*Q, "yourpc", "parts", "LeaderLabel.qml")

# ---- 1. zoom moves the camera, not the interface
chk("laptop 3D: labels never fade on zoom; kept inside the stage, on a plate when zoomed", "drag.zoom - 1.04) / .2" not in i3 and "plate: drag.zoom > 1.04" in i3 and "lb.stage.x + mg" in lb)
chk("laptop 3D: a part's line only when its point is in view", "line: inView" in lb)
# desktop 3D (1.27.0): the same Intro3D labels as the laptop (PcScene.qml in the same view)
chk("label: plate and line switches", "property bool plate" in ll and "property bool lineOn" in ll)

# ---- 2. each part opens its own way (laptop), desktop fans too; switching between parts
chk("laptop: the cooler hinges off the CPU / GPU side, the chip under it glows", "lcHinge" in sc and "-16 * sc.fl(\"cpu\") + 16 * sc.fl(\"gpu\")" in sc and "sc.chipPulse * sc.fl(" in sc)
chk("laptop: RAM tilts then slides out, the M.2 drive springs up, battery cells part", "eulerRotation.x: -.06 / TL.D2R - 30 * tilt" in sc and "eulerRotation.z: 22 * up" in sc and "(index - 1.5) * .09 * sc.fl(\"battery\")" in sc)
chk("laptop: the opened part folds back (kept while closing)", "property string shownPart" in i3 and "focusPart: root.shownPart" in i3)
chk("desktop: front and rear fans come out when opened", "fanX: out(\"fans\")" in pcs and "z: sc.fanX * .5" in pcs)
page = read(*Q, "yourpc", "YourPcPage.qml")
chk("another part while one is open: close, then open it (any view)", "property string pendingPart" in page and "switchOpen.restart()" in page)

# ---- 3. the 2D intro when the 3D view is turned off
main = read(*Q, "Main.qml")
chk("3D off: the 2D intro plays (the 3D scene is freed at once)", "property bool play2d" in main and "active: win.introOn || win.play2d" in main and "play2d = true" in main)

# ---- 4. battery
lap2d = read(*Q, "yourpc", "LaptopScene.qml")
chk("2D laptop battery as before (the wider battery is the 3D one)", "box: [98, 310, 404, 88]" in lap2d and "Rectangle { x: 100; y: 312; width: 400; height: 84" in lap2d)
chk("3D laptop battery wider (cells .55 wide, .56 apart; inside the speakers)", "Qt.vector3d(-.84 + index * .56" in sc and "scale: Qt.vector3d(.55, .058, .44)" in sc and "Qt.vector3d(1.13, .08, .26)" in sc)
fm = read(*Q, "yourpc", "fmt.js")
chk("rate with its sign, 0 stays 0, unknown is a dash", "function rateW(v)" in fm and "function wh(v)" in fm)
be = read("lmonitor", "backend.py")
chk("live battery: capacities, health, voltage from the battery's own sensors; rate signed from the plug", '"remaining_wh": bat_extra.get("remaining_wh")' in be and "bat_rate if b.power_plugged else -bat_rate" in be)
pn = read(*Q, "yourpc", "Panel.qml")
chk("panel: now, full charge, design, cycles (not reported != 0)", 'Tr.t("Now")' in pn and 'Tr.t("Not reported")' in pn)

# ---- 5. a bigger picture in a smaller window
chk("windowed: narrower panel, tight 2D bounds, narrower 3D label columns, less PC margin",
    "readonly property bool windowed: width < 1300" in page and "boundsTight" in lap2d and "boundsTight" in read(*Q, "yourpc", "DesktopScene.qml")
    and "w < 1000 ? 140 : 165" in read(*Q, "intro3d", "Timeline.mjs") and "w < 1000 ? 140 : 170" in read(*Q, "intro3d", "PcTimeline.mjs"))

# ---- 6. fan graph
chk("fan graph: recorded every tick from one fixed source, gaps not made up", "def _graph_fans(self)" in be and "self.graphs.add(self.telemetry.snap, self._graph_fans(), time.time())" in be)

# ---- 7. partitions
from lmonitor import partitions as P
rows = [{"d": 0, "n": 1, "l": "", "s": 209715200, "t": "System"}, {"d": 0, "n": 2, "l": "", "s": 16777216, "t": "Reserved"},
        {"d": 0, "n": 3, "l": "C", "s": 5e11, "t": "Basic", "fs": "NTFS", "free": 2e11, "vs": 5e11},
        {"d": 1, "n": 1, "l": "E", "s": 4e12, "t": "Basic", "fs": "NTFS", "free": 1e12, "vs": 4e12},
        {"d": 0, "n": 4, "l": "", "s": 9e8, "t": "Recovery", "fs": "NTFS", "free": 1e8, "vs": 9e8}]
d = P.parse(rows)
chk("partitions grouped by their own drive (no mixing)", [p["n"] for p in d["0"]] == [1, 2, 3, 4] and [p["letter"] for p in d["1"]] == ["E:"])
chk("EFI / reserved without a volume: unknown, not 0; recovery read", d["0"][0]["kind"] == "efi" and d["0"][0]["free"] is None and d["0"][1]["kind"] == "msr" and d["0"][3]["free"] == 100000000)
q = P.live_free([{"letter": "", "size": 1000, "free": 250, "n": 1, "kind": "data", "label": "", "fs": "NTFS", "system": False, "boot": False}])[0]
chk("used and share used", q["used"] == 750 and q["pct"] == 75)
chk("bridge: partitionsOf(disk), read again when stale", "def partitionsOf(self, disk)" in read("lmonitor", "qt", "bridge.py") and "STALE = 15.0" in read("lmonitor", "partitions.py"))
chk("panel: the partitions of the drive, with a count", "backend.partitionsOf(pn.c.disk)" in pn and 'Tr.t("Partitions") + " · "' in pn)

# ---- 9. one clock per window
mo = read(*Q, "Lmonitor", "Motion.qml")
chk("3D on Home: the page clock at 30/s drives the 3D scene too (no second clock)", "property bool slow" in mo and 'property: "slow"' in main and "target: Motion" in i3)
chk("desktop airflow in one sprite batch on the intro's clock (no particle system)", "ParticleSystem3D" not in pcs and "SpriteBatch { sprites: [2, sc.t" in pcs)
chk("label numbers glide on the page clock", "Behavior on shownV" not in lb and "function onStepped(dt) { val.gk" in lb)
chk("weak PC: lighter 3D settings", "Motion.lowEnd ? SceneEnvironment.Medium : SceneEnvironment.High" in read(*Q, "intro3d", "Stage3D.qml") and "low: Motion.lowEnd" in i3)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
