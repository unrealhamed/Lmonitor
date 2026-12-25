"""1.41.1 - what the installed app showed on a real laptop
- cooling test: idle-priority load (internet and VPN kept working), a real graphics load with "both", no score for an
  idle card, a clock held by the power limit is not bad cooling
- PresentMon's FrameType / PC latency columns are asked for; lock screen ignored; quitting is no drop; own cap not slow
- battery wear from Windows' report, drive temperature fallback, Persian lines that start with Latin letters"""
import io, os as _os, sys, tempfile, threading, ctypes
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()
import lmonitor.engine as E
from lmonitor.engine import coolingtest as C
CT, S = E.CoolingTest, E.SessionSmart

got = []
def prio():
    C.CpuLoad5._yield_to_all()
    k = ctypes.windll.kernel32
    k.GetCurrentThread.restype = ctypes.c_void_p
    k.GetThreadPriority.argtypes = [ctypes.c_void_p]
    got.append(k.GetThreadPriority(k.GetCurrentThread()))
t = threading.Thread(target=prio); t.start(); t.join()
chk("processor load: idle priority", got == [-15])
src = read("lmonitor", "engine", "coolingtest.py")
chk("both load loops take it", src.count("self._yield_to_all()") == 2)

class L:
    def __init__(self, log, n): self.on, self.log, self.n = False, log, n
    @property
    def running(self): return self.on
    def start(self, s): self.on = True; self.log.append(self.n)
    def stop(self): self.on = False
def run(kind, secs, **snap):
    log = []
    c = CT(path=_os.path.join(tempfile.mkdtemp(), "a.json"), load=L(log, "cpu"), gpu_load=L(log, "gpu"))
    c.start("x", kind, now=0); c.load.ease, c._ease = 1.0, lambda t: None        # (its readings do not answer to the load: test 110)
    for s in range(secs + 1):
        c.tick({k: (v(s) if callable(v) else v) for k, v in snap.items()}, now=s)
    return c, log
c, log = run("both", 60, c_temp=60, g_temp=40, g_use=12)
chk("graphics window starts first; an idle card ends the test without a score", log == ["gpu", "cpu"] and c.state == "stopped"
    and c.reason == "gpu_idle" and c.result["verdict"] == "g_idle" and c.result["score"] is None and not c.load.on)
c, _ = run("both", 300, c_temp=60, g_temp=70, g_use=97, c_clk=lambda s: 4000 if s < 35 else 2600, g_clk=2300, c_pow=35)
chk("a cool processor held by its power limit keeps its score", c.state == "done" and c.result["cpu_score"] == 100)
c, _ = run("cpu", 300, c_temp=90, c_clk=lambda s: 4000 if s < 35 else 2600)
chk("... a hot one that slows down loses points", c.result["cpu_score"] < 40)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts of the new results", all(x in fa for x in ("The graphics card's test did not start.", "The PC lets the processor use only about")))

fp = read("lmonitor", "engine", "fps.py")
chk("PresentMon is asked for frame types and PC latency", '"--track_frame_type"' in fp and '"--track_pc_latency"' in fp)
chk("the lock screen is not a game", "lockapp.exe" in E.SessionRecorder.IGNORE)
n = 300
base = {"t": [1000.0 + 2 * i for i in range(n)], "g_use": [60] * n, "c_use": [30] * n, "core": [50] * n, "fg": [True] * n}
f = [60.0] * n; f[-2] = f[-1] = 20.0
chk("quitting the game is not a drop", S.analyze(dict(base, fps=f), None, 144)["drops"] == [])
f = [60.0] * n; f[150] = f[151] = 20.0
r = S.analyze(dict(base, fps=f), None, 144)
chk("... a drop in the middle still is", len(r["drops"]) == 1)
r["drops"].append(dict(r["drops"][0], at=596))
chk("saved analyses follow the same rule", len(S.today(r, 598)["drops"]) == 1 and "slowed down once" in S.today(r, 598)["verdict"][0])
be = read("lmonitor", "backend.py")
chk("a session at the player's own cap is not marked slow", 'get("main") == "cap"' in be)

chk("battery: Windows' report when the first question fails", "powercfg /batteryreport" in read("lmonitor", "engine", "appinfo.py")
    and "battery_wmi" in be)
chk("drive temperature: Windows' own reading as a fallback", "tp = wt[str(d.get" in be)
ex = E.PartGrades.split_scan([{"id": "startup", "area": "Startup", "sev": "notice", "title": "x"}])[1]
chk("Good to know: a plain sentence in both languages", len(ex[0]["plain"]) == 2 and all(ex[0]["plain"]))
chk("Persian engine lines are marked right-to-left", all("Tr.line(pair[1])" in read("lmonitor", "qt", "qml", "pages", p)
    for p in ("SessionsPage.qml", "ReportsPage.qml")))
hw = read("lmonitor", "qt", "qml", "pages", "HardwarePage.qml")
chk("Hardware: this computer under the parts", hw.index("---- the parts") < hw.index("---- this PC") < hw.index("---- the warnings"))
chk("names with accented letters stay in one piece in Persian lines (Ragnarok with o-umlaut)",
    read("lmonitor", "qt", "qml", "Lmonitor", "Tr.qml").count("\\u00C0-\\u024F") >= 4)
chk("a slower but cool processor is not said to have kept its speed", "The processor stayed cool enough while fully busy." in be and "The processor stayed cool enough while fully busy." in fa)
chk("graphics load: the picture's numbers cannot run away (it went black)", "clamp(m * v + add" in read("lmonitor", "qt", "qml", "gpuload.frag"))
# ---- no time limit, hot spot, gliding bars
def endless(secs, stop=True, **snap):
    c = CT(path=_os.path.join(tempfile.mkdtemp(), "a.json"), load=L([], "cpu"), gpu_load=L([], "gpu"))
    c.start("x", "gpu", now=0, endless=True)
    for s in range(secs + 1): c.tick(snap, now=s)
    st = c.state
    if stop: c.stop("user")
    return c, st
c, st = endless(700, g_temp=70, g_hot=82, g_use=98, g_clk=2300)
chk("no time limit: still running after 5 minutes, a full result when the person ends it", st == "running" and c.state == "done"
    and c.result["gpu_score"] == 100 and c.result["endless"] and c.result["secs"] == 700 and len(c.load_all()) == 1)
c, st = endless(100, g_temp=70, g_hot=82, g_use=98)
chk("... stopped before five minutes: no score", c.result["score"] is None and c.result["verdict"] == "stopped")
c, _ = endless(400, g_temp=70, g_hot=100, g_use=98, g_clk=2300)
chk("hot spot 30 above the card's temperature lowers the score", c.result["gpu_score"] == 80 and c.result["spot_max"] == 100 and c.result["spot_gap"] == 30)
c, _ = endless(50, stop=False, g_temp=80, g_hot=105, g_use=98)
chk("hot spot at 105: stops by itself", c.state == "stopped" and c.result["verdict"] == "g_spot_hot" and not c.gpu_load.on)
pg = read("lmonitor", "qt", "qml", "pages", "CoolingTestPage.qml")
chk("the ring, phases and chart glide between readings", pg.count("page.shown") >= 1 and "FrameAnimation" in pg and "reveal:" in pg and "page.ringV" in pg)
chk("the page offers the length and shows the hot spot", '"No time limit"' in pg and "page.lv.g_spot" in pg and "res.spot_max" in pg)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
