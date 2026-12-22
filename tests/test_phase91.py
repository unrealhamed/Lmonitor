"""1.41.1, fixes from the app reference: one kind of digits and dates, no shell programs as games, background programs
only when they really pressed the PC, "All measurements" as cards, and the smart cooling test (ends on a plateau, tells
heat from the power limit, scores against this PC's first test, compares only like with like)."""
import json, math, os as _os, re, sys, tempfile, time
sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import lmonitor.engine as E
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
Q = ("lmonitor", "qt", "qml")
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL " + name)
def read(*p):
    with open(_os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()
SA, SV, CS, CT = E.SessionAnalyzer, E.SessionView, E.CoolingSmart, E.CoolingTest

# ---- texts
fa = read(*Q, "Lmonitor", "fa.js")
chk("Persian texts: one kind of digits", not re.search("[\u06f0-\u06f9\u066a\u066b]", fa))
bad_fmt = []
import ast, glob
fine = re.compile(r"%(?:%|[-+ 0#]*\d*(?:\.\d+)?[sdfgixr])")
for p in glob.glob(_os.path.join(ROOT, "lmonitor", "engine", "*.py")):
    for n in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
            for c in ast.walk(n.left):
                if isinstance(c, ast.Constant) and isinstance(c.value, str) and "%" in fine.sub("", c.value):
                    bad_fmt.append((_os.path.basename(p), c.lineno))
chk("every %% format is a valid one %s" % bad_fmt, not bad_fmt)

# ---- shell programs are not games
low = {x.lower() for x in E.FpsMonitor.SHELL}
chk("LockApp, explorer and the shell hosts are never games", {"lockapp.exe", "explorer.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "textinputhost.exe"} <= low and low <= {x.lower() for x in E.SessionRecorder.IGNORE})
st = E.SessionStore(_os.path.join(tempfile.mkdtemp(), "s.db"))
for g in ("LockApp.exe", "Game.exe"):
    st.save({"game": g, "start": time.time() - 900, "end": time.time(), "duration": 900.0}, {k: [] for k in E.SessionRecorder.KEYS})
chk("saved LockApp sessions are hidden", [x["summary"]["game"] for x in st.list()] == ["Game.exe"])

st.save({"game": "Game2.exe", "start": time.time() - 90, "end": time.time(), "duration": 90.0, "avg_fps": 58.0, "low1": 43.0, "low01": None,
         "smart": {"play_avg": 60.0, "play_low1": 46.0, "play_low01": 30.0}}, {k: [] for k in E.SessionRecorder.KEYS})
sm = st.list()[0]["summary"]
chk("one 1% low everywhere: the played time's", (sm["avg_fps"], sm["low1"], sm["low01"]) == (60.0, 46.0, None))

# ---- background programs
s = {"apps": [{"name": "claude.exe", "cpu": 0.2, "mb": 1500}, {"name": "enc.exe", "cpu": 22.0, "mb": 300}], "ram": [50, 60], "mem_status": "ok"}
chk("0.2 % of the processor is not pressure, 22 % is", [a["name"] for a in SA.pressed(s)] == ["enc.exe"])
s2 = {"apps": [{"name": "claude.exe", "cpu": 0.2, "mb": 1500}], "ram": [80, 97], "mem_status": "possible"}
chk("1.5 GB counts only while the memory was short", [a["name"] for a in SA.pressed(s2)] == ["claude.exe"])

# ---- the smart cooling test, with a simple model of a PC
class Load:
    on = False
    running = property(lambda self: self.on)
    def start(self, limit): self.on, self.limit = True, limit
    def stop(self): self.on = False
path = _os.path.join(tempfile.mkdtemp(), "c.json")
def cond(**k): return dict({"ac": True, "plan": "Turbo", "slider": "", "apps": [], "idle": {"c": 45.0, "g": 40.0, "stable": True}}, **k)
def run(extra=0.0, cn=None, tau=0.03, never=False, fans=(3000.0,), hot=0.0, stop_cool=None):
    c = CT(path=path, load=Load(), gpu_load=Load())
    c.start("", "cpu", now=0, smart=True, cond=cn or cond(), tags=("Cooling pad", "nonsense"))
    t, phases = 45.0, []
    for i in range(1200):
        load = c.phase != "cool"
        w = 70 if i < 30 else 35
        goal = 45 + (w * 0.9 + extra + hot + (i * 0.028 if never else 0)) if load else 45
        t += (goal - t) * tau
        c.tick({"c_temp": min(t, 94.0), "c_clk": (3900 if i < 30 else 3000) if load else 900, "c_pow": w if load else 8, "c_use": 100, "g_temp": 45},
               fans=list(fans), now=i)
        if c.phase not in phases: phases.append(c.phase)
        if c.phase == "cool" and stop_cool is not None: c.stop("user")
        if c.state != "running": break
    if c.result: c.result["when"] = c.result["when"]
    time.sleep(0.01)
    return c, phases
c1, ph = run()
r = c1.result
chk("phases: warm-up, steady, cool-down", ph[:3] == ["warm", "steady", "cool"] and c1.state == "done")
chk("ends on a plateau, before the ten minutes", CS.MIN <= r["secs"] < CS.MAX and not c1.load.on)
chk("the load can never outlast the ten minutes", c1.load.limit <= CS.MAX + 10)
chk("two minutes of cooling down are measured", c1.cool[-1][0] - c1.rows[-1][0] >= CS.COOL and r["recovery"]["pct"] > 80)
chk("a clock that falls while cool: the power limit, not heat", [x["cause"] for x in r["limits"]] == ["power"] and r["limits"][0]["watts"] == 35 and not r["throttled"])
chk("the first test under these conditions is 100", r["rel"]["first"] and r["rel"]["score"] == 100)
chk("only known tags are kept", r["tags"] == ["Cooling pad"] and r["name"] == "")
c2, _ = run(extra=6)
r2 = c2.result
chk("a hotter second test scores under 100, with the reason", r2["rel"]["score"] < 95 and any(p["k"] == "temp" and p["points"] < 0 for p in r2["rel"]["parts"]))
chk("compared with the last similar test", c2.previous(r2)["when"] == r["when"])
c3, _ = run(cn=cond(plan="Silent"))
chk("another power mode: its own baseline, never compared by itself", c3.result["rel"]["first"] and c3.previous(c3.result) is None)
chk("... and a warning when compared by hand", any("power modes" in x[0] for x in CS.differs(r, c3.result)))
chk("on battery: a warning too", CS.differs(r, dict(r, cond=cond(ac=False))) and not CS.differs(r, r2))
c4, _ = run(never=True)
chk("no plateau: ten minutes at most", c4.rows[-1][0] == CS.MAX)
c5, _ = run(hot=22)
chk("a clock that falls at its heat range: heat, with when and how much", any(x["cause"] == "heat" and x["drop"] >= 15 for x in c5.result["limits"]) and c5.result["throttled"])
c6, _ = run(fans=(0.0,))
chk("fans that read 0 are said to read 0, and do not count", c6.result["fan"]["state"] == "zero" and any("0 rpm" in t[0] for t in CS.tips(c6.result))
    and not any(p["k"] == "fan" for p in c6.result["rel"]["parts"]))
c7, _ = run(fans=())
chk("no fan reading: unknown", c7.result["fan"]["state"] == "unknown")
c8, _ = run(stop_cool=True)
chk("skipping the cool-down keeps the result", c8.state == "done" and c8.result["score"] is not None and c8.result["recovery"] is None)
c9 = CT(path=path, load=Load(), gpu_load=Load()); c9.start("", "cpu", now=0, smart=True, cond=cond()); c9.tick({"c_temp": 60}, now=5); c9.stop("user")
chk("stopped by hand: no score, nothing saved", c9.result["score"] is None and c9.result["when"] not in [x["when"] for x in c9.load_all()])

# words
day = 86400
old, new = dict(r, when=1e9, cpu_end=70.0), dict(r, when=1e9 + 92 * day, cpu_end=74.0)
a = CS.against(new, old)
chk("4 degrees hotter than 3 months ago, same mode: dust is likely", a["tone"] == "warn" and "4° hotter than 3 months ago" in a["text"][0] and "Dust" in a["text"][0])
a = CS.against(dict(new, cond=cond(idle={"c": 49.0, "g": 40.0})), old)
chk("... but a warmer start explains it instead", "warmer room" in a["text"][0] and "Dust" not in a["text"][0])
chk("... and a few days are not dust", "Dust" not in CS.against(dict(new, when=1e9 + 3 * day), old)["text"][0])
c1.tag(r["when"], "After service"); c1.tag(r["when"], "Cooling pad")
chk("tags are switched on and off", next(x for x in c1.load_all() if x["when"] == r["when"])["tags"] == ["After service"])
for i in range(CT.KEEP + 3): c1.save({"name": "n%d" % i, "when": 5e9 + i})
chk("the baseline outlives the newest %d" % CT.KEEP, any(x["when"] == r["when"] for x in c1.load_all()))
chk("the saved results are plain JSON", isinstance(json.load(open(path, encoding="utf-8")), list))

from types import SimpleNamespace as NS
from lmonitor.backend import Backend
two = [dict(r, when=1.0, kind="gpu", gpu_end=77.0, clk_end=2274), dict(r, when=2.0, kind="gpu", gpu_end=75.0, clk_end=2183)]
cmp_ = Backend.cooling_compare(NS(cooling_test=NS(load_all=lambda: two), _cooling_item=lambda x: x), 2.0, 1.0)
chk("side by side: the older first, only the part that was under load", (cmp_["a"]["gpu_end"], cmp_["b"]["gpu_end"]) == (77.0, 75.0)
    and cmp_["a"]["clk_end"] is None and cmp_["b"]["clk_end"] is None and two[0]["clk_end"] == 2274)

# pre-check
p = E.Precheck()
for i in range(40): p.feed({"c_temp": 45 + (i % 2), "g_temp": 40, "c_use": 4}, i)
chk("a steady idle PC is ready", p.idle()["stable"] is True)
p = E.Precheck()
for i in range(40): p.feed({"c_temp": 75 - i * 0.6, "g_temp": 40, "c_use": 4}, i)
chk("one that still cools down is not", p.idle()["stable"] is False)
p.scan({1: ("game.exe", 0), 2: ("idle.exe", 0)}, 0.0, 10); p.scan({1: ("game.exe", 4 * 10 ** 7 * 5), 2: ("idle.exe", 10 ** 5)}, 4.0, 10)
chk("busy programs are named with their share", [(a["name"], a["cpu"]) for a in p.busy] == [("game.exe", 50.0)])
m = E.power_mode()
chk("Windows' power mode is read", set(m) == {"plan", "slider"} and isinstance(m["plan"], str))

# settings and page
d = E.Settings._clean(dict(E.deepcopy(E.Settings.DEFAULTS), cool_remind="x", cool_reminded=-4)) if hasattr(E, "deepcopy") else E.Settings._clean(dict(E.Settings.DEFAULTS, cool_remind="x", cool_reminded=-4))
chk("the reminder is off by default and cleaned", d["cool_remind"] is False and d["cool_reminded"] == 0 and E.Settings.DEFAULTS["cool_remind"] is False)
sp, cp, src = read(*Q, "pages", "SessionsPage.qml"), read(*Q, "pages", "CoolingTestPage.qml"), read("lmonitor", "engine", "coolingsmart.py")
chk("Sessions: game picker, colour legend, frame time tab, the band behind the chart", all(x in sp for x in ('objectName: "gamePicker"', 'objectName: "toneLegend"',
    'model: ["FPS", "Frame time", "Temperatures"]', "states: chartBox.runs.map")))
chk("Sessions: the cap is not repeated in a chip", 'Tr.t("Cap")' not in sp)
chk("Cooling page: pre-check, live chart, reasons, tags, share, reminder", all(x in cp for x in ('objectName: "coolPrecheck"', 'objectName: "coolChart"', 'objectName: "coolWhy"',
    "component TagPicker", 'objectName: "coolShare"', 'objectName: "coolRemind"')))
chk("measurement only: nothing in it sets a fan, clock or power value", not re.search(r"PowerSet|PowerWrite|setactive|SetFan|nvapi_set", src, re.I))
chk("only the design system's colours", not re.search(r'"#[0-9A-Fa-f]{3,8}"', sp + cp))
new_fa = ("Ready for a fair test?", "Smart length", "Steady", "Cooling down", "before", "after", "Frame time")
chk("Persian texts", all('"%s":' % k in fa for k in new_fa))
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
