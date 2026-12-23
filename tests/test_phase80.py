"""QA pass (1.40.4): fixes found by the full audit + the UI smoke test (tests/ui_smoke/smoke.py).
- no binding loop on backend.hardwareLayout (the getter never signals)
- the tool pages stop polling while nobody sees the window
- a ticking recording clock does not rebuild the Sessions list every second
- the overlay bar's timer is quick only when F9 / a slide / a drag needs it"""
import os as _os, sys, re
from types import SimpleNamespace as NS
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: open(_os.path.join(ROOT, *p), encoding="utf-8").read()
br, tl, ov, app = read("lmonitor", "qt", "bridge.py"), read("lmonitor", "qt", "tools.py"), read("lmonitor", "qt", "overlay.py"), read("lmonitor", "qt", "app.py")

# ---- 1. hardwareLayout: the first read happens in the getter, without a signal (binding loop in the intro)
g = br[br.index("def hardwareLayout(self):"):br.index("def _layout_poll(")]
chk("getter reads without signalling", "self._layout_poll(emit=False)" in g)
lp = br[br.index("def _layout_poll(self, emit=True):"):br.index("_yp_pages = 0")]
chk("every layoutChanged in the poll is guarded by emit", lp.count("self.layoutChanged.emit()") == lp.count("if emit:") == 2)

# ---- 2. tool pages: paused while the window is hidden / minimized / behind a game
from lmonitor.qt import tools as T
class FakeTimer:
    def __init__(self): self.on = False
    def start(self): self.on = True
    def stop(self): self.on = False
polled = []
t = NS(paused=False, _page="sessions", _sig={}, _timer=FakeTimer(), _poll=lambda: polled.append(1), _warm_due=False)
t._timer.start()
T.Tools.pause(t, True)
chk("hidden: the timer stops", t.paused and not t._timer.on)
T.Tools.pause(t, False)
chk("seen again: polls at once and the timer runs", t._timer.on and polled == [1])
chk("bridge pauses the tools when hidden or covered",
    "self.tools.pause(not self._ui_visible or self._covered)" in br and "self.tools.pause(not self._ui_visible or covered)" in br
    and "self.tools.pause(not self._ui_visible)" in br)
chk("a paused page does not poll", "if not name or (self.paused and not now):" in tl)

# ---- 3. the recording clock does not change the Sessions signature while the list has items
clock = ["Recording game.exe  0:01:05"]
b = NS(watch=NS(gen=0), fps_notice=lambda: "", sessions=NS(version=3, status=lambda: (clock[0], True)), settings={})
t = NS(_b=b, _state={"sessions": {"items": [{"id": 1}]}}, _sess_gen=0)
s1 = T.Tools._signature(t, "sessions")
clock[0] = "Recording game.exe  0:01:06"
chk("list shown: a clock tick is no change", T.Tools._signature(t, "sessions") == s1)
b.sessions.version = 4
chk("a new session is a change", T.Tools._signature(t, "sessions") != s1)
t2 = NS(_b=b, _state={"sessions": {"items": []}}, _sess_gen=0)
a = T.Tools._signature(t2, "sessions")
clock[0] = "Recording game.exe  0:01:07"
chk("empty list (the status line is shown): the clock still ticks", T.Tools._signature(t2, "sessions") != a)
clock[0] = "Session recording is off"
chk("recording stopping is a change", T.Tools._signature(t, "sessions") != s1)

# ---- 4. overlay bar timer: 40 ms only when needed
sp = ov[ov.index("    def _sync_poll(self):"):ov.index("    # ---- monitor / geometry")]
chk("bar timer: F9 is always watched, 20 times a second (1.42.0)", "setInterval(50)" in sp and "f9_on" not in ov)
chk("stay-on-top check by time (every 5 s), not by tick count", "now - getattr(self, \"_top_t\", 0.0) >= 5.0" in ov)

# ---- 5. dev control (source runs only) answers with Main.qml's ids; the guard stays
chk("dev control uses the window's own QML context", "QQmlEngine.contextForObject(win)" in app)
chk("dev control only in source runs without admin",
    'if ctl and "--no-admin" in sys.argv and not getattr(sys, "frozen", False):' in app)
