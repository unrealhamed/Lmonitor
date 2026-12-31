"""1.42.0, last round:
- an overlay (bar, dashboard, graphs) takes the mouse only while Lmonitor's own window is in front
- Optimizer > Battery saver works on laptops that have only their maker's power modes, and is not shown on a desktop PC
Nothing of Windows is changed here: powercfg and the readings are stood in for."""
import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import lmonitor.engine as E
from lmonitor.qt import overlay as ov

ok = bad = 0


def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    if not cond:
        print("FAIL", name)


# ---- 1. dragging, both kinds of overlay
class Geo:
    def __init__(self, w): self.w = w
    def contains(self, p): return self.w.px <= p[0] < self.w.px + 100 and self.w.py <= p[1] < self.w.py + 50


class Win:
    px, py = 10, 10
    def isVisible(self): return True
    def geometry(self): return Geo(self)
    def x(self): return self.px
    def y(self): return self.py
    def winId(self): return 0            # no real window: the guard has nothing to hold


class Bridge:
    front = True
    def app_front(self): return self.front


mouse, held = [20, 20], set()
real = ov.QCursor, ov.WinApi.key_down
ov.QCursor = type("C", (), {"pos": staticmethod(lambda: tuple(mouse))})
ov.WinApi.key_down = staticmethod(lambda k: k in held)
for cls in (ov.OverlayHost, ov.HudHost):
    log = []
    kind = type("T", (ov._Drag,), {"apply": lambda s: log.append("apply"), "saveMoved": lambda s: log.append("save"),
                                   "_through": lambda s, on: log.append("through" if on else "takes"), "_grab_changed": lambda s: None})
    h, n = kind(), cls.__name__
    h.win, h.bridge, h.state = Win(), Bridge(), "shown"
    h._drag_setup()
    chk(n + " uses the shared rule", issubclass(cls, ov._Drag) and "want_grab" not in vars(cls) and "_grab_check" not in vars(cls))
    h.bridge.front = False
    h._grab_check()
    held.add(0x11); h._grab_check(); held.clear()
    chk(n + ": a game in front, also with Ctrl held: the mouse goes through", log == [] and not h.grab)
    h.bridge.front = True
    h._grab_check()
    chk(n + ": Lmonitor in front: it takes the mouse", h.grab and log == ["takes"])
    h.dragStart(); held.add(1); h.win.px = 60; mouse[0] = 70; h._grab_check()
    chk(n + ": nothing is saved while it moves", log == ["takes"] and h.grab)
    held.clear(); h._grab_check()
    chk(n + ": let go: the new place is remembered", log == ["takes", "save", "apply"] and not h._drag)
    log.clear(); h.dragStart(); h._grab_check()
    chk(n + ": a plain click moves nothing", "save" not in log)
    h.bridge.front = False; log.clear(); h._grab_check()
    chk(n + ": back to the game: goes through again", log == ["through"] and not h.grab)
ov.QCursor, ov.WinApi.key_down = real
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
chk("no move button left", "MoveRow" not in rd(*Q, "pages", "OverlayPage.qml") and "setMoving" not in rd("lmonitor", "qt", "bridge.py"))
chk("both windows tell when a drag starts", "backend.dragStart(-1)" in rd(*Q, "OverlayWindow.qml") and "backend.dragStart(w.slot)" in rd(*Q, "HudWindow.qml"))

# ---- 2. Battery saver
PM = E.PowerManager
PM._ask = staticmethod(lambda: None)      # (1.46.0: Windows is asked first; here the stood-in powercfg answers)
T, SI = "6fecc5ae-f350-48a5-b669-b472cb895ccf", "64a64f24-65b9-4b56-befd-5ec1eaced9b3"
state = {"active": T, "at": {T: 30, SI: 30}, "keeps": True}


def run(args):
    if args[0] == "/list":
        return 0, "\n".join("Power Scheme GUID: %s  (%s)%s" % (g, n, " *" if state["active"] == g else "") for g, n in ((SI, "Silent"), (T, "Turbo")))
    if args[0] == "/getactivescheme":
        return 0, "Power Scheme GUID: %s  (%s)" % (state["active"], "Silent" if state["active"] == SI else "Turbo")
    if args[0] == "/setactive":
        state["active"] = args[1]
    elif args[0] == "/setdcvalueindex" and state["keeps"]:
        assert args[2:4] == [PM.SUB_SAVER, PM.SAVER_AT]
        state["at"][args[1]] = int(args[4])
    return 0, ""


class Log:
    def __init__(self): self.rows = []
    def add(self, r): r = dict(r, id=len(self.rows) + 1); self.rows.append(r); return r["id"]
    def load(self): return self.rows
    def update(self, i, **k): self.rows[i - 1].update(k)


