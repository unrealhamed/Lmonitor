"""v1.31.5 - the Card's frame-time line: real frames on a fixed time scale, sliding smoothly; and no
mention of other operating systems anywhere.

- FpsMonitor.snapshot(want_graph, graph_secs): every frame of the newest graph_secs seconds (on the
  frames' own clock) + graph_gap (how long ago the newest of them ended). Without graph_secs:
  unchanged (the bar, sessions, the graph overlay).
- backend.overlay_read: the Card asks for OverlayModel.CARD_GRAPH_SECS s; overlay_view passes graph_gap.
- OverlayCard.qml FrameGraph: frames placed by their real duration, a new picture per reading, slid
  at the speed of time in between, a height scale that snaps to fixed steps; rings move smoothly."""
import os as _os, sys, time, types, threading
from collections import deque
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
import lmonitor.engine as E

# ---- 1. the frames of a time window
m = E.FpsMonitor.__new__(E.FpsMonitor)
m.lock = threading.Lock(); m.procs = {}; m._lags = deque(); m._target = None; m._want_t = 0.0
now = time.time()
p = E.FpsMonitor.ProcData(); p.name = "game.exe"; p.last = now
t = now - 5.0
while t < now - 0.1:                         # 5 s of frames at 100 FPS, ending 0.1 s ago
    t += 0.010; p.recent.append((t, 10.0))
m.procs[4242] = p
E.WinApi.foreground_pid = staticmethod(lambda: 4242)
fps, avg, low, ft, g = m.snapshot(True, 2.0)
chk("graph_secs: the frames of the newest 2 s up to now (190: the newest ended 0.1 s ago)", 185 <= len(g) <= 202)
chk("graph_gap: how long ago the newest frame ended", 0.05 <= m.graph_gap <= 0.2)
fps2, _a, _l, _f, g2 = m.snapshot(True)
chk("without graph_secs: unchanged (the newest GRAPH_POINTS frames)", len(g2) == E.Theme.GRAPH_POINTS)
chk("the FPS number does not depend on the graph", abs(fps - fps2) < 0.5 and 95 <= fps <= 105)
fast = E.FpsMonitor.ProcData(); fast.name = "fast.exe"; fast.last = now
t = now - 5.0
while t < now - 0.1:                          # 500 FPS: more than GRAPH_POINTS frames in 2 s
    t += 0.002; fast.recent.append((t, 2.0))
m.procs = {4242: fast}; m._trail = None
_f, _a, _l, _ft, g3 = m.snapshot(True, 2.0)
chk("high FPS: the window is still 2 s (not 300 frames)", len(g3) > 900)

# ---- 2. the backend asks for it only for the card
src = read("lmonitor", "backend.py")
chk("overlay_read: the card asks for CARD_GRAPH_SECS", "om.frames(card or om.show.get(\"graph\", False), OverlayModel.CARD_GRAPH_SECS)" in src
    and E.OverlayModel.CARD_GRAPH_SECS == 2.0)
chk("overlay_view passes graph_gap", '"graph_gap": texts.get("__graph_gap", 0.0)' in src)
om = E.OverlayModel.__new__(E.OverlayModel)
om.fps = types.SimpleNamespace(snapshot=lambda w, s=None: (120.0, 118.0, 90.0, 8.3, [8.3, 8.4]), graph_gap=0.12)
items, graph = om.frames(True, 2.0)
chk("frames(): __graph_gap with the window", items.get("__graph_gap") == 0.12 and graph == [8.3, 8.4])
items, graph = om.frames(True)
chk("frames(): nothing new without it", "__graph_gap" not in items)

# ---- 3. the line in QML
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_os.environ.setdefault("QT_QPA_FONTDIR", _os.path.join(_os.environ.get("WINDIR", "C:/Windows"), "Fonts"))
from PySide6.QtCore import QUrl, QObject, Property, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
app = QGuiApplication.instance() or QGuiApplication(sys.argv)
Q = _os.path.join(ROOT, "lmonitor", "qt", "qml")
class Fake(QObject):
    changed = Signal()
    @Property(int, notify=changed)
    def interval(self): return 1000
def walk(it):
    out = []
    for c in it.childItems():
        out.append(c); out += walk(c)
    return out