chk("dev control never presses Exit in the clock menu", 'acts[i].text() in ("Exit", "خروج")' in app)
chk("smoke test exists", _os.path.exists(_os.path.join(ROOT, "tests", "ui_smoke", "smoke.py")))

# ---- 6. the shared motion clocks: about 60 steps a second whatever the screen (user's choice, 2026-12-17)
ck, mo = read("lmonitor", "qt", "qml", "Lmonitor", "Clock.qml"), read("lmonitor", "qt", "qml", "Lmonitor", "Motion.qml")
step = "Math.max(1, Math.round(0.0166 / Math.max(0.001, smoothFrameTime)))"
chk("live-line clock steps every N frames (~60 a second)", step in ck and "if (++clk._skip < every) return" in ck)
chk("motion clock too, the skipped frames' time is added", "clk._dt += Math.min(smoothFrameTime, 0.05)" in ck
    and "Motion.step(" in ck and "FrameAnimation" not in mo)
chk("a fast screen: a timer gives the beat, not every frame of the screen (1.42.0)", "interval: clk.lowEnd ? 33 : 14" in ck
    and "running: clk.beating && !clk.lowEnd && !clk.fast" in ck)
for n_hz in (60, 75, 120, 144, 165, 240):
    every = max(1, round(0.0166 / (1.0 / n_hz)))
    chk("%d Hz screen: %d steps a second" % (n_hz, round(n_hz / every)), 48 <= n_hz / every <= 83)
chk("weak PCs keep their 30 steps a second", "running: clk.beating && (clk.lowEnd || clk.fast)" in ck)

# ---- 7. Animations > Power saver (1.40.4): everything moves, 30 steps a second
import copy
from lmonitor import engine as E
cfg = copy.deepcopy(E.Settings.DEFAULTS); cfg["motion"] = "saver"
chk("'saver' is a kept value of motion", E.Settings._clean(cfg)["motion"] == "saver")
cfg["motion"] = "fast"
chk("an unknown value goes back to Full", E.Settings._clean(cfg)["motion"] == "full")
br, pz = read("lmonitor", "qt", "bridge.py"), read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
chk("the saver makes the window's motion low-end (30 a second)", 'self._b.settings.get("motion") == "saver"' in br
    and 'if key in ("motion", "ui_solid"):\n                self.powerChanged.emit()' in br)
chk("two choices on Settings (1.41.0), in the same order as the values",
    'model: ["Full", "Power saver"]' in pz and '["full", "saver"][i]' in pz and '"Like Windows", "Full"' not in pz)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("its note in Persian", '"Power saver: fans still turn, a little less smoothly. The moving air dots and the lines on the heat pipes are hidden. The processor has less work.":' in fa)
yp = _os.path.join(ROOT, "lmonitor", "qt", "qml", "yourpc")
rd = lambda *p: open(_os.path.join(yp, *p), encoding="utf-8").read()
chk("Power saver takes the air specks and the heat dashes off the map (1.42.0)",
    'property: "saver"; value: page.cfg.motion === "saver"' in rd("YourPcPage.qml")
    and "sc.fansSure && !Motion.saver ?" in rd("LaptopScene.qml") and "model: Motion.saver ? [] :" in rd("DesktopScene.qml")
    and "!Motion.saver" in rd("parts", "HeatDash.qml") and "model: h.on ? h.lines : []" in rd("parts", "HeatDash.qml"))

# ---- 8. drive pages: the read / write bars slide (a list built from live numbers was made again each reading)
for f in ("NvmeBoard.qml", "SataBoard.qml", "HddPlatter.qml"):
    q = read("lmonitor", "qt", "qml", "yourpc", "details", f)
    chk(f + ": fixed list, live value per bar", "v: dv.rd," not in q and "readonly property real v: index === 0 ? dv.rd : dv.wr" in q
        and "modelData.v" not in q and "Behavior on width" in q)
    chk(f + ": read blue / write amber like the dashboard", '{n: "Read", c: Tokens.cyan,' in q and '{n: "Write", c: Tokens.orange,' in q)
pn = read("lmonitor", "qt", "qml", "yourpc", "Panel.qml")
chk("drive panel: read / write numbers in the dashboard's colors",
    'stat(Tr.t("Read"), F.mbs(dl.read), Tokens.cyan), stat(Tr.t("Write"), F.mbs(dl.write), Tokens.orange)' in pn)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
