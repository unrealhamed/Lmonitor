"""1.46.0: the map on Home, on every laptop of the list and on desktops: no part lies outside the case or over another drive's bay, no two leader
lines cross or lie on each other (closed and with every part open), and the warm air keeps a calm colour (user, 2026-12-31)."""
import copy, json, os, sys, tempfile, time
from types import SimpleNamespace as NS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QEvent, QObject, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from lmonitor.hardware import hardware_layout as H
from lmonitor.qt.airart import AirArt
bad = 0
def chk(name, ok, more=""):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  | %s" % (more,)), flush=True)

app = QGuiApplication.instance() or QGuiApplication([])
def tick():
    app.processEvents(); app.sendPostedEvents(None, QEvent.Type.DeferredDelete)         # outside a running event loop nothing is really deleted without this
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
gb = 1 << 30
def pc(kind, drives, sticks=2, gpu="NVIDIA GeForce RTX 3060 Laptop GPU"):
    inv = {"chassis": [10 if kind == "laptop" else 3], "ram": [{"Capacity": 8 * gb, "SMBIOSMemoryType": 26, "FormFactor": 12 if kind == "laptop" else 8, "DeviceLocator": "DIMM%d" % i} for i in range(sticks)],
           "slots": [max(2, sticks)], "sys": [{"Manufacturer": "Acme", "Model": "One", "SystemFamily": ""}], "prod": [{"Name": "One", "Version": ""}], "board": [{"Manufacturer": "Acme", "Product": "B650"}]}
    kinds = {"nvme": ("Samsung SSD 980 1TB", "NVMe", "SSD"), "ssd": ("Samsung SSD 870 EVO 1TB", "SATA", "SSD"), "hdd": ("ST1000LM035-1RK172", "SATA", "HDD")}
    disks = [dict(id=str(i), name=kinds[k][0], bus=kinds[k][1], media=kinds[k][2], size=1e12, spindle=None, pnp="") for i, k in enumerate(drives)]
    return H.build(inv, NS(disks=disks, letter_disk={"C": "0"}, battery_wmi=(70000, 65000), gpu_adapters=[{"name": gpu, "pnp": "PCI\\VEN_10DE"}],
                           cpu_registry="Intel(R) Core(TM) i7-11800H"), battery=kind == "laptop")
def live(n=2, cpu=60, used=7.4):
    return {"cpu": {"temp": cpu, "use": 30, "power": 30, "clock": 3000}, "gpu": {"temp": 55, "use": 20, "power": 40, "clock": 900, "vram": [1.2, 6], "fans": [1200]},
            "ram": {"used": used, "total": 16}, "battery": {"pct": 81, "plugged": True, "rate_w": 0}, "fans": [3000] * n, "fan_names": ["CPU", "GPU"][:n], "fan_full": 6000,
            "fan_info": {"count": n}, "drives": {str(i): {"temp": 41, "free_gb": 300} for i in range(4)}, "power": 70, "fan_channels": []}

class Back(QObject):
    @Slot(str)
    def copyText(self, t): pass
    @Slot(result="QVariant")
    @Slot(int, result="QVariant")
    def ramTop(self, n=2): return []

