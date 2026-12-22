"""1.41.1 - one "today" for the network on every page, the live network speed, the place grid, the page actions, and the
smart session analysis: the cap and whose it is, what the PC could do without it, the limiter by name, the gain of a cap."""
import io, os as _os, re, sys, tempfile, time
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

import lmonitor.engine as E
from lmonitor.engine.network import NetMeter, NetUsage
from lmonitor.engine.winapi import WinApi
from lmonitor.backend import Backend

# ---- today: one function, one fallback
MB = 2 ** 20
now = time.time()
d0 = NetUsage.day_start(now)
if now - d0 < 3 * 3600:                                 # just after midnight there is no "earlier today": stand at noon of yesterday
    now = d0 - 12 * 3600
    d0 = NetUsage.day_start(now)
hr = lambda h: d0 + h * 3600
newest = now - 3600
real_admin, real_time = WinApi.is_admin, time.time
tmp = tempfile.mkdtemp()
def meter():
    m = NetMeter(path=_os.path.join(tmp, "netmeter.db"), read=lambda: {})
    return m
m = meter()
for t, d in ((d0 + 600, 500 * MB), (newest + 400, 100 * MB)):    # its own count: early today and after Windows' newest record
    m._pending[int(t // 300) * 300] = [d, 0]
m.flush(now)
class B:                                                # only what the two pages need of the backend
    TODAY_EVERY = Backend.TODAY_EVERY; USAGE_RANGES = Backend.USAGE_RANGES; DAY_PARTS = Backend.DAY_PARTS
    FA_DAYS, FA_MONTHS = Backend.FA_DAYS, Backend.FA_MONTHS
    settings = {"language": "en"}
    _size = staticmethod(Backend._size); _hours_text = staticmethod(Backend._hours_text)
    net_today, net_usage_view = Backend.net_today, Backend.net_usage_view
    _date_text, _hm_time, _day_name = Backend._date_text, Backend._hm_time, Backend._day_name
    def __init__(self, nu): self.net_usage, self._today = nu, (0.0, -1, (None, None, ""))
def same(b):
    b._today = (0.0, -1, (None, None, ""))
    home = b.net_today()[2]
    v = b.net_usage_view(7)
    return home, v["bars"][-1]["text"]
time.time = lambda: now
try:
    WinApi.is_admin = staticmethod(lambda: True)
    nu = NetUsage(m)
    b = B(nu)
    chk("before Windows' records are read: no too-low number on Home", nu.pending() and b.net_today()[2] == "")
    nu.rows, nu.newest, nu.loaded = [(d0, "chrome.exe", 8000 * MB, 0), (d0 - 86400, "chrome.exe", 77 * MB, 0)], newest, now
    nu.keep_today()
    h, p = same(b)
    chk("read: Home and Network usage show the same number (%s / %s)" % (h, p), h == p == E.fmt_size(8100 * MB))
    nu2 = NetUsage(meter())                             # the app started again: nothing read yet
    b2 = B(nu2)
    chk("after a restart: whole at once, from the kept records", not nu2.pending() and b2.net_today()[2] == h)
    nu2.error = "admin"                                 # and without administrator rights
    h2, p2 = same(b2)
    chk("without administrator rights: still the same number on both (%s / %s)" % (h2, p2), h2 == p2 == h)
    m.clear()
    nu3 = NetUsage(meter()); nu3.error = "admin"
    nu3.meter._pending[int((now - 60) // 300) * 300] = [100 * MB, 0]
    h3, p3 = same(B(nu3))
    chk("history deleted: only Lmonitor's own count, on both", h3 == p3 == E.fmt_size(100 * MB))
finally:
    WinApi.is_admin, time.time = staticmethod(real_admin), real_time
be = read("lmonitor", "backend.py")
lp, da, nu_q = read(*Q, "yourpc", "LivePanel.qml"), read(*Q, "pages", "Dashboard.qml"), read(*Q, "pages", "NetUsagePage.qml")
chk("Your PC, Classic and the page take it from the one function", '"today": self.net_today()[2]' in be and be.count("self.net_usage.today()") == 1
    and "lp.net.today" in lp and "page.net.today" in da)

# ---- live speed: units that fit, once a second
chk("Home's speeds: auto units, straight from the live readings", 'Scale.net(x, backend.settings.net_unit)' in lp and "toFixed(1) + \" MB/s\"" not in lp
    and 'lp.speed("net_down"' in lp and da.count('page.speed("net_down", page.net.down_bps)') == 2 and "Scale.net(x, backend.settings.net_unit)" in da)
class L:
    LIVE_KEYS = Backend.LIVE_KEYS; _now_numbers = Backend._now_numbers
    _now_held, _now_t, _net_now_t = None, 0.0, 0.0
    class telemetry: interval = 5.0
    def _now_fresh(self, live): return dict(live)
mono, clock = time.monotonic, [1000.0]
time.monotonic = lambda: clock[0]
try:
    o = L(); seen = []
    for i in range(5):
        seen.append(o._now_numbers({"net_down": i * 1000, "net_up": i, "c_use": i})); clock[0] += 1.0
finally:
    time.monotonic = mono
chk("the network moves every second, also with a 5 s Refresh interval", [x["net_down"] for x in seen] == [0, 1000, 2000, 3000, 4000] and {x["c_use"] for x in seen} == {0})

# ---- QML: the place grid, the refresh icon, the wide toggle
from PySide6.QtCore import QObject, QUrl, Qt, QPoint
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
from PySide6.QtQml import QQmlExpression
app = QGuiApplication.instance() or QGuiApplication([])
class Back(QObject): pass
view = QQuickView()
view.engine().addImportPath(_os.path.join(ROOT, *Q))
view.rootContext().setContextProperty("backend", Back())
src = """
import QtQuick
import Lmonitor
import "%s"
Item { width: 300; height: 260
  property string got: ""
  property int n: 0
  PosGrid { id: g; objectName: "g"; columns: 3; cells: ["tl","tc","tr","ml","mc","mr","bl","bc","br"]; value: "custom"; at: ({x: 0.93, y: 0.08}); onPicked: function (v) { got = v; value = v } }
  Disclose { id: di; objectName: "di"; y: 100; bar: true; icon: "graph"; text: "All numbers" }
  RefreshIcon { objectName: "ri"; y: 170; x: 40; onClicked: n++ }
}""" % QUrl.fromLocalFile(_os.path.join(ROOT, *Q, "components")).toString()
f = _os.path.join(tmp, "t.qml")
io.open(f, "w", encoding="utf-8").write(src)
view.setSource(QUrl.fromLocalFile(f)); view.show(); app.processEvents()
root = view.rootObject()
chk("the test page loads", root is not None)
if root is not None:
    g = root.findChild(QObject, "g")
    def ev(o, x):
        e = QQmlExpression(view.rootContext(), o, x); r = e.evaluate()
        return r[0] if isinstance(r, tuple) else r
    chk("Persian: a range stays in one piece", '\\u2013' in read(*Q, "Lmonitor", "Tr.qml").split("_ltrRun:")[1].split("\n")[0])
    chk("dragged: the nearest spot is marked", g.property("shown") == "tr")
    ev(g, "at = ({x: 0.5, y: 0.97})")
    chk("... and follows the drag", g.property("shown") == "bc")
    ev(g, "forceActiveFocus()"); app.processEvents()
    for k in (Qt.Key_Up, Qt.Key_Left, Qt.Key_Space): QTest.keyClick(view, k)
    chk("keyboard: arrows and Space pick a spot", root.property("got") == "ml" and g.property("shown") == "ml")
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(6 + 13, 6 + 9)); app.processEvents()
    chk("a click picks and marks it", root.property("got") == "tl" and g.property("shown") == "tl")
    di = root.findChild(QObject, "di")
    chk("All measurements: a button as wide as its column", di.property("width") == 300 and di.property("height") >= 40)
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(250, 120)); app.processEvents()
    chk("... that opens from anywhere on it", di.property("open") is True)
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(52, 182)); app.processEvents()
    chk("the refresh icon works", root.property("n") == 1)
op, st, rp, ses = (read(*Q, "pages", x + ".qml") for x in ("OptimizerPage", "StoragePage", "ReportsPage", "SessionsPage"))
chk("page actions sit with what they act on", "acts:" not in op + st + rp and "refresh: true" in op and 'objectName: "storRescan"' in st and "RefreshIcon" in nu_q)
chk("the Optimizer reads again each time it opens", 'if name == "opt" and not b.optimizer.busy' in read("lmonitor", "qt", "tools.py"))

# ---- the smart analysis: mocked sessions
S = E.SessionSmart
def make(n=300, fps=None, **cols):
    c = {"t": [1000.0 + 2 * i for i in range(n)], "fps": list(fps) if fps else [100.0] * n,
         "g_use": [70] * n, "c_use": [30] * n, "core": [50] * n, "fg": [True] * n, "ac": [True] * n, "io": [1.0] * n,
         "ft_med": [10.0] * n, "hitch": [0] * n, "sync": [0.0] * n, "g_plim": [False] * n, "g_therm": [False] * n,
         "c_temp": [70] * n, "c_clk": [4000] * n, "ram": [60] * n, "avail": [8.0] * n, "vram": [4] * n,
         "vram_total": [8] * n, "bg": [None] * n, "jit": [0.05] * n}
    c.update(cols)
    return c
n = 300
num = lambda t: [int(x) for x in re.findall(r"\d+", t)]
both = lambda xs: all(len(x) == 2 and x[0] and re.search("[\u0600-\u06ff]", x[1]) for x in xs)
summ = {"duration": 1800, "g_temp": [62, 70], "c_temp": [71, 80], "g_pow": [55, 70]}
free = [{"fps": 60.0, "when": ["20 Dec", "20 دسامبر"], "g_temp": 60, "c_temp": 70, "g_pow": 50, "secs": 900},          # capped too: says nothing
        {"fps": 119.0, "capped": True, "when": ["18 Dec", "18 دسامبر"], "g_temp": 74, "c_temp": 80, "g_pow": 98, "secs": 1900}]

cap = S.analyze(make(fps=[60.0] * n, g_use=[45] * n, core=[48] * n), None, 144)
j = S.judge(cap, summ, free)
t = S.tips(j)
chk("capped with headroom: a 60 cap on a 144 Hz screen", cap["cap"] == {"fps": 60, "kind": "limit"} and j["verdict"][0] == "The game was smooth the whole time. The game was locked at 60 FPS.")
chk("... about 110-120, from the earlier session, with its number and day", (j["head"]["lo"], j["head"]["hi"], j["head"]["basis"]) == (110, 120, "sessions")
    and "about 115 FPS" in t[0][0] and "115" in t[0][1])
chk("... one odd slow session does not set the range", S.headroom(cap, [{"fps": x} for x in (90.0, 119.0, 120.0, 120.0, 118.0)])["lo"] == 110)
chk("... what the cap gains: only real differences", j["gain"] == {"g_temp": 12, "c_temp": 9, "g_pow": 43} and "graphics card stayed 12° cooler" in t[1][0] and "With this FPS lock" in t[1][0])
chk("... options, not a push", "to 115" in t[2][0] and "fine as it is" in t[2][0] and "همین 60 خوب است" in t[2][1] and not any("VRR" in x for y in t for x in y))
chk("... in both languages", both(t) and both([j["verdict"], j["lim"]["text"], j["lim"]["why"]]))
chk("the limiter: the cap, with the load as evidence", j["lim"]["key"] == "cap" and j["lim"]["conf"] == "high" and "45%" in j["lim"]["why"][0] and "48%" in j["lim"]["why"][0])
chk("whose cap: uneven frames = the game's, very even = the driver's, with RTSS running = RTSS", cap["cap_src"] == "game"
    and S.analyze(make(fps=[60.0] * n, g_use=[45] * n, jit=[0.004] * n), None, 144)["cap_src"] == "driver"
    and S.analyze(make(fps=[60.0] * n, g_use=[45] * n, jit=[0.004] * n), None, 144, True)["cap_src"] == "rtss"
    and S.analyze(make(fps=[60.0] * n, g_use=[45] * n, jit=[None] * n), None, 144)["cap_src"] is None)
j2 = S.judge(cap, summ, [])
chk("no uncapped session: a rough range from the load, said as such", j2["head"]["basis"] == "load" and 60 < j2["head"]["lo"] < j2["head"]["hi"] and j2["gain"] is None
    and "rough guess" in S.tips(j2)[0][0])
none = S.judge(S.analyze(make(fps=[60.0] * n, g_use=[None] * n, core=[None] * n, c_use=[None] * n), None, 144), summ, [])
chk("no basis: it says so, no number", none["head"]["basis"] is None and "do not know" in S.tips(none)[0][0] and not num(S.tips(none)[0][0]) and "without the cap" not in none["verdict"][0])

tight = S.judge(S.analyze(make(fps=[60.0] * 200 + [46.0 + i % 9 for i in range(100)], g_use=[93] * 200 + [99] * 100), None, 144), summ, [])
t = S.tips(tight)
chk("capped and GPU-bound: no room above the cap is promised", tight["main"] == "cap" and not S.roomy(tight) and "without the cap" not in tight["verdict"][0]
    and not any("smoother" in x[0] for x in t))
gpu = S.analyze(make(fps=[60.0 + (i % 40) for i in range(n)], g_use=[98] * n), None, 144)
chk("uncapped and GPU-bound: named, with a tip", gpu["lim"]["key"] == "gpu" and "98%" in gpu["lim"]["why"][0] and "graphics settings" in S.tips(gpu)[0][0])

cpu = S.analyze(make(fps=[50.0 + (i % 30) for i in range(n)], g_use=[60] * n, core=[97] * n), None, 144)
chk("uncapped and CPU-bound: the busiest core", cpu["cap"] is None and cpu["lim"]["key"] == "cpu" and "busiest part of the processor was 97% busy" in cpu["lim"]["why"][0]
    and "heavy for the processor" in S.tips(cpu)[0][0] and S.judge(cpu, summ, free) == cpu)
bg = S.analyze(make(fps=[50.0 + (i % 30) for i in range(n)], g_use=[60] * n, core=[97] * n, bg=[["update.exe", 35.0, 0.0] if i % 3 == 0 else None for i in range(n)]), None, 144)
chk("a background app that kept the processor busy: named", bg["lim"]["key"] == "bg" and "update.exe" in bg["lim"]["why"][0] and "update.exe" in S.tips(bg)[0][0])
hot = S.analyze(make(fps=[50.0 + (i % 30) for i in range(n)], g_use=[90] * n, g_therm=[True] * n), None, 144)
chk("thermal throttling: the driver said it, the cooling tip first", hot["lim"]["key"] == "thermal" and hot["lim"]["conf"] == "high" and "Heat slowed" in hot["verdict"][0]
    and "cooling test" in S.tips(hot)[0][0])
bat = S.analyze(make(fps=[50.0 + (i % 30) for i in range(n)], ac=[False] * n), None, 144)
chk("on battery: named, plug in first", bat["lim"]["key"] == "battery" and "Plug" in S.tips(bat)[0][0] and "battery" in bat["verdict"][0])
vs = S.judge(S.analyze(make(fps=[59.9] * n, g_use=[40] * n, sync=[1.0] * n), None, 60), summ, free)
t = S.tips(vs)
chk("V-Sync on a 60 Hz screen: the screen is the limit, nothing to raise", vs["cap"]["kind"] == "vsync" and "V-Sync" in vs["verdict"][0] and "without the cap" not in vs["verdict"][0]
    and "60 frames" in t[0][0] and not any("smoother" in x[0] for x in t))
chk("synced frames at 60 on a 144 Hz screen: a limiter, not V-Sync", S.analyze(make(fps=[60.0] * n, g_use=[45] * n, sync=[1.0] * n), None, 144)["cap"]["kind"] == "limit")
chk("tips are text only", 'name: "bolt"' not in ses and "id: tipLine; x: 16" in ses and 'objectName: "limiterWhy"' in ses)
chk("at most five tips, none twice", all(len(x) <= 5 and len({y[0] for y in x}) == len(x) for x in map(S.tips, (j, j2, tight, gpu, cpu, bg, hot, bat, vs))))

# ================================================================ polish: like with like, no broken line
import time as _t
from lmonitor.backend import Backend as B
chk("an unknown cap type is left out, a found one is said", "not measured" not in str(S.analyze(make(fps=[60.0] * n, g_use=[45] * n, jit=[None] * n), None, 144)["lim"]["why"])
    and "اندازه‌گیری نشده" not in str(j["lim"]["why"]) and "set in the game itself" in cap["lim"]["why"][0])
old = dict(cap, cap_src=None, lim=dict(cap["lim"], text=["FPS cap (whose limit it is was not measured)", "x"]))
chk("... also in a session saved with the older words", "not measured" not in S.today(old, 600)["lim"]["why"][0])
u = j["usual"]
chk("capped: the normal above the cap comes from the same sessions as the range", u["kind"] == "above" and j["head"]["lo"] <= u["fps"] <= j["head"]["hi"])
chk("... none: no chip", "usual" not in j2 and "usual" not in none)
b = B.__new__(B); b.session_store = E.SessionStore(_os.path.join(E.Paths.CFG_DIR, "t97.db")); b._smart = {}
t0 = _t.time() - 90000
def put(k, fps, main, game="g.exe", smart=True):
    s = {"game": game, "start": t0 + k * 4000, "end": t0 + k * 4000 + 600, "duration": 600, "avg_fps": fps, "low1": fps * 0.7}
    if smart:
        s["smart"] = {"v": S.VERSION, "main": main, "share": {main: 1.0}, "play_fps": fps, "play_secs": 600, "lim": None, "drops": [], "cap": {"fps": fps, "kind": "limit"} if main == "cap" else None}
    return b.session_store.save(s, {"t": []})
ids = [put(0, 100.0, "gpu"), put(1, 102.0, "gpu"), put(2, 60.0, "cap"), put(3, 101.0, "cpu"), put(4, 80.0, "gpu"), put(5, 60.0, "cap"), put(6, 55.0, None, smart=False)]
b.settings = {"game_names": {}}; b.game_name = b.file_name = lambda x: x
g = b.session_groups()[0]; tone = {x["id"]: x["tone"] for x in g["sessions"]}
chk("held at its cap: as expected, never slower", [tone[ids[i]] for i in (2, 5)] == ["same", "same"])
chk("without a cap: against the ones without a cap only", [tone[ids[i]] for i in (0, 1, 3, 4)] == ["same", "same", "same", "low"] )
chk("not known whether a cap held it: no colour", tone[ids[6]] == "" and g["status"] == "")
r = b.session_report(ids[4])
chk("the chip of a session without a cap: the uncapped normal", r["smart"]["usual"] == {"kind": "free", "fps": 101.0, "n": 3})
rc = b.session_report(ids[5])
chk("a capped one: the faster sessions, inside the range", rc["smart"]["usual"]["kind"] == "above" and rc["smart"]["head"]["lo"] <= rc["smart"]["usual"]["fps"] <= rc["smart"]["head"]["hi"])
chk("'Compared with your earlier sessions' never sets a capped one against faster ones", not any(x["better"] is False for x in rc["trend"]))
h = B._no_holes
chk("live line: a short hole is joined, a long one lies at 0", h([None, 10.0, None, 20.0, None, None, None, None, 8.0, None], 3) == [None, 10.0, 15.0, 20.0, 0.0, 0.0, 0.0, 0.0, 8.0, None])
chk("... nothing is made up without readings", h([None] * 5, 3) == [None] * 5 and h([], 3) == [])
chk("tips take the whole width, under what happened and why (1.42.0)", ses.index("id: twoCol") < ses.index('objectName: "tipsBlock"') < ses.index("id: detailsOpen") and "twoCol.cw" not in ses[ses.index('objectName: "tipsBlock"'):ses.index("id: detailsOpen")])

from lmonitor.qt.bridge import Bridge
class _Nu:
    TODAY_EVERY = 999
    def __init__(self): self.net_usage = type("N", (), {"version": 1})(); self.settings = {"language": "fa"}; self.n = 0
    def net_usage_view(self, *a): self.n += 1; return {"lang": self.settings["language"]}
class _Br:
    _nu_build, _nu_poll = Bridge._nu_build, Bridge._nu_poll
    netUsageChanged = type("S", (), {"emit": lambda self: None})()
    def __init__(self): self._b = _Nu(); self._nu = {"days": 7, "day": None, "hour": -1, "part": -1, "seen": -1}
br = _Br(); br._nu_build(); br._nu_poll(); once = br._b.n; br._b.settings["language"] = "en"; br._nu_poll()
chk("the open Network usage page follows the language", once == 1 and br._nu_view == {"lang": "en"})
print("RESULT:", "ALL OK" if not bad else "%d FAILED" % bad)
sys.exit(1 if bad else 0)