def settle(s=0.3):
    t0 = time.time()
    while time.time() - t0 < s: app.processEvents()
v = QQuickView(); v.engine().addImportPath(Q); v.rootContext().setContextProperty("backend", Fake())
v.setSource(QUrl.fromLocalFile(_os.path.join(Q, "components", "OverlayCard.qml")))
r = v.rootObject()
chk("card loads", r is not None and not v.errors())
if r is not None:
    v.setPosition(-9000, -9000); v.resize(400, 300); v.show()
    card = {"fps": "120", "ft": "8.3 ms", "c_temp": "67°C", "c_use": "88%", "g_temp": "63°C", "g_use": "69%",
            "r_use": "27%", "r_amt": "4.3/16GB"}
    r.setProperty("model", {"groups": [], "graph": [8.3] * 240, "graph_gap": 0.1, "card": card})
    settle(0.5)
    fg = [i for i in walk(r) if i.property("pps") is not None]
    chk("the card has the frame graph", len(fg) == 1 and fg[0].isVisible())
    if fg:
        fg = fg[0]
        chk("a 2 s window", fg.property("secs") == 2.0)
        chk("height scale: a fixed step (8.3 ms -> 25 ms)", abs(fg.property("topMs") - 25) < 0.01)
        r.setProperty("model", {"groups": [], "graph": [8.3] * 239 + [8.6], "graph_gap": 0.1, "card": card})
        settle(0.1)
        chk("a slightly different reading: the scale stays", abs(fg.property("topMs") - 25) < 0.01)
        cv = [c for c in fg.childItems() if c.metaObject().className().startswith("QQuickCanvas")][0]
        settle(0.08); x1 = cv.x(); settle(0.12); x2 = cv.x()
        chk("between readings the line slides left", x2 < x1 <= 0)
        settle(0.6)
        chk("...and stops at the next reading's distance (never runs past it)",
            abs(cv.x() + fg.property("room")) < 1.0)
        r.setProperty("model", {"groups": [], "graph": [8.3] * 240, "graph_gap": 0.1, "card": card})
        settle(0.08)
        chk("a new reading: a new picture, the slide starts again", cv.x() > -fg.property("room") * 0.8)
        r.setProperty("model", {"groups": [], "graph": [16.6] * 120, "graph_gap": 0.1, "card": card})
        settle(0.1)
        chk("60 FPS: the scale moves one step up (50 ms)", abs(fg.property("topMs") - 50) < 0.01)
    rings = [i for i in walk(r) if i.property("shown") is not None and i.property("frac") is not None]
    r.setProperty("model", {"groups": [], "graph": None, "card": dict(card, c_use="10%")})
    settle(0.05)
    cpu = [x for x in rings if abs(x.property("frac") - 0.10) < 0.001]
    chk("rings: the arc moves smoothly to a new reading", cpu and cpu[0].property("shown") > 0.11)
    settle(0.5)
    chk("...and ends exactly on it", cpu and abs(cpu[0].property("shown") - 0.10) < 0.001)

# ---- 4. no other operating system named anywhere
import re
# the names of another operating system and its font, spelled so they do not appear in this file
BANNED = re.compile("|".join(["m" + "ac ?" + "os", "s" + "an fr" + "ancisco"]), re.I)
hits = []
for base in ("lmonitor", "tests", "tools", "installer", "docs"):
    for dp, dn, fn in _os.walk(_os.path.join(ROOT, base)):
        dn[:] = [d for d in dn if d not in ("__pycache__", "design", "intro3d")]
        for f in fn:
            if f.endswith((".py", ".qml", ".js", ".md", ".iss", ".txt", ".json")) :
                txt = open(_os.path.join(dp, f), encoding="utf-8", errors="ignore").read()
                if BANNED.search(txt):
                    hits.append(f)
for f in ("README.md", "CONTRIBUTING.md"):
    if BANNED.search(read(f)):
        hits.append(f)
chk("no other operating system named in the app, tests, docs or README", not hits)

# ---- 5. version and What's new
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("version 1.31.5 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 31, 5))
e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.31.5")
chk("What's new 1.31.5 kept", e["version"] == "1.31.5")
chk("What's new in Persian", all('"%s":' % sl["title"] in fa and '"%s":' % sl["text"] in fa for sl in e["slides"]))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