keep = PM.run, PM.saver_at
PM.run, PM.saver_at = staticmethod(run), staticmethod(lambda g: state["at"].get(g))
o = E.Optimizer(Log())
o.refresh = lambda: None
o.plans = PM.plans()
steps = o.preset_steps("battery")
chk("a laptop without Windows' Power saver mode: the maker's quiet mode + the energy saver", [s[1] for s in steps] == ["power", "saver"] and not o.preset_note("battery"))
r = o.apply_preset("battery")
chk("both are done and read back", r["ok"] and state["active"] == SI and state["at"] == {T: 30, SI: 100})
o.plans = PM.plans()
chk("then nothing is left to do", o.preset_steps("battery") == [])
for row in reversed(list(o.log.rows)):
    chk("undo: " + row["kind"], o.revert(row["id"])["ok"])
chk("everything is as before", state["active"] == T and state["at"] == {T: 30, SI: 30})
state["keeps"] = False
r = o.set_saver(SI)
chk("Windows did not keep it: said so, not claimed", not r["ok"] and o.log.rows[-1]["status"] == "failed")
PM.run, PM.saver_at = keep
o.plans = [{"guid": PM.BALANCED, "name": "Balanced", "active": True}]
chk("only Balanced: no 'not available'", o.preset_note("battery") == "")
from lmonitor.backend import Backend
b = Backend.__new__(Backend)
b._layout = {"kind": "desktop"}
chk("a desktop PC has no battery choice, also on a UPS", not b.has_battery())
b._layout = {"kind": "laptop"}
chk("a laptop has it", b.has_battery())
chk("asked before the choice is shown", 'name == "battery" and not self.has_battery()' in rd("lmonitor", "backend.py"))
fa = rd(*Q, "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % t in fa for t in (E.Optimizer.SAVER_TITLE, E.Optimizer.PRESETS[2][2], "Windows does not have this setting here.",
                                                   "Windows did not keep the change. Nothing was changed.")))
# ---- PC check: one big number, what is left to say, and a picture (1.42.0)
import types
from lmonitor.qt.tools import Tools
G = E.PartGrades
_s = lambda t, r=60: {"c_temp": [0, t], "g_temp": [0, 60], "ram": [0, r]}
cpu = G.chip("cpu", [_s(70)] * 5, {}, [], {})
chk("PC check: the number is not said twice", cpu["fig"]["v"] == "70°" and cpu["say"] == [["Its temperature in games is fine.", "دمایش در بازی‌ها خوب است."]])
hot = G.chip("cpu", [_s(97)] * 5, {}, [], {})
warm = G.chip("cpu", [_s(70)] * 5, {"status": "warmer", "diff": 8}, [], {})
chk("PC check: the number is coloured only when it is the reason", hot["fig"]["worst"] is True and warm["grade"] == "C" and warm["fig"]["worst"] is False)
chk("PC check: for B / C the reason comes first", hot["say"][0] == hot["why"] and warm["say"][0] == warm["why"])
bat = G.battery(73, [])
chk("PC check: battery", bat["fig"]["v"] == "73%" and bat["fig"]["worst"] and bat["say"][0] == ["The battery is a little worn.", "باتری کمی فرسوده شده."] and len(bat["say"]) == 2)
ram = G.ram([_s(70, 95)] * 5)
chk("PC check: memory almost full = its number is the reason", ram["grade"] == "B" and ram["fig"]["worst"] and not G.ram([_s(70)] * 5)["fig"]["worst"])
fan = lambda fans, tests=(): next(p for p in G.build({"fans": fans, "tests": list(tests)})["parts"] if p["key"] == "fans")
two = fan([("CPU fan", 2000), ("GPU fan", 3000)], [{"fan_max": 4000}])
chk("PC check: a fan seen faster than usual moves the end of the bar", two["fig"]["v"] == "3000 rpm" and [f["part"] for f in two["fans"]] == [0.5, 0.75] and two["fan_scale"] == 4000 and not two["fan_usual"])
lap = next(p for p in G.build({"fans": [("CPU fan", 2800)], "tests": [{"fan_max": 2800}], "laptop": True})["parts"] if p["key"] == "fans")
chk("PC check: the fastest speed seen is not full speed", lap["fan_scale"] == 6000 and lap["fan_usual"] and 0.4 < lap["fans"][0]["part"] < 0.5)
_r = lambda i, t: {"c_temp": [0, t], "ram": [0, 60], "ref": {"id": i, "name": "G", "when": "x"}}
_g = [_r(i, 60 + i) for i in range(5)] + [_r(9, None)]
chk("PC check: each column knows its game, also when one was not measured", [r["id"] for r in G.chip("cpu", _g, {}, [], {})["refs"]] == [0, 1, 2, 3, 4]
    and len(G.ram(_g)["refs"]) == len(G.ram(_g)["trend"]) == 6)