STAGE = '''import QtQuick
import Lmonitor
import "%s"
Item { id: r; width: 820; height: 640
    property var sc: null
    property string ask: ""
    property string answer: ""
    onAskChanged: if (ask) { var a = JSON.parse(ask), v = r[a[0]].apply(r, a.slice(1)); answer = v === undefined ? "" : JSON.stringify(v) }
    function kids(o, out) { var c = o.children; for (var i = 0; i < c.length; ++i) { var k = c[i]; if (k.ly !== undefined && k.px !== undefined) out.push(k); else if (k.sw === undefined) kids(k, out) } return out }
    function load(lap) { if (sc) sc.destroy(); Motion.reduced = true; Motion.still = true; sc = (lap ? lapC : deskC).createObject(r) }
    function give(hw, live) { sc.hw = hw; sc.live = live }
    function parts() { return JSON.stringify(Object.keys(sc.boxes).filter(function (p) { return sc.canOpen(p) && sc.lifts(p) })) }
    function open(p, to) { sc.openPart = p; sc.rig.go(p, to) }
    function shut() { sc.rig.go(sc.openPart, 0); sc.openPart = "" }
    // every label that is there, with the three points of its line (LeaderLabel and DLabel)
    function lines(closed) { return JSON.stringify(kids(sc, []).filter(function (k) { return k.lx !== undefined && k.visible && (closed ? k.ex !== undefined : k.ex === undefined && k.mine !== false && (k.step === undefined || k.step === sc.rig.goal)) }).map(function (k) {
        return {name: k.name, p: closed ? [[k.px, k.py], [k.ex, k.py], [k.ex + 10, k.ly], [k.lx - 10, k.ly]] : [[k.px, k.py], [k.lx - 40, k.py], [k.lx - 22, k.ly], [k.lx - 10, k.ly]]} })) }
    Component { id: lapC; LaptopScene {} }
    Component { id: deskC; DesktopScene {} }
    Wind { id: w; vents: [{x: 100, y: 100, len: 108, dx: 0, dy: -1, reach: 46, k: 0.5}] }
    function heat(t) { w.temps = [[t, "cpu"]]; return String(w.color) }
    function beat(n) { Motion.reduced = false; for (var i = 0; i < n; ++i) Motion.stepped(1 / 30) }
}''' % QUrl.fromLocalFile(os.path.join(Q, "yourpc")).toString()
STAGE = STAGE.replace('import "%s"' % QUrl.fromLocalFile(os.path.join(Q, "yourpc")).toString(), 'import "%s"\nimport "%s"' % tuple(QUrl.fromLocalFile(os.path.join(Q, "yourpc", *p)).toString() for p in ((), ("parts",))))
v = QQuickView()
v.engine().addImportPath(Q)
v.engine().addImageProvider("air", AirArt())
back = Back()
v.rootContext().setContextProperty("backend", back)
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "Stage.qml")
    open(f, "w", encoding="utf-8").write(STAGE)
    v.setSource(QUrl.fromLocalFile(f))
for e in v.errors(): print(e.toString())
root = v.rootObject()
if root is None: sys.exit("FAIL it loads")
tick()                                     # never shown: only the numbers count
def call(name, *a):
    root.setProperty("ask", ""); root.setProperty("ask", json.dumps([name, *a]))
    r = root.property("answer")
    return json.loads(r) if r else None

def words():
    """The labels beside an opened part. It is made in the background: wait for it."""
    t = time.time()
    while time.time() - t < 5:
        tick()
        ls = json.loads(call("lines", False))
        if ls: return ls
    return []

def meet(a, b):
    """Two pieces of line cross, or lie on each other."""
    (p, q), (r, s) = a, b
    f = lambda i, j, k: (j[0] - i[0]) * (k[1] - i[1]) - (j[1] - i[1]) * (k[0] - i[0])
    if f(p, q, r) * f(p, q, s) < -1e-6 and f(r, s, p) * f(r, s, q) < -1e-6: return True
    return abs(p[1] - q[1]) < 0.01 and abs(r[1] - s[1]) < 0.01 and abs(p[1] - r[1]) < 1.4 and min(max(p[0], q[0]), max(r[0], s[0])) - max(min(p[0], q[0]), min(r[0], s[0])) > 1
def wrong(ls):
    ls = list({(l["name"], str(l["p"])): l for l in ls}.values())
    seg = lambda l: list(zip(l["p"], l["p"][1:]))
    return [(a["name"], b["name"]) for i, a in enumerate(ls) for b in ls[i + 1:] if any(meet(x, y) for x in seg(a) for y in seg(b))]

# ---- the list itself: every part inside its case
lap = H.load_chassis()["laptop"]
keys = [k for k in lap if k != "_about"]
over = lambda a, b, m=3: min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > m and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > m
out, on = [], []
for k in keys:
    t = H._template(lap, k); c = t["case"]
    b = {"ram": t["ram"] + [110, 44], "m2": t["m2"] + [100, 16], "cpu": t["cpu"], "gpu": t["gpu"], "battery": t["battery"]}
    out += [(k, n) for n, r in b.items() if r[0] < c[0] or r[1] < c[1] or r[0] + r[2] > c[0] + c[2] or r[1] + r[3] > c[1] + c[3]]
    n = list(b)
    on += [(k, x, y) for i, x in enumerate(n) for y in n[i + 1:] if over(b[x], b[y])]
