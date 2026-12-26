"""1.43.0: a graphics card is drawn the way the real one looks (data/gpu_looks.json); RAM, drives, the battery and the power
supply lift out of the map too (lift.js part(), details/*Lift.qml); who holds the RAM is only counted while the RAM is open."""
import json, os as _os, re, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
rd = lambda *p: open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml", "yourpc")
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# ================================================================ 1. the look of a card
from lmonitor.hardware import hardware_layout as hl
def look(name, sub, spec=None, reported=None):
    return hl.gpu_look(name, "PCI\\VEN_1002&DEV_67DF&SUBSYS_%s&REV_E7" % sub, spec, reported)
two = {"fans": 2, "length": 241}
n = look("AMD Radeon RX 580 Series", "E3661DA2", two)
chk("RX 580 Nitro+: this very card", (n["maker"], n["name"], n["sure"], n["style"], n["fans"]) == ("Sapphire", "Nitro+", "model", "frame", 2))
a = look("Radeon RX 580 Series", "34181462", two)
chk("RX 580 Armor is white", (a["maker"], a["name"], a["tone"]) == ("MSI", "Armor", "white"))
r = look("AMD Radeon RX 480", "0B371002", two)
chk("AMD's own RX 480 is closed with one fan", r["style"] == "blower" and r["fans"] == 1)
g = look("Some Card", "00000000", two)
chk("nothing known: the general shape, and it says so", g["sure"] == "general" and g["maker"] == "" and g["fans"] == 2)
chk("no id at all is fine", hl.gpu_look(None)["sure"] == "general" and hl.gpu_look("x", None, None)["fans"] == 2)
chk("a driver that counts fewer fans takes none away, more adds", look("RX 580", "E3661DA2", two, 1)["fans"] == 2 and look("x", "00000000", two, 3)["fans"] == 3 and look("x", "00000000", two, 9)["fans"] == 3)
data = hl.load_looks(); rows = data["looks"]
chk("every look can be drawn", all(w.get("style") in (None, "gaming", "frame", "blower", "flow") and w.get("tone") in (None, "black", "dark", "white", "silver") and w.get("fans") in (None, 1, 2, 3)
    and re.fullmatch(r"#[0-9A-F]{6}|", w.get("accent", "")) for w in rows))
ids = [i for w in rows for i in w.get("ids", [])]
chk("no card twice, every maker has a name", len(ids) == len(set(ids)) and all(i[:4] in data["makers"] and re.fullmatch("[0-9A-F]{8}", i) for i in ids))
chk("a maker's row comes after the exact cards", [("ids" in w) for w in rows] == sorted((("ids" in w) for w in rows), reverse=True))
de, pn = rd(*Q, "DesktopScene.qml"), rd(*Q, "Panel.qml")
chk("the map draws that look", "gpuD.look" in de and "CardCover {" in de and "look.style" in de)
chk("the size of the chip maker's own card is not told as this card's", '" mm"' not in pn)

# ================================================================ 2. the parts that come out in one movement
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QJSEngine
app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
js = QJSEngine(); chk("lift.js runs", not js.evaluate(rd(*Q, "lift.js").replace(".pragma library", "")).isError())
call = lambda x: json.loads(js.evaluate("JSON.stringify(%s)" % x).toString())
SC = {"desktop": (de, ("ram", "nvme", "m2sata", "ssd", "hdd", "drive", "psu")), "laptop": (rd(*Q, "LaptopScene.qml"), ("ram", "nvme", "m2sata", "ssd", "hdd", "drive", "battery"))}
for pc, (src, parts) in SC.items():
    chk(pc + ": every part has a picture", all(re.search(r'\b%s: "(\w+)"' % p, src) and _os.path.exists(_os.path.join(ROOT, *Q, "details", re.search(r'\b%s: "(\w+)"' % p, src).group(1) + ".qml")) for p in parts))
    good = True
    for p in parts:
        w = [call("part(%s, '%s', '%s', [200,300,110,60])" % (i / 50, pc, p)) for i in range(101)]
        good = good and w[0]["s"] == 1 and w[0]["f"] == 1 and not any(w[0]["dy"]) and w[0]["far"] == 1 and w[-1]["far"] == 0 and abs(w[-1]["f"] - 0.74) < 1e-6
        good = good and max(abs(a["dy"][0] - b["dy"][0]) for a, b in zip(w, w[1:])) < 40
    chk(pc + ": from the map itself to the leaned view without a jump", good)
