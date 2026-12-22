# -*- coding: utf-8 -*-
"""1.41.1 fixes from the reference: one source for fans / today's traffic / "readable", the baseline's words in the PC
check, two graph overlays in line, short suggestions."""
import os, re, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lmonitor.engine as E
from lmonitor.engine import NetUsage, Missing, PartGrades, CoolingSmart, Insights
from lmonitor.backend import Backend
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = ("lmonitor", "qt", "qml")
bad = 0


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def chk(name, ok):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name)


# ---- today's traffic: one number
class Meter:
    today_file = ""             # nothing kept from an earlier read
    def __init__(self, s): self.s = s
    def slots(self, since=0.0): return [x for x in self.s if x[0] >= since]


now = time.time()
day = NetUsage.day_start(now)
nu = NetUsage(Meter([(day - 600, 5, 5), (day + 1, 100, 20)]))
nu.error = "admin"          # Windows' records cannot be read here
b = Backend.__new__(Backend)
b.net_usage = nu
MB = 1024 ** 2
chk("today without Windows' records: Lmonitor's own count since midnight", b.net_today()[:2] == (100, 20))
nu.rows, nu.newest, nu.version = [(day, "a.exe", 700 * MB, 34 * MB), (day - 7200, "a.exe", 9 * MB, 0)], now + 5, 1
chk("a new reading of Windows' records is used at once", b.net_today() == (700 * MB, 34 * MB, "734.0 MB"))
b.settings, nu.loaded = {"language": "en"}, now
v = b.net_usage_view(7)
chk("the Network usage page shows the same number", v["bars"][-1]["text"] == v["dayTotal"] == b.net_today()[2] == "734.0 MB")

# ---- what can be read: one rule
S = Missing.state
chk("readable: a reading / only no game in front = ok", S("cpu", {"cause": "admin"}, True) == "ok" and S("fps", {"cause": "nogame"}, False) == "ok")
chk("readable: no admin = missing, still starting = wait", S("fps", {"cause": "admin"}, False) == "missing" and S("cpu", {"cause": "reading"}, False) == "wait")
ob, br = read(*Q, "components", "Onboarding.qml"), read("lmonitor", "qt", "bridge.py")
chk("the first-run check and the Overlay page ask the same", "d.can" in ob and 'can.get(k) == "missing"' in br and "cpu_sensor" not in ob + br)

# ---- fans: one source, one form
F = [("CPU fan", 2500), ("GPU fan", 2800)]
chk("PC check writes both fans", PartGrades.fans(F, {}, [])["lines"][0][0] == "Fan speed now: 2500 / 2800 rpm.")
chk("fans at 0 stand still, no '0, 0'", "standing still" in PartGrades.fans([("a", 0), ("b", 0)], {}, [])["lines"][0][0])
be = read("lmonitor", "backend.py")
live = be[be.index("def yourpc_live"):be.index("def _yp_cores")]
chk("Home reads the fans from fan_list", "self.fan_list()" in live and "AsusFans.read()" not in live)
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlEngine, QQmlComponent
app = QGuiApplication.instance() or QGuiApplication([])
eng = QQmlEngine()
c = QQmlComponent(eng)
c.setData(b'import QtQml\nimport "fmt.js" as F\nQtObject { property var r: [F.fans([2500, 2800]), F.fans([]), F.fans([800, 900, 1400, 1000]), F.caps("NVMe C:"), F.caps("Fans"), F.rpm(2800)] }',
          QUrl.fromLocalFile(os.path.join(ROOT, *Q, "yourpc", "x.qml")))
o = c.create()
r = o.property("r")
r = r.toVariant() if hasattr(r, "toVariant") else r
chk("fmt.js: fans / names with their own capitals", list(r) == ["2500 / 2800 rpm", "\u2014", "800 - 1400 rpm", "NVMe C:", "FANS", "2800 rpm"])
for p in (("pages", "HardwarePage.qml"), ("pages", "GraphsPage.qml"), ("yourpc", "LaptopScene.qml"), ("yourpc", "Panel.qml")):
    t = read(*Q, *p)
    chk(p[1] + ": F.fans", "F.fans(" in t and 'fmt.js" as F' in t)


# ---- the last cooling test in the PC check
def test(score, first=False, kind="gpu"):
    rel = {"score": score, "first": first, "parts": [{"k": "temp", "points": score - 100}]}
    return {"kind": kind, "gpu_score": 99, "score": 99, "rel": dict(rel, vs=CoolingSmart.standing(rel))}


def line(t, k="gpu"):
    c = PartGrades.chip(k, [], {}, [t], {})
    return c["grade"], [x[1] for x in c["lines"]]


chk("same as the baseline", line(test(100)) == ("A", ["آخرین آزمون خنک‌کننده: مثل اولین آزمونت."]))
chk("worse: B, much worse: C", line(test(90))[0] == "B" and line(test(75))[0] == "C" and "10% بدتر از اولین آزمونت" in line(test(90))[1][0])
chk("the baseline itself gives no grade", line(test(100, True))[0] is None)
chk("another part's test says nothing", not any("آخرین آزمون" in x for x in line(test(100), "cpu")[1]))
chk("no x / 100 left", "/ 100." not in read("lmonitor", "engine", "reports.py"))

# ---- two graph overlays
from lmonitor.qt.overlay import hud_place, HUD_MARGIN as M, HUD_GAP as G
A = (0, 0, 1920, 1080)
one = hud_place(1727, 0, 192, 466, A)
chk("never on the screen's edge", one == (1920 - 192 - M, M))
two = hud_place(1727, 470, 192, 236, A, (*one, 192, 466))
chk("the second one under the first, on the same line", two == (one[0], one[1] + 466 + G))
chk("both at the same place: one under the other", hud_place(*one, 192, 466, A, (*one, 192, 466)) == (one[0], one[1] + 466 + G))
x, y = hud_place(*one, 192, 700, A, (*one, 192, 700))
chk("no room under or over: beside it", (x, y) == (one[0] - G - 192, M))
chk("far away: left where it was put", hud_place(100, 500, 192, 236, A, (*one, 192, 466)) == (100, 500))

# ---- suggestions: short items
ses = [{"game": "g.exe", "display": "Game", "start": float(t), "duration": 600, "avg_fps": float(f)} for t, f in ((1000, 60), (2000, 60), (6000, 90), (7000, 90))]
items = Insights.build(ses, [{"key": "windows", "label": "Windows build", "before": "1.1", "after": "1.2", "t": 5000.0}], now=9000.0)
chk("the change and the game are two items", {"Windows build changed.", "Game now has about 50% more FPS than before."} <= {i["text"] for i in items})
chk("one short line of detail each", all(len(i["why"]) < 90 and i["why"].count(". ") <= 1 for i in items))

# ---- layout
ov, art = read(*Q, "pages", "OverlayPage.qml"), read(*Q, "components", "WhatsNewArt.qml")
chk("Overlay: no large preview, one card with the grid and F9", "CornerPreview" not in ov and 'objectName: "placeCard"' in ov and "PosGrid" in ov and "f9Row" in ov)
chk("What's New: every slide's picture exists", all('"%s"' % s["art"] in art for e in E.WhatsNew.ENTRIES[:1] for s in e["slides"]))
print("RESULT:", "ALL OK" if not bad else "%d FAILED" % bad)
sys.exit(1 if bad else 0)