_t = types.SimpleNamespace(_sess_open=(3, 9), _sess_want=-1)
Tools.sessionWanted(_t, 5)
chk("PC check: a click opens that session once, then the open one again", [Tools.sessionStart(_t, [9, 5, 3]), Tools.sessionStart(_t, [9, 5, 3])] == [5, 3])
Tools.sessionWanted(_t, 77)
chk("PC check: a deleted session is not asked for again", Tools.sessionStart(_t, [9, 5, 3]) == 3 and _t._sess_want == -1)
chk("PC check: many fans: four bars, and the text says how many there are", len(fan([("Fan %d" % i, 900) for i in range(6)])["fans"]) == 4
    and "6 fans" in fan([("Fan %d" % i, 900) for i in range(6)])["fig"]["label"][0])
chk("PC check: fans standing still", fan([("CPU fan", 0)])["fig"]["v"] == "0 rpm" and fan([("CPU fan", 0)])["fans"][0]["part"] == 0)
chk("PC check: no data, no number", all(p["fig"] is None and len(p["say"]) == 1 for p in G.build({})["parts"]))
allp = [cpu, hot, warm, bat, ram, two, G.storage([{"name": "C:", "mount": "C:", "free_pct": 5}, {"name": "S", "health": "Healthy"}], [])]
chk("PC check: number labels and sentences in both languages", all(x[0] and x[1] for p in allp for x in [p["fig"]["label"]] + p["say"]))

# ---- PC check: one button, one check
import threading
import types
from lmonitor.qt.tools import Tools
seen = []
rep = types.SimpleNamespace(busy=False, checking=False, build=lambda: seen.append("report"))
def _run(fn):
    if rep.busy:
        return False
    rep.busy = True
    rep.t = threading.Thread(target=lambda: (fn(), setattr(rep, "busy", False)))
    rep.t.start()
    return True
rep.run = _run
slow, scan = types.SimpleNamespace(busy=False), types.SimpleNamespace(running=False)
def _slow():
    seen.append("slow"); slow.busy = True
    threading.Timer(0.5, lambda: (seen.append("slow done"), setattr(slow, "busy", False))).start()
scan.start = lambda: seen.append("scan")
me = types.SimpleNamespace(_b=types.SimpleNamespace(reports=rep, slowdown=slow, scanner=scan, slowdown_start=_slow), _bump=lambda k: None)
Tools.pcCheck(me)
Tools.pcCheck(me)                       # a second press while it runs starts nothing
rep.t.join(10)
chk("one press: right now first, the scan after it, then the report; never twice", seen == ["slow", "slow done", "scan", "report"] and rep.checking is False)

# ---- Sessions: how big the slow moments were, a dot in the list, the drops under the chart
from lmonitor.engine import SessionReport, SessionSmart
D = lambda at, secs, why="a": {"at": at, "secs": secs, "ref": 60, "low": 40, "conf": "high", "cause": "gpu", "text": [why, why], "tip": None}
S4 = {"drops": [D(1, 4), D(2, 2), D(3, 2, "b"), D(4, 2)], "play_secs": 1084}
chk("drops: slow seconds against the time played", SessionSmart.drop_sum(S4, 1291) == ["Slow for 10 seconds in 18 minutes of play.", "روی‌هم 10 ثانیه از 18 دقیقه بازی کند بود."])
chk("drops: hours and minutes", SessionSmart.drop_sum({"drops": [D(1, 300)]}, 7500) == ["Slow for 5 minutes in 2 hours and 5 minutes of play.", "روی‌هم 5 دقیقه از 2 ساعت و 5 دقیقه بازی کند بود."])
chk("no drops, or no time known: nothing is said", SessionSmart.drop_sum({}, 900) is None and SessionSmart.drop_sum(S4 | {"play_secs": None}, None) is None)
gr = SessionReport.drop_groups(S4["drops"])
mix = SessionReport.drop_groups([dict(D(1, 4), cause="unknown"), D(2, 2)])
chk("a drop without a known reason is not listed, the others keep their place on the chart",
    SessionReport.drop_groups([dict(D(1, 4), cause="unknown")]) == [] and [d["n"] for g in mix for d in g["items"]] == [1])
chk("every drop keeps its place on the chart", sorted(d["n"] for g in gr for d in g["items"]) == [0, 1, 2, 3] and gr[1]["items"][0]["n"] == 2 and "n" not in S4["drops"][0])
_sp = open(os.path.join("lmonitor", "qt", "qml", "pages", "SessionsPage.qml"), encoding="utf-8").read()
chk("what happened, where, what to do, why (the user's order, 2026-12-23)", _sp.index('"verdict"') < _sp.index('"sessionChart"') < _sp.index('"smartDrops"') < _sp.index('"tipsBlock"') < _sp.index('"whyRow"')
    < _sp.index('"trendLine"') < _sp.index('"heatRow"') < _sp.index('"sessionDetails"'))
chk("two columns in a wide window, only when there were drops", "two: width >= 980 && dropsBox.groups.length > 0" in _sp and "twoCols" not in _sp)
chk("comparing reads the session just picked, not the one before", "tools.sessionCompare(sel, others[0])" in _sp and "tools.sessionCompare(sel, other)" not in _sp)
chk("the list: only a dot for a game that was not smooth", "visible: !!row.se.rough" in _sp)

print("%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