chk("their layers are only made while one is open", all('if (!wanted) { source = ""; return }' in s for s, _ in SC.values()))
op, idle = rd(*Q, "details", "Opened.qml"), rd(*Q, "parts", "IdleDots.qml")
chk("nothing moves with animations off", "Motion.reduced" in idle and "enabled: q.visible" in idle)
dr = rd(*Q, "details", "DriveLift.qml")
chk("a drive of an unknown kind stays closed", 'readonly property bool shut: kind === "drive"' in dr and "Windows does not say what kind of drive this is" in dr)
chk("the inside of a power supply is not told as the user's own", "The usual inside; not of your model" in rd(*Q, "details", "PsuLift.qml"))

# ================================================================ 3. who holds the RAM
ram, br, be = rd(*Q, "details", "RamLift.qml"), rd("lmonitor", "qt", "bridge.py"), rd("lmonitor", "backend.py")
chk("counted only while the RAM is open", "Component.onCompleted: backend.setRamOpen(true)" in ram and "Component.onDestruction: backend.setRamOpen(false)" in ram and "def setRamOpen" in br)
from lmonitor import backend as BK
B = BK.Backend.__new__(BK.Backend); gb = 1024 ** 3
B.ram_open, B._ram_by, B._ram_t, B._ram_names, B.game = False, None, 0, {"a.exe": "A", "b.exe": "B", "c.exe": "C"}, None
type(B).safe_active = property(lambda s: getattr(s, "_safe", False))
BK.process_usage = lambda full=False: {10: ("a.exe", 0, 0, 0, gb), 11: ("a.exe", 0, 0, 0, gb), 12: ("b.exe", 0, 0, 0, 1.5 * gb), 13: ("c.exe", 0, 0, 0, gb), 14: ("g.exe", 0, 0, 0, 5 * gb)}
chk("closed: nothing is read", B._ram_share() is None)
B.ram_open, B.game = True, (14, "g.exe"); B.game_name = lambda n: "Game"
s = B._ram_share()
chk("the game first, then the biggest other program, its processes together", [(x["name"], round(x["gb"], 1), x["game"]) for x in s] == [("Game", 5, True), ("A", 2, False)])
B._safe = True
chk("beside anti-cheat nothing is read", B._ram_share() is None)

N = None
o = {"c_use": [5, 6, N, N, N, N, 7, N, 9], "r_use": [1, 1, N, N, N, N, 1, N, 3], "g_use": [2, 2, N, N, N, N, N, N, 4]}
BK.Backend._since_pause(o, ("c_use", "r_use", "g_use"), 2)
chk("Home's small charts: a long pause starts the line again, a short one is joined, no reading is made up",
    o == {"c_use": [N] * 6 + [7, 8, 9], "r_use": [N] * 6 + [1, 2, 3], "g_use": [N] * 8 + [4]})

# ================================================================ 4. every text in both languages
fa = rd("lmonitor", "qt", "qml", "Lmonitor", "fa.js"); miss = set()
for f in ("RamLift", "DriveLift", "BatteryLift", "PsuLift", "DesktopLift"):
    s = rd(*Q, "details", f + ".qml")
    texts = re.findall(r'"((?:[^"\\]|\\.)*)"', " ".join(re.findall(r"Tr\.t\(([^\n]*)", s) + re.findall(r"\bname: ([^;\n]*)", s)))
    miss |= {w for w in texts if re.search("[a-z]{3}", w) and '"%s":' % w not in fa and not re.search(r"^(ssd|hdd|drive|general|maker|gpu)$", w)}
chk("Persian for every text %s" % sorted(miss), not miss)

