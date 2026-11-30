"""v1.27.0 - the 3D startup intro and the live 3D laptop on Home: a native Qt Quick 3D port of
docs/intro3d/Lmonitor-intro-3D-v3.html (qml/intro3d/, lmonitor/qt/intro3d.py)."""
import os as _os, sys, json, struct
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml", "intro3d")

from lmonitor.qt import intro3d as I

# ---- meshes: the prototype's functions, valid buffers
for spec in ({"kind": "slab", "w": 3.36, "d": 2.28, "h": .03, "r": .16, "bev": .012}, {"kind": "ringWall", "w": 3.36, "d": 2.28, "r": .16, "t": .05, "h": .085},
             {"kind": "plane", "w": 1, "d": 1}, {"kind": "box"}, {"kind": "cyl"}, {"kind": "annulus", "r0": .93, "r1": 1}, {"kind": "pipe", "i": 4},
             {"kind": "antenna", "i": 1}, {"kind": "fanWall"}, {"kind": "fanFloor"}, {"kind": "fanCover"}, {"kind": "impeller"},
             {"kind": "boxes", "items": [[0, 0, 0, 1, 1, 1], [1, 0, 0, 1, 1, 1, .5]]}, {"kind": "cyls", "items": [[0, 0, 0, 1, 1, 1]]}):
    vb, ib, lo, hi = I.packed(json.dumps(spec))
    nv = len(vb) // 32
    idx = struct.unpack("<%dI" % (len(ib) // 4), ib)
    chk("mesh %s (%d vertices) valid" % (spec["kind"], nv), nv > 0 and max(idx) < nv and len(idx) % 3 == 0)
chk("impeller: 49 blades", len(I.packed('{"kind":"impeller"}')[0]) // 32 == 49 * 7 * 2)
p = I.pipe_points(0)
chk("heat pipe: uv runs along it (points from start to end)", abs(p[0][0] - (-.24)) < 1e-6 and abs(p[-1][0] - (-1.47)) < 1e-6)

# ---- keyboard: the prototype's layout and its seeded randoms (R() from 11)
keys, pad = I.keyboard()
chk("78 keys in 6 rows", len(keys) == 78 and max(k["row"] for k in keys) == 5)
chk("first key and its fly-off (seeded, the same every time)", keys[0]["lg"] == "esc" and abs(keys[0]["vx"] - (-0.8298)) < 1e-3 and I.keyboard()[0][5]["vy"] == keys[5]["vy"])
chk("touchpad below the keys", abs(pad["w"] - 1.02) < 1e-9 and pad["z"] > keys[-1]["z"])

# ---- textures: drawn in code (QPainter), the env light HDR
from PySide6.QtGui import QGuiApplication
app = QGuiApplication.instance() or QGuiApplication([])
for n in ("lid", "deck", "pcb", "legend", "bat", "ssd", "hub", "cover", "grid", "screen"):
    im = I.tex_image(n, "ASUS")
    chk("texture %s %dx%d" % (n, im.width(), im.height()), im.width() > 0 and im.height() > 0)
env = I.env_floats(32, 16)
vals = struct.unpack("<%df" % (len(env) // 4), env)
chk("light probe: linear HDR floats (softbox above 1)", len(vals) == 32 * 16 * 4 and max(vals) > 1)
chk("no files written, no numpy", "import numpy" not in read("lmonitor", "qt", "intro3d.py") and "im.save(" not in read("lmonitor", "qt", "intro3d.py"))

# ---- timeline: the prototype's keys
tl = read(*Q, "Timeline.mjs")
for k in ("[0, 38], [3.45, 38], [4.48, 15], [4.85, 15], [5.95, 89.9], [6.3, 89.9], [7.6, 30], [8.95, 24], [9.95, 56]",
          "[[3.4, 0], [3.55, 6], [4.45, 102], [4.85, 104], [5.9, 178]]", "eio(seg(t, 6.45, 7.5)) * (1 - eio(seg(t, 8.7, 9.55)))",
          "export const T_APP = 9.6", "LIFT = {tray: 0, board: .24, cool: .52, fan: .78, bat: .16, spk: .1}"):
    chk("timeline: " + k[:46], k in tl)
chk("hand-off fit: label columns of 165 px (140 in a smaller window), 86 % of the height", "(w - 2 * col) / w * 2" in tl and "w < 1000 ? 140 : 165" in tl and ".86 * 2" in tl)

# ---- QML structure
i3 = read(*Q, "Intro3D.qml")
chk("one View3D, slid and narrowed onto the stage (9.1 .. 9.95 s)", i3.count("Stage3D {") == 1 and "TL.seg(t, 9.1, 9.95)" in i3 and "root.fit.fov" in i3)
chk("app entrance at 9.6 s, background fades 9.4 .. 9.95 s", "entranceAt: TL.T_APP" in i3 and "TL.seg(root.t, 9.4, 9.95)" in i3)
chk("Esc / click skip to 9.9 s", "t = Math.max(t, 9.9)" in i3)
chk("Home: on the page clock (30/s with 3D), only while shown, not during a game", "function onStepped(dt) { root.advance(Math.min(dt, .1)) }" in i3 and "root.stageActive" in i3 and "quiet" in i3)
chk("live data: heat 35 -> 95 C = 0.2 -> 1, fans from rpm or CPU load", "TL.cl((temp - 35) / 60)" in i3 and "cpuL.use / 100" in i3)
chk("fan speed not reported: dash + its note", 'Tr.t("Speed not reported")' in i3 and "F.DASH" in i3)
chk("drag ±60 yaw, -40..30 pitch, double-click resets", "-60, 60" in i3 and "-40, 30" in i3 and "onDoubleClicked" in i3)
sc = read(*Q, "LaptopScene.qml")
chk("scene in prototype units, scaled by 100", "scale: Qt.vector3d(100, 100, 100)" in sc)
chk("motion blur copies when the fans spin fast", "span < .03 ? 1 : 5" in sc)
chk("cover lifts .26 more when exploded", ".062 + sc.ex * .26" in sc)
chk("sprites drawn in batches, repeated parts merged (few draw calls)", sc.count("SpriteBatch {") == 2 and '"boxes"' in sc and '"cyls"' in sc)
chk("parts that stop changing get a frozen clock", "Math.min(t, 6.4)" in sc and "Math.min(t, 9.6)" in sc)
st = read(*Q, "Stage3D.qml")
chk("lights and environment of the prototype", "(-.45, 1, .55)" in st and "(.8, .35, .3)" in st and "(0, .5, -1)" in st and 'IntroTex { name: "env" }' in st and "glowEnabled: true" in st)
for f in ("glow.frag", "pipe.frag", "key.frag", "lid.frag", "unlit.frag", "batch.frag", "batch.vert", "sprite.vert"):
    chk("shader " + f, _os.path.isfile(_os.path.join(ROOT, *Q, "shaders", f)))
chk("pipe wave = the prototype's formula", "pow(max(0.0, sin((UV0.x * wave.z - wave.y) * 6.2832)), 4.0) * wave.w" in read(*Q, "shaders", "pipe.frag"))
main = read("lmonitor", "qt", "qml", "Main.qml")
chk("Main: the 2D intro at every start, the 3D one only with the 3D view (loaded by file)", "Intro2D {" in main and '"intro3d/Intro3D.qml"' in main and "GraphicsInfo.Software" in main)
page = read("lmonitor", "qt", "qml", "yourpc", "YourPcPage.qml")
chk("Home laptop stage: StageSlot when 3D works, else the 2D drawing; desktop unchanged", '"../intro3d/StageSlot.qml"' in page and '"DesktopScene.qml"' in page)
chk("Home laptop: the 2D drawing by default, 3D only when the 3D view is chosen", '!page.view3d ? "LaptopScene.qml"' in page)
chk("2D Home: the 3D view is freed after the intro and its labels hidden", "active: root.playing || root.slot !== null" in i3 and "root.t >= 9.9 && root.stageUp" in i3)
tb = read("tools", "trim_build.py")
chk("build adds the runtime-only Quick 3D shader DLL (without it the installed app froze)", "Qt6Quick3DGlslParser.dll" in tb and "add_runtime_dlls(sys.argv[1])" in tb)
chk("3D Home: a click (ray against each part's box, then its label) opens the part in the 3D scene", "function rayPick(x, y)" in i3 and "slot.picked(partOf[k]" in i3 and "ownDetail: true" in read(*Q, "StageSlot.qml") and "focusPart: root.shownPart" in i3)
chk("3D Home: mouse wheel zooms, double-click resets it", "onWheel" in i3 and "drag.tz = 1" in i3 and "drag.zoom * (1 + (root.pcMode ? .15 : .5) * root.focusE)" in i3)
chk("every start shows Home in 2D", 'self.settings["view3d"] = False' in read("lmonitor", "backend.py"))
lpn = read("lmonitor", "qt", "qml", "yourpc", "LivePanel.qml")
chk("live panel: Disk right under Storage, read and write bars", lpn.index('name: "Storage"') < lpn.index('name: "Disk"') < lpn.index('name: "Network"') and "diskRow.frac(" in lpn)
chk("old 1.25 intro removed", not _os.path.isdir(_os.path.join(ROOT, "lmonitor", "qt", "qml", "intro")))
pers = read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
chk("Personalize: Start animation switch", 'Tr.t("Start animation")' in pers and 'backend.setSetting("intro", v ? "full" : "off")' in pers)
chk("build bundles the module", "lmonitor.qt.intro3d" in read("build_qt.bat"))
import lmonitor.engine as E
e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.27.0")
chk("What's new 1.27.0", len(e["slides"]) == 3 and e["slides"][2]["title"] == "Desktop PCs in 3D too")
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k for k in ("Start animation", "Processor · CPU", "Graphics · GPU", "RAM memory", "A 3D start")) and '"Start animation": "انیمیشن شروع"' in fa)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