chk("every laptop of the list: all parts lie inside the case", not out, out)
chk("... and not on each other", not on, on)

# ---- the lines, on every laptop: closed, and with every part open
closed, opened, seen = [], [], 0
call("load", True)
for k in keys:
    t = H._template(lap, k)
    for drives, gpu in ((["nvme"], True), (["hdd"], True), (["nvme", "nvme"], False), (["ssd"], False)):
        L = pc("laptop", drives)
        L["chassis"].update(key=k, laptop=t, level="family")
        L["gpu"]["discrete"] = gpu
        call("give", L, live(max(1, len(t.get("fans", [])))))
        ls = json.loads(call("lines", True)); seen += len(ls)
        closed += [(k, drives, gpu, w) for w in wrong(ls)]
        for p in json.loads(call("parts")):
            if drives != ["nvme"] and p not in ("hdd", "m2sata", "ssd", "drive"): continue        # the others are the same with every drive
            for to in ((1, 2) if p in ("cpu", "gpu") else (1,) if p == "pipes" else (2,)):
                call("open", p, to)
                ls = words(); seen += len(ls)
                opened += [(k, drives, p, to, w) for w in wrong(ls)] + ([(k, p, to, "no words")] if not ls else [])
                call("shut"); tick()
chk("laptops: the lines of the closed map never cross (%d labels looked at)" % seen, not closed and seen > 1500, closed[:8])
chk("laptops: ... nor beside an opened part", not opened, (len(opened), opened[:8]))
call("load", False)
closed, opened = [], []
for drives, sticks in ((["nvme"], 2), (["nvme", "nvme", "ssd", "hdd"], 4), (["hdd"], 1), (["ssd", "hdd"], 2)):
    call("give", pc("desktop", drives, sticks, "NVIDIA GeForce RTX 4070"), live(0))
    tick()
    closed += [(drives, w) for w in wrong(json.loads(call("lines", True)))]
    for p in json.loads(call("parts")):
        for to in ((1, 2) if p in ("cpu", "gpu") else (1,) if p == "pipes" else (2,)):
            call("open", p, to)
            ls = words(); opened += [(drives, p, to, w) for w in wrong(ls)] + ([(p, to, "no words")] if not ls else [])
            call("shut"); tick()
chk("desktops: the lines never cross", not closed, closed)
chk("desktops: ... nor beside an opened part", not opened, opened)

# ---- the colour of the warm air: a processor that jumps does not make it flicker
call("beat", 5)
cols = []
for i in range(300):                                    # five minutes, one reading a second, 52 to 69 degrees and back
    cols.append(call("heat", 60 + (9 if i % 3 == 0 else -8 if i % 7 == 0 else 0))); call("beat", 30)
chk("a jumping temperature below 'warm' leaves the air in one colour", len(set(cols)) == 1, sorted(set(cols)))
for i in range(120): call("heat", 78 + i % 5); call("beat", 30)
warm = call("heat", 78)
chk("... really warm: another colour", warm != cols[-1])
n = []
for i in range(120): n.append(call("heat", 70 + (3 if i % 2 else -3))); call("beat", 30)
chk("... around the limit it does not go to and fro", len(set(n)) == 1, set(n))
for i in range(200): call("heat", 50); call("beat", 30)
chk("... cool again: the cool colour is back", call("heat", 50) == cols[-1])
read = lambda *p: open(os.path.join(Q, "yourpc", *p), encoding="utf-8").read()
chk("the panel beside the map reads the same newest numbers as the map", "cpu = cpuN, gpu = gpuN" in read("Panel.qml") and "Clock.live.now" in read("Panel.qml"))
print("FAILED" if bad else "all ok")
sys.exit(1 if bad else 0)