# ================================================================ 5. the moving dashes on the pipes: none ever leaves its pipe
jd = QJSEngine(); jd.evaluate(rd(*Q, "draw.js").replace(".pragma library", ""))
def pipes(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("pipes", "pipes_igpu") and v: yield " ".join(v)
            else: yield from pipes(v)
    elif isinstance(o, list):
        for v in o: yield from pipes(v)
allp = sorted(set(pipes(json.loads(rd("lmonitor", "data", "chassis.json"))))) + ["M-100 -129H104", "M-120 -98V30"]
r = json.loads(jd.evaluate("""(function (all) {
    var off = 0, long = 0, n = 0
    all.forEach(function (d) { var ls = lines(d)
        for (var c = 0; c < 14; ++c) (dashes(ls, 4.2, 28, c * 2).match(/M[^M]+/g) || []).forEach(function (one) {
            var l = lines(one)[0]; ++n; if (l.len > 4.6) ++long
            l.pts.forEach(function (q) { if (!near(ls, q[0], q[1], 0.35)) ++off }) }) })
    return JSON.stringify([n, off, long]) })(%s)""" % json.dumps(allp)).toString())
chk("every dash lies on its pipe %s" % r, r[0] > 5000 and r[1] == 0 and r[2] == 0)
chk("Qt does not cut the moving dashes", "D.dashes(" in rd(*Q, "parts", "HeatDash.qml") and "dash:" not in rd(*Q, "parts", "HeatDash.qml"))

# ================================================================ 6. two fans in the back corners stand the same way on both sides
def maps(o):
    if isinstance(o, dict):
        if "fans" in o and "pipes" in o: yield o
        for v in o.values(): yield from maps(v)
    elif isinstance(o, list):
        for v in o: yield from maps(v)
skew = []
for m in maps(json.loads(rd("lmonitor", "data", "chassis.json"))):
    f, mid = m["fans"], m["case"][0] + m["case"][2] / 2
    if len(f) >= 2 and f[0][0] < 200 and f[-1][0] > 400 and (abs(f[0][0] + f[-1][0] - 2 * mid) > 0.3 or f[0][1:] != f[-1][1:]): skew.append(m["name"])
chk("corner fans are even %s" % skew, not skew)
chk("the right fan is the left one's mirror image", "xScale: F.fanExits(sc.lay, index).right ? -1 : 1" in rd(*Q, "LaptopScene.qml"))


# ================================================================ 7. "even" maps: one middle line, the right half is made from the left one
from lmonitor.hardware import hardware_layout as HL
LAP = HL.load_chassis()["laptop"]
even = {k: HL._template(LAP, k) for k, t in LAP.items() if isinstance(t, dict) and t.get("even")}
chk("the ASUS TUF and the general two-fan map are even", set(even) == {"two-fan", "asus-tuf-f15"})
num = lambda v: [round(x, 2) for x in v]
def same(t):
    m = HL._mirror(t)
    boxes = all(sorted(map(num, t[k])) == sorted(map(num, m[k])) for k in ("fans", "fins", "side_fins"))
    path = lambda d: num(float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", d))
    lines = all(sorted(map(path, t[k])) == sorted(map(path, m[k])) for k in ("pipes", "pipes_igpu", "air"))
    c, g = t["cpu"], t["gpu"]
    return boxes and lines and abs((c[0] + g[0] + g[2]) / 2 - HL._axis(t)) < 0.01
chk("fans, fins, exhausts, pipes and air are the same after a flip; the chips stand in the middle", all(same(t) for t in even.values()))
chk("only the left half is written down", all(len(LAP[k]["fans"]) == 1 and len(LAP[k]["fins"]) == 1 for k in even))
t3 = json.loads(jd.evaluate("""(function (p) { function bars(w) { var k = evenly(w, 3, 1.05), n = 0, x; for (x = k; x + 1.05 <= w + 1e-6; x += 3) n = x + 1.05; return Math.abs(w - n - k) < 1e-6 }
    return JSON.stringify([tips(p).map(function (q) { return q[0] }), bars(102), bars(57.3), evenly(480, 12, 6)]) })(%s)""" % json.dumps(even["asus-tuf-f15"]["pipes"])).toString())
chk("no pipe end is drawn where two halves meet; bars lie even in their stack %s" % t3[1:], 300 not in t3[0] and len(t3[0]) == 12 and t3[1:] == [True, True, 3])
still = rd(*Q, "parts", "Still.qml")
chk("the kept picture lies at 0,0 of its own item (at a fraction Qt draws it one unit too wide)", "layer.enabled: st.kept" in still and "\n    layer." not in still and "xScale: st.ux; yScale: st.uy" in still)
chk("nothing in the maps counts its way up through a kept picture (the power cables vanished that way)", "parent.parent.parent.d" not in rd(*Q, "DesktopScene.qml"))
# ================================================================ 8. F11 back to a maximized window; the part that is not tested
main, app, cool, full = rd(*Q[:3], "Main.qml") if len(Q) > 3 else rd("lmonitor", "qt", "qml", "Main.qml"), rd("lmonitor", "qt", "app.py"), rd("lmonitor", "qt", "qml", "pages", "CoolingTestPage.qml"), rd("lmonitor", "qt", "fullscreen.py")
chk("leaving full screen: the small size is held back, then let go", main.index("backend.leavingFullScreen(") < main.index("visibility = wasShown") < main.index("backend.leftFullScreen()"))
chk("the message filter is only there while leaving", "removeNativeEventFilter" in full and full.count("app.installNativeEventFilter") == 0)
chk("a maximized window comes back maximized from the tray", "win.windowStates() & ~Qt.WindowState.WindowMinimized" in app)
chk("no clock drop on a part that is not tested", "fall: page.gpuOn ? page.lv.g_fall : null" in cool and "fall: page.cpuOn ? page.lv.c_fall : null" in cool)

print("%d ok, %d bad" % (ok, bad))
sys.exit(1 if bad else 0)
