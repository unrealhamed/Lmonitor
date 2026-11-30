"""v1.27.0 - the desktop PC in the 3D intro and on Home (a port of docs/intro3d/Lmonitor-intro-3D-PC.html):
PcScene.qml next to LaptopScene.qml, one View3D / clock / overlay / hand-off / labels for both, the
PC's own camera and timeline, the desktop subtitle, the old desktop 3D views retired."""
import os as _os, sys, math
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
pcs = read(*Q, "intro3d", "PcScene.qml")
pt = read(*Q, "intro3d", "PcTimeline.mjs")
st = read(*Q, "intro3d", "Stage3D.qml")
i3 = read(*Q, "intro3d", "Intro3D.qml")
ov = read(*Q, "intro3d", "IntroOverlay2D.qml")
page = read(*Q, "yourpc", "YourPcPage.qml")
fa = read(*Q, "Lmonitor", "fa.js")

# ---- the prototype's numbers, as they are
chk("case 2.3 x 4.8 x 4.6, feet .12, motherboard / socket / cooler / GPU boxes", "CW = 2.3, CH = 4.8, CD = 4.6, FT = .12" in pt
    and "SOCK = [-1.05, 3.75]" in pt and "GX = [MBX + .02, MBX + 1.42], GY = [2.06, 2.68], GZ = [-2.18, 1.12]" in pt)
chk("camera keyframes (yaw 36 -> 50 -> 90 -> 90 -> 56 -> 122 -> 62)", "[0, 36], [3.45, 36], [4.6, 50], [5.5, 90], [6.4, 90], [7.6, 56], [8.95, 122], [9.95, 62]" in pt)
chk("app pose: elevation 12, distance 13, idle sway after 9.95", "[9.95, 12]" in pt and "[9.95, 13]" in pt and "if (t > 9.95)" in pt)
chk("case flies in (2.35 .. 3.33) with its bounce; door 0 -> 112 deg (4.95 .. 5.95)", "seg(t, 2.35, 3.33)" in pt and "[[4.95, 0], [5.05, 3], [5.95, 112]]" in pt)
chk("exploded view 6.45 .. 7.45 out, 8.7 .. 9.5 back; fans spin up 3.75 .. 5.1", "seg(t, 6.45 + d, 7.45 + d)" in pt and "const a = 3.75, b = 5.1" in pt)
chk("hand-off fit: label columns 170 (140 small), 84 % of the height, base fov 30", "w < 1000 ? 140 : 170" in pt and ".84 * 2" in pt and "Math.tan(15 * D2R)" in pt)

# ---- the scene: everything the checklist names
for name, key in (("chassis + feet + slot covers", "PCIe"), ("top mesh + power button LED ring", 'name: "pc_top"'), ("front mesh + ARGB strips", 'name: "pc_front"'),
                  ("PSU shroud", 'name: "pc_shrS"'), ("motherboard", 'name: "pc_mb"'), ("4 RAM sticks, 6 ARGB segments", "Repeater3D { model: 6"),
                  ("tower cooler: 6 heat pipes, 44 fins", "length: 44"), ("GPU shroud / backplate", 'name: "pc_gpuB"'),
                  ("3 GPU fans, 3 front + rear case fans", "Repeater3D { model: [-1.45, -.53, .39]"), ("cables", '"name":"c24"'),
                  ("glass door hinged at the rear edge", 'name: "pc_glass"'), ("scan sweep 5.55 .. 6.45", "TL.seg(sc.t, 5.55, 6.45)"),
                  ("airflow + GPU heat in one sprite batch", "SpriteBatch { sprites: [2, sc.t"), ("power-on: inner light, RGB fade, hue", "readonly property real hue: t * .18")):
    chk("PC scene: " + name, key in pcs or (key == "PCIe" and "Repeater3D { model: 7" in pcs))
chk("same interface as the laptop scene (anchors, corners, click boxes, focus / hover)", all(k in pcs for k in
    ("readonly property alias aCpu", "readonly property var corners", "readonly property var hits", "property string focus", "function dimK(g)", "function fl(k)")))
chk("live: temperatures -> heat, fans from rpm / load", "property real cpuHeat" in pcs and "property real fanAngle" in pcs and "property real fanRateK" in pcs)
chk("glass sweep and reflection shaders", _os.path.isfile(_os.path.join(ROOT, *Q, "intro3d", "shaders", "band.frag"))
    and _os.path.isfile(_os.path.join(ROOT, *Q, "intro3d", "shaders", "sheen.frag")))
chk("low quality: fewer blur copies, no sprites", "maxCopies: sc.low ? 2 : 5" in pcs and "!sc.low" in pcs)

# ---- one view for both
chk("Stage3D: laptop or PC scene by device; PC camera, fov 30, the fourth light", "sourceComponent: v3.pc ? pcC : lapC" in st
    and "PT.camAt(t, dragYaw, dragPitch)" in st and "property real fov: pc ? 30 : 32" in st and "dir: Qt.vector3d(.89, .18, .42)" in st)
chk("Intro3D: the full 3D intro for desktops too (same end, entrance, hand-off)", "readonly property bool pcMode: !laptopMode" in i3
    and "readonly property real endAt: 10.7" in i3 and "active: root.playing || root.slot !== null" in i3)
chk("Intro3D: PC labels (CPU / GPU right; fans, RAM, NVMe left), CPU fan named when there is one", "readonly property var pcDefs" in i3
    and "/cpu/i.test(fanNames[i])" in i3)
chk("Intro3D: desktop view cut at the stage (the title and Back stay clear)", "id: clipBox" in i3 and "clip: on" in i3)
chk("Intro3D: a part opened comes to the camera's aim point (desktop)", "PT.camAt(9.95)" in i3)
chk("Home: desktop 3D = the intro's scene, else the 2D drawing (software too)",
    '(page.view3d && page.Window.window && page.Window.window.real3dOk === true ? "../intro3d/StageSlot.qml" : "DesktopScene.qml")' in page)
for f in (("yourpc", "Desktop3D.qml"), ("yourpc", "real3d", "RealDesktop.qml"), ("yourpc", "real3d", "AxialFan.qml")):
    chk("retired: " + "/".join(f), not _os.path.exists(_os.path.join(ROOT, *Q, *f)))

# ---- the subtitle and the brand
from lmonitor import intro_info as II
chk("brand: maker, else the board's maker (never a logo)", II.brand("To Be Filled By O.E.M.") == "" and II.brand("Micro-Star International Co., Ltd.") == "MSI")
chk("plan carries the board model", '"board": family("", bios.get("BaseBoardProduct")' in read("lmonitor", "intro_info.py"))
chk("desktop subtitle: Desktop . board . CPU . GPU", 'Tr.t(ov.laptop ? "Laptop" : "Desktop")' in ov and "ov.plan.board || ov.plan.family" in ov)
chk("Persian", '"Desktop": "دسکتاپ"' in fa and '"average": "میانگین"' in fa and '"Detected: ": "شناسایی شد: "' in fa)

# ---- the Python side
from lmonitor.qt import intro3d_pc as P
m = P.quad_x()
a, b, c = (m.P[i] for i in m.I[0])
n = ((b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]))
chk("pictures facing +x are front-facing from +x (lit from that side)", n > 0)
sp = P.pc_sprites(6.0, 1, 0, 0, 1, 1)
chk("sprites: airflow 3 x 11 + GPU heat", 20 < len(sp) <= 43 and all(len(s) == 7 for s in sp))
chk("no sprites before the power-on", P.pc_sprites(3.0, 0, 0, 0, 1, 1) == [])

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
