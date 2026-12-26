"""1.44.0: the Hardware pages do less - the saved cooling tests, the "ready?" check and the PC check's cards are told only when they changed."""
import json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from lmonitor import engine as E
from lmonitor.backend import Backend as B
from lmonitor.engine.coolingsmart import Precheck
from lmonitor.qt.tools import Tools
from PySide6.QtCore import QCoreApplication
app = QCoreApplication.instance() or QCoreApplication([])
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)

path = os.path.join(tempfile.mkdtemp(), "cooling_tests.json")
test = lambda w, n: {"name": n, "when": w, "kind": "cpu", "score": 80, "cpu_end": 80, "line": {"t": [0, 1], "c": [40, 80]}, "chart": {}}
json.dump([test(1000.0, "one"), test(2000.0, "two")], open(path, "w"))
class Bk(B):
    cooling_test = None                 # (a property of the real one)
b = Bk.__new__(Bk)
b.cooling_test = ct = E.CoolingTest(path)
a1 = b._cooling_saved()
chk("the saved tests, the newest first, without their charts", [x["name"] for x in a1] == ["two", "one"] and not any("line" in x or "chart" in x for x in a1))
chk("an untouched file is not worked out again", b._cooling_saved() is a1)
ct.tag(2000.0, "After cleaning")
chk("a tag shows at once", b._cooling_saved()[0]["tags"] == ["After cleaning"])
ct.delete(1000.0)
chk("a deleted test is gone at once", [x["name"] for x in b._cooling_saved()] == ["two"])
chk("the file keeps its charts", "line" in ct.load_all()[0])

class Fake:
    precheck = Precheck()
t = Tools.__new__(Tools)
Tools.__init__(t, Fake(), None)
told = []
t.coolingSavedChanged.connect(lambda: told.append("saved")); t.coolingPreChanged.connect(lambda: told.append("pre"))
st = {"saved": [{"when": 1}], "state": "idle"}
t._split_cooling(st)
t._split_cooling({"saved": [{"when": 1}]})
chk("the list is told once and leaves the state", told == ["saved"] and st == {"state": "idle"} and t.coolingSaved == [{"when": 1}])
Fake.precheck.feed({"c_temp": 50, "g_temp": 40, "c_use": 2}, 1.0)
t._poll_pre(); t._poll_pre()
chk("the ready check has its own signal", told == ["saved", "pre"] and t.coolingPre["idle"]["c"] == 50)

class Rep:
    report = busy = last = checking = None
    folder = staticmethod(lambda: "")
class No:
    result = busy = when = running = None
    version = 0
b.reports, b.slowdown, b.scanner = Rep(), No(), No()
b._when = lambda x: ""
b.part_facts = lambda: 1 / 0            # it only has to go on: the cards are empty then
from lmonitor import backend as BM
E.Logger.error = staticmethod(lambda *a, **k: None)
r1, r2 = b.tools_reports(), b.tools_reports()
chk("the same cards keep their number", r1["parts_rev"] == r2["parts_rev"] == 1)
lay = {"kind": "laptop", "cpu": {"name": "X"}, "ram": {"sticks": [8]}}
chk("a changed part is still seen after a visit to PC check", b._parts(lay) != b._parts(dict(lay, ram={"sticks": [8, 8]})))

pg = lambda n: open(os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", n), encoding="utf-8").read()
c, h, r = pg("CoolingTestPage.qml"), pg("HardwarePage.qml"), pg("ReportsPage.qml")
chk("the page reads the list and the check apart", "tools.coolingSaved" in c and "tools.coolingPre" in c and "d.saved" not in c)
chk("nothing to click is built from a list that comes new with every reading", not any("model: page.d." + k in c for k in ("tags", "mark_names")) and "page.d.heavy" not in c)
chk("the slow line takes a slow beat", "page.stepping && !page.hurry" in c and "page.stepping && page.hurry" in c)
chk("the check's cards wait for a new number", "d.parts_rev === partsRev" in r)
chk("one size for a drive", '["Size", page.driveSize(modelData.size_gb)]' in h)
pc = open(os.path.join(ROOT, "lmonitor", "qt", "qml", "components", "PlainChart.qml"), encoding="utf-8").read()
fa = open(os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
chk("a level line from each mark, to the next one or the end of the load", "to: page.markEnd(i)" in c and "src.load_secs || chartEnd" in c and "function valueAt" in pc)
chk("only the temperature is tinted", 'markTints: page.chartKind === "temp" ? [Tokens.orange, Tokens.good] : []' in c)
chk("its two sentences are there in Persian", all('"%s": ' % x in fa for x in ("The two numbers at a mark: the temperature at that moment, then what it became. Orange means hotter, green means cooler.", "The two numbers at a mark: the value at that moment, then what it became.")))
chk("the numbers at a mark: then and now, in a colour of their own", 'objectName: "markLevel"' in pc and "color: Tokens.text } } } }" in pc and "tellFrom" in c)
op, sg, pz = (open(os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", x + ".qml"), encoding="utf-8").read() for x in ("OptimizerPage", "StoragePage", "PersonalizePage"))
chk("Optimizer: a new reading fills the rows, it does not build them again", "model: page.o." not in op and "model: (page.o.startup || []).length" in op)
chk("Storage: the question about a file stays with that file", 'model: page.largeKey === "" ? [] : page.largeKey.split(' in sg and "tools.storRecycle(la.one.path)" in sg)
chk("Settings: what moves stands together", pz.index('title: "Motion"') < pz.index('"liteMode"') < pz.index('title: "Animations"') < pz.index('title: "Start animation"') < pz.index('title: "Appearance"'))
chk("the Optimizer's list has one name in Persian", "تغییرهای تا الان" not in fa and '"Changes so far": "تغییرهای قبلی"' in fa)
yq = lambda *a: open(os.path.join(ROOT, "lmonitor", "qt", "qml", *a), encoding="utf-8").read()
yp, dp, lv, da = yq("yourpc", "YourPcPage.qml"), yq("yourpc", "Panel.qml"), yq("yourpc", "LivePanel.qml"), yq("pages", "Dashboard.qml")
chk("Home: a part this PC does not have is not opened", "if (!partKnown(part)) return" in yp and all("function canOpen(part)" in yq("yourpc", f) for f in ("LaptopScene.qml", "DesktopScene.qml")))
chk("Home: a tile without its part has no hand and no click", "enabled: uc.can;" in lv and lv.count("can: lp.canOpen(") == 2)
chk("Home: a closing panel keeps its own words, a hidden one works out nothing", 'if (part === "") return' in dp and "visible ? content(shown) : blank" in dp)
chk("Classic: the greeting follows the clock, the drives turn yellow as on Storage", "var tick = page.d, h = new Date()" in da and "(dv.use || 0) > 80 ? Tokens.warn" in da)
real = B(); real.sample(); real.yourpc_open = True; d = real.dashboard()
chk("the package of every second carries only what a page reads", not ({"status", "safe", "user"} & set(d)) and "hist" not in d["yp"] and "hist" not in d["network"] and "hist" not in d["cards"]["cpu"])
chk("a clock that Windows only estimates is marked on every page", "approx" in d["yp"]["cpu"] and "cpu.approx" in dp and "yc.approx" in yq("pages", "HardwarePage.qml") and "uc.about" in lv)
sp = yq("pages", "SessionsPage.qml")
from lmonitor.engine import SessionStore, SessionRecorder
import time as _t
now, st = _t.time(), SessionStore(os.path.join(tempfile.mkdtemp(), "s.db"))
row = lambda exe, at, **k: dict({"game": exe, "start": now - at, "duration": 600, "avg_fps": 60.0, "low1": 50.0, "live": False, "findings": []}, **k)
smp = lambda n, last: {"t": [now - 9000 + 2 * i for i in range(n)], "fps": [60] * (n // 2) + [last] * (n - n // 2)}
one = st.save(row("a.exe", 9000), smp(300, 60))
own = st.save(row("prog.exe", 5000, watch=True, prog={"cpu": [1, 2], "ram": [0.1, 0.2], "total": 16}), smp(300, 60))
real.session_store, real._sparks, real._smart = st, {}, {}
def look():
    g = real.smart_gen; real.tools_sessions(); t = _t.time()
    while real._smart_busy and _t.time() - t < 10: _t.sleep(0.01)
    return real.smart_gen - g
first, again = look(), [look() for _ in range(3)]
chk("Sessions: a watched program does not make the list be worked out for ever %s" % again, first == 1 and again == [0, 0, 0])
chk("Sessions: the file for an AI also works for a watched program", len(real.session_ai_text(own)) > 500)
st.update(one, row("a.exe", 9000, duration=1200), smp(600, 30)); look()
line = [x for g in real.session_groups() for x in g["sessions"] if x["id"] == one][0]["spark"]
chk("Sessions: a game that went on has the small line of its whole time", line[-1] == 30 and line[0] == 60)
chk("one name for a full hour", B.total_time(3600) == "1 h" and B.total_time(3660) == "1 h 1 min" and "0 min" not in sp)
chk("Sessions: a line opened by a click is closed again at the next visit", sp.count("Binding on open { value: !!page.rows.") == 5 and "open: !!page.rows" not in sp)
chk("Sessions: a half-written name or note does not wait for the next visit", "flick.contentY = 0; fresh()" in sp and "renaming = false; noting = false }" in sp)
from lmonitor.engine.hotkey import Hotkey as HK
from lmonitor.qt import overlay as OV
held = lambda *k: lambda vk: vk in k
chk("Overlay: Alt + F9 is NVIDIA's key, Shift + F9 while running is still ours", HK.others("F9", held(0x12, 0x78)) and not HK.others("F9", held(0x10, 0x78)) and not HK.others("Alt+F9", held(0x12, 0x78)))
class _S:
    def __init__(self, d): self.d = d
    def geometry(self): return OV.QRect(0, 0, 2048, 1229)
    def devicePixelRatio(self): return self.d
def kept(d, x):
    h = OV._Place(); s = _S(d); h.b = type("B", (), {"settings": {}, "set_many": lambda q, v: q.settings.update(v)})(); h.bridge = type("R", (), {"settingsTouched": lambda q: None})()
    qa, OV.QGuiApplication = OV.QGuiApplication, type("Q", (), {"primaryScreen": staticmethod(lambda: s)})
    try: h._keep_place(s, x, x)
    finally: OV.QGuiApplication = qa
    return h._own_place(s)
chk("Overlay: it stays where it was dropped, on scaled screens too", all(kept(d, x) == (x, x) for d in (1.0, 1.25, 1.5, 1.75, 2.0) for x in range(300)))
ovp = open(os.path.join(ROOT, "lmonitor", "qt", "overlay.py"), encoding="utf-8").read()
brp = open(os.path.join(ROOT, "lmonitor", "qt", "bridge.py"), encoding="utf-8").read()
chk("Overlay: no slide in Lite mode, Power saver or without Windows' animations", ovp.count("self.bridge.calm()") == 2 and all(x in brp[brp.index("def calm("):][:400] for x in ("ui_solid", "motion", "sys_anim")))
chk("Overlay: a setting is told before the thread reads again", brp.index("self._overlay_now()\n        self._ov_wake.set()") > 0)
chk("Overlay: the graph of a minute draws ten pictures a second, not sixty", "hud.visible && !hud.slow" in yq("components", "GraphHud.qml"))
real._watch, real._watch_t, real.off_now = None, 0.0, frozenset({"g_use"})
chk("Overlay: what was off before it was switched off is not shown as now", real.overlay_view({}, simple=True)["off"] == [])
# ---- the second pass over the Hardware group
import threading, time
ct2 = E.CoolingTest(os.path.join(tempfile.mkdtemp(), "cooling_tests.json"))
for i in range(4): ct2.save(test(float(i), "t%d" % i))
real_load = ct2.load_all
ct2.load_all = lambda: (real_load(), time.sleep(0.05))[0]                  # wide enough for two threads to meet
ts = [threading.Thread(target=f) for f in (lambda: ct2.save(test(9.0, "new")), lambda: ct2.tag(1.0, "After cleaning"), lambda: ct2.delete(2.0))]
[x.start() for x in ts]; [x.join() for x in ts]
left = real_load()
chk("saving, tagging and deleting at once: no change is lost", sorted(x["when"] for x in left) == [0.0, 1.0, 3.0, 9.0] and next(x for x in left if x["when"] == 1.0).get("tags") == ["After cleaning"])
class Bk2:
    cooling_test = E.CoolingTest(path)
t2 = Tools.__new__(Tools); Tools.__init__(t2, Bk2(), None)
chk("no test yet: nothing to show", t2.coolingUnseen() is False)
Bk2.cooling_test.result = {"score": 80}
chk("a test that ended elsewhere is shown once", [t2.coolingUnseen(), t2.coolingUnseen()] == [True, False])
Bk2.cooling_test.result = {"score": 80}
chk("... and the next one again", t2.coolingUnseen() is True)
c, r = pg("CoolingTestPage.qml"), pg("ReportsPage.qml")
chk("a running test keeps its own chart: the saved ones are away and do not open", "if (running) return" in c[c.index("function openSaved("):][:120] and "visible: !page.running" in c[c.index("id: lower\n"):][:80])
chk("one chart at a time", c.count("sourceComponent: TestChart {}") == 2 and "active: page.running;" in c and "active: page.inner &&" in c)
chk("saving a report is not a check", "d.checking === true" in r and "scanning === true || busy" not in r and b.tools_reports()["checking"] is None)
pages = [open(os.path.join(ROOT, "lmonitor", "qt", "qml", *x), encoding="utf-8").read() for x in (("pages", "CoolingTestPage.qml"), ("pages", "SessionsPage.qml"))]
chk("a right-click menu finds its place in one way", "function openAt(" in open(os.path.join(ROOT, "lmonitor", "qt", "qml", "components", "PopMenu.qml"), encoding="utf-8").read() and not any("function settle(" in p for p in pages))
# ---- the second pass over Graphs and Network usage
from lmonitor.engine import NetUsage, NetMeter
import lmonitor.engine.network as N
from lmonitor.qt.bridge import Bridge
now = time.time(); d0 = NetUsage.day_start(now); yest = NetUsage.day_start(d0 - 43200)
m = NetMeter(os.path.join(tempfile.mkdtemp(), "n.db"))
nu = NetUsage(m); nu.rows, nu.loaded, nu.newest = [(d0, "a.exe", 100, 1), (d0 - 3600, "a.exe", 10, 0), (yest, "b.exe", 5, 0), (yest - 3600, "b.exe", 900, 0), (NetUsage.day_start(d0 + 129600), "c.exe", 7, 0)], now, now
chk("Network: each hour lies in its own day, nothing of another one", [(x["down"], x["up"]) for x in nu.days(2, now)] == [(15, 0), (100, 1)])
hrs, progs = nu.day(yest)
chk("Network: a day's hours and programs", hrs[23]["down"] == 10 and hrs[0]["down"] == 5 and [(p["name"], p["down"]) for p in progs] == [("a.exe", 10), ("b.exe", 5)])
tries = []
class _B: net_usage = nu; settings = {"language": "en"}; TODAY_EVERY = 999
class _Br:
    _nu_poll, netUsageDay = Bridge._nu_poll, Bridge.netUsageDay
    _b = _B(); _nu = {"days": 7, "day": None, "hour": -1, "part": -1, "seen": 1, "lang": "en", "t": time.monotonic()}
    _nu_build = lambda self: None
    _nu_view = {"bars": [{"start": yest}, {"start": d0}]}
br, real_api = _Br(), N.WinApi
N.WinApi = type("W", (), {"is_admin": staticmethod(lambda: True)})
N.Logger = type("L", (), {"error": staticmethod(lambda *a, **k: None)})
nu.loaded, nu._load = now - 4000, lambda: (tries.append(1), 1 / 0)
for _ in range(10): br._nu_poll(); time.sleep(0.01)
N.WinApi = real_api
chk("Network: a read that failed is not started again and again", len(tries) == 1)
br.netUsageDay(yest); a = br._nu["day"]; br.netUsageDay(d0)
chk("Network: today stays today after midnight", a == yest and br._nu["day"] is None)
json.dump({"newest": now, "rows": [[d0, "a.exe", 5, 5]]}, open(m.today_file, "w"))
nu2 = NetUsage(m); had = nu2._kept_today(now); nu2.forget()
chk("Network: a deleted history leaves nothing of today behind", had is not None and nu2._kept_today(now) is None)
from lmonitor.graphs import GraphHistory
real.settings.data["graph_lines"] = ["fan:F"]
class _T:
    interval, snap, _last = 1.0, {"c_temp": 50}, None
real.telemetry, real.hud_hist, real.graph_fast, real._hud_t, real._hud_fan_t = _T(), GraphHistory(keys=B.HUD_KEYS, keep=330), False, 0.0, 0.0
real.fps = type("F", (), {"alive": False})(); t0 = time.time() - 30
for i in range(20): real.telemetry.snap = {"c_temp": 50}; real._fan_wait = {"F": 2000.0 + i}; real.hud_tick(t0 + i)
real.graph_fast = True
real.fan_list = lambda **k: ([("F", 2100.0)], time.time())
real.gpu = type("G", (), {"available": False, "read": lambda s, *a, **k: (None,) * 5, "hot": lambda s: None})()
real.hud_tick(t0 + 20)
fan = [v for v in real.graph_series(60)["fans"]["F"] if v is not None]
chk("Graphs: the minute of fan speeds from before the page was opened stays on the chart", len(fan) >= 38)
g = pg("GraphsPage.qml")
chk("Graphs: 'Now' is only a reading of the last seconds", "line(shownD, key).slice(-Math.ceil(" in g)
print("ALL OK" if not bad else "%d FAILED" % bad)
sys.exit(1 if bad else 0)
