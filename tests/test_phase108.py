"""1.43.0 - Sessions: pauses, the player's own marks, against the usual / the session before / some months ago, the makers' colours."""
import os as _os, sys, tempfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

import lmonitor.engine as E
from lmonitor.engine import SessionSmart as S, SessionReport as R, SessionRecorder, Theme, Settings, Thresholds as Th
from lmonitor.engine.hotkey import Hotkey
from lmonitor.backend import Backend

# ================================================================ 1. what is a pause
def col(rows):
    """rows: [(how many samples, fps, load of the card, {other columns})]"""
    c = {k: [] for k in S.LEFT_KEYS}
    for n, fps, gpu, other in rows:
        for i in range(n):
            f = fps[i % len(fps)] if isinstance(fps, list) else fps
            for k in c:
                c[k].append(other.get(k, {"fps": f, "g_use": gpu, "c_use": 40.0, "fg": True, "io": 0.0, "g_therm": False}.get(k)))
    return c
play = (30, 100.0, 95.0, {})
state = lambda *rows: S.left_out(col(rows), 100.0, 95.0)
st, why = state(play, (10, 60.0, 20.0, {}), play)
chk("a pause menu: a low, steady FPS and an idle card", st[30:40] == ["pause"] * 10 and why[35] == "menu" and st.count("pause") == 10)
st, why = state(play, (5, 100.0, 95.0, {"fg": False}), play)
chk("another window in front", st[30:35] == ["pause"] * 5 and why[32] == "away")
st, why = state(play, (5, None, 5.0, {}), play); chk("no new frames", st[30:35] == ["pause"] * 5 and why[32] == "still")
st, _ = state(play, (5, None, 5.0, {"io": S.LOAD_IO * 2}), play); chk("... but with a busy drive it is loading", st[30:35] == ["loading"] * 5)
chk("a processor that cannot keep up is play (it jumps)", "pause" not in state(play, (12, [38.0, 55.0, 30.0, 60.0], 30.0, {}), play)[0])
chk("... also when it is steady, but one core is full", "pause" not in state(play, (12, 50.0, 30.0, {"core": 100.0}), play)[0])
chk("a heavy scene held at 30 FPS is play", "pause" not in state(play, (12, 30.0, 45.0, {}), play)[0])
chk("4 s are not enough", "pause" not in state(play, (2, 50.0, 15.0, {}), play)[0])
chk("a game that never loads the card is not judged by it", "pause" not in S.left_out(col([(30, 100.0, 25.0, {}), (10, 50.0, 8.0, {}), (30, 100.0, 25.0, {})]), 100.0, 25.0)[0])
p = S.pauses(["pause" if 3 <= i < 8 else None for i in range(12)], ["menu" if 3 <= i < 8 else None for i in range(12)], [2.0 * i for i in range(12)])
chk("where and how long", p == [{"at": 6.0, "secs": 10, "why": "menu"}])

# ================================================================ 2. the recorder: marks and pauses in a session
class Fps:
    def __init__(self): self.pid, self.name, self.cnt, self.on = 77, "game.exe", [0, 0.0, [0] * 4001, {}], True
    def current(self): return (self.pid, self.name) if self.on else None
    def counters(self, pid): return [self.cnt[0], self.cnt[1], list(self.cnt[2]), {}] if pid == self.pid and self.on else None
    def recent(self, pid, within): return pid == self.pid and self.on
    def frame_window(self, pid, since): ms, self.ms = self.ms, []; return {"ms": ms, "last": 0, "sync": (0, 0)}
    ms = []
class Cpu:
    name = "cpu"
    def read(self, *a): return 60.0, 40.0, 4000.0, False
class Gpu:
    power_limit, load, name = False, 90.0, "gpu"
    def read(self, want): return self.load, 70.0, 100.0, 2000.0, (4.0, 8.0)
    def display_name(self): return "gpu"
class Scene:
    def __init__(self):
        self.store, self.t = E.SessionStore(_os.path.join(tempfile.mkdtemp(), "s.db")), 100000.0
        self.fps, self.gpu = Fps(), Gpu()
        self.rec = r = SessionRecorder(self.fps, Cpu(), self.gpu, self.store)
        r._ptime = lambda pid: float(pid); r._alive = lambda cur: self.fps.on and cur["pid"] == self.fps.pid; r._options = lambda pid, title: None
    front = True
    def play(self, secs, fps=60, load=90.0):
        self.gpu.load = load
        for _ in range(int(secs / 2)):
            n = fps * 2
            self.fps.cnt[0] += n; self.fps.cnt[1] += 2000.0; self.fps.cnt[2][int(4000.0 / fps)] += n; self.fps.ms = [1000.0 / fps] * n
            E.WinApi.foreground_pid = staticmethod(lambda: self.fps.pid if self.front else 1)
            self.rec.step(self.t); self.t += 2
    def closed(self, secs):
        self.fps.on = False
        for _ in range(int(secs / 2)): self.rec.step(self.t); self.t += 2
        self.fps.on, self.fps.cnt = True, [0, 0.0, [0] * 4001, {}]; self.fps.pid += 1
    def end(self):
        self.closed(30); return self.store.list()
import psutil
psutil.cpu_percent = lambda interval=None, percpu=False: [30.0] * 8 if percpu else 30.0      # not this PC's own load
s = Scene(); s.play(200); s.rec.mark(s.t); s.play(60, 30, 10.0); s.play(100); s.closed(10); s.play(100); s.rec.mark(s.t); s.play(60); rows = s.end()
sm = rows[0]["summary"]; sma = sm.get("smart") or {}
chk("a pause does not split the session", len(rows) == 1)
chk("it is known and measured", len(sma.get("pauses", [])) == 1 and abs(sma["pauses"][0]["secs"] - 60) <= 6 and sm.get("paused") == sma["pauses"][0]["secs"])
chk("... and in none of the numbers (%.1f, %.1f, %s)" % (sm["avg_fps"], sm["low1"], sm["g_use"]), abs(sm["avg_fps"] - 60) < 1.5 and sm["low1"] > 50 and sm["g_use"][0] > 85)
chk("the marks stay, also over closing and opening again", len(sm.get("marks", [])) == 2 and abs(sm["marks"][0] - 200) < 8 and sm["marks"][1] > sm["gaps"][0]["at"])
chk("no session, no mark", s.rec.cur is None and s.rec.mark() is False)
smp = s.store.samples(rows[0]["id"]) if hasattr(s.store, "samples") else None

# ---- the chart of it
be = Backend.__new__(Backend)
if smp:
    span = smp["t"][-1] - smp["t"][0]
    parts, ev = be._chart_parts(sma, span), be._chart_events(sm, sma, smp, [], span)
    chk("chart: one hatched pause", [x["kind"] for x in parts] == ["pause"] and "مکث" in parts[0]["text"][1])
    chk("chart: the icons in the order of time", [e["kind"] for e in ev] == ["mark", "gap", "mark"] and all(0 <= e["at"] <= 1 for e in ev))
    chk("a mark tells what was measured then", "%" in ev[2]["text"][0] and "°" in ev[2]["text"][0] and "علامت خودت" in ev[2]["text"][1])
else: chk("samples of a session can be read", False)

# ================================================================ 3. against the usual, the session before, some months ago
def ses(day=0, fps=60.0, **k):
    sm = {"start": 86400.0 * (200 - day), "duration": 1800, "avg_fps": fps, "low1": fps * 0.8, "gpu_name": "NVIDIA GeForce RTX 3050", "smart": {"play_fps": fps, "play_avg": fps, "main": "gpu", "verdict": "gpu", "batt": False, "share": {"gpu": 1.0}}}
    sm["smart"].update(k.pop("smart", {})); return dict(sm, **k)
v = R.versus(ses(fps=72.0), [ses(fps=60.0)] * 3, [ses()] * 3); chk("12 more than usual", v["fps"] == {"usual": 60, "diff": 12})
chk("too few sessions: nothing said", R.versus(ses(), [ses()] * 2, [ses()] * 2) == {"fps": None, "low1": None, "secs": None})
chk("one frame up or down is as usual", R.versus(ses(fps=61.0), [ses()] * 3, [])["fps"]["diff"] == 0)
a, b = ses(1, 60.0, driver="1", windows="26100.1", mode="best", exe_ver="1.0.0.0", exe_size=5), ses(0, 40.0, driver="2", windows="26100.2", mode="balanced", exe_ver="1.0.0.0", exe_size=6, smart={"batt": True})
d = R.since_last(a, b)
chk("at most three, the charger first", len(d) == 3 and "charger" in d[0]["text"][0] and d[0]["likely"] and "power mode" in d[1]["text"][0])
chk("nothing changed: nothing said", R.since_last(a, dict(a)) == [])
chk("not read the last time: no guess", R.since_last(ses(1), ses(0, driver="2", windows="x", mode="best", exe_size=6)) == [])
chk("a game whose version number never changes", any("updated" in x["text"][0] for x in R.since_last(ses(1, exe_ver="1.0.0.0", exe_size=5), ses(0, exe_ver="1.0.0.0", exe_size=6))))
chk("nothing to compare with: not hotter", R.hotter(ses(), []) is None)

# ================================================================ 4. the key and the colours
chk("the mark's key has a first value", Settings.DEFAULTS["mark_key"] == "Ctrl+Shift+M" == Hotkey.MARK[0])
chk("it is never the overlay's key", Hotkey.clean_mark("Ctrl+Shift+M", "Ctrl+Shift+M") != "Ctrl+Shift+M" and Hotkey.clean_mark("rubbish", "F9") == "Ctrl+Shift+M")
chk("a free key is kept", Hotkey.clean_mark("Ctrl+F7", "F9") == "Ctrl+F7")
c, g = Theme.brand("intel", "nvidia", 0); chk("Intel and NVIDIA", c and g and c != g and g.upper() == "#76B900")
c, g = Theme.brand("amd", "amd", 0); chk("both from AMD: still two colours", c and g and c != g)
chk("not known: no colour of a maker", tuple(Theme.brand("", "", 1)) == ("", ""))
chk("the maker from the name", (Backend.vendor("AMD Ryzen 7 7800X3D", True), Backend.vendor("Intel(R) Core(TM) i5-12450H", True), Backend.vendor("something", True)) == ("amd", "intel", ""))

# ================================================================ 5. the colours of the overlay's numbers (Custom, Dashboard: the rules of 1.42.0)
W, Y, D, X = Theme.WHITE, Theme.YELLOW, Theme.RED, Theme.DARKRED
chk("the four colours", (W, Y, D, X) == ("#ffffff", "#ffd400", "#ff3b30", "#e0163c"))
chk("processor: 69 / 70 / 85 / 90 °C (1.44.0)", [Th.temp(v) for v in (69, 70, 85, 90)] == [W, Y, D, X])
chk("graphics card: 64 / 65 / 75 / 80 °C (1.44.0)", [Th.temp(v, "gpu") for v in (64, 65, 75, 80)] == [W, Y, D, X])
chk("the colour of the number that is written: 69.6 is 70", Th.temp(69.6) == Y and Th.temp(69.4) == W and Th.use(79.6) == D)
chk("processor load: 54 / 55 / 79 / 80 / 100 %, never dark red", [Th.use(v) for v in (54, 55, 79, 80, 100)] == [W, Y, Y, D, D])
chk("graphics card load: 59 / 60 / 84 / 85 / 100 %, never dark red", [Th.use(v, "gpu") for v in (59, 60, 84, 85, 100)] == [W, Y, Y, D, D])
chk("memory: 74 / 75 / 90 / 100 %, never dark red", [Th.mem(v) for v in (74, 75, 90, 100)] == [W, Y, D, D])
chk("VRAM: 89 / 90 / 94 / 95 %, never dark red (1.44.0)", [Th.vram(v) for v in (89, 90, 94, 95)] == [W, Y, Y, D] and open(_os.path.join(ROOT, "lmonitor", "engine", "telemetry.py"), encoding="utf-8").read().count("Thresholds.vram(") == 2)
from lmonitor.qt.overlay import keep_inside
two = (0, 0, 1920, 1080), (-2560, -200, 0, 1240)          # a second, bigger monitor on the left
chk("a dragged overlay stops at every edge", [keep_inside(r, (0, 0, 300, 50), two[0]) for r in ((-90, -9, 210, 41), (1800, 1060, 2100, 1110), (50, 60, 350, 110))]
    == [(0, 0, 300, 50), (1620, 1030, 1920, 1080), (50, 60, 350, 110)])
chk("... of the monitor the mouse is on", keep_inside((-150, -300, 150, -250), (0, 0, 300, 50), two[1]) == (-300, -200, 0, -150))
chk("... only the glass counts, not the empty room beside it", keep_inside((-200, 0, 400, 50), (200, 0, 600, 50), two[0]) == (-200, 0, 400, 50))
from types import SimpleNamespace as NS
b = Backend.__new__(Backend); b.fps = NS(alive=True); b.group_colors = lambda: {}
class St(dict): show = {"c_temp": True, "g_temp": True}
b.settings, b.overlay_model = St(order=E.Metrics.default_order()), NS(simple=False, show={"c_temp": True})
tx = {"c_temp": ("87°C", Th.temp(87)), "g_temp": ("60°C", Th.temp(60, "gpu")), "fps": ("60", None)}
v = b.overlay_view(tx); it = {x["key"]: x["tone"] for g in v["groups"] for x in g["items"]}
chk("Custom gets them", it == {"c_temp": D, "g_temp": ""})
chk("the Simple bar keeps its orange", all(x["tone"] == "" for g in b.overlay_view(tx, simple=True)["groups"] for x in g["items"]))
card = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "components", "OverlayCard.qml"), encoding="utf-8").read()
chk("the Dashboard follows the same rule, its dots keep the part's colour", "tempColor" not in card and 'card.tones[modelData.temp] || "white"' in card and "color: modelData.tint;" in card)
ses = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", "SessionsPage.qml"), encoding="utf-8").read()
chk("a session's menu opens with the right button, no buttons over the report", "sessionDots" not in ses and "acceptedButtons: Qt.LeftButton | Qt.RightButton" in ses and 'objectName: "compareSession"' in ses)

# ================================================================ 6. seen on the user's PC, 2026-12-25
chk("the window gets the makers' colours", 'target: Tokens; property: "brands"; value: backend.brands' in open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Main.qml"), encoding="utf-8").read())
live = {"id": 1, "game": "g.exe", "start": 1000.0, "duration": 150.0,
        "summary": {"game": "g.exe", "start": 1000.0, "duration": 150.0, "paused": 150, "live": True, "avg_fps": 60.0,
                    "smart": {"v": E.SessionSmart.VERSION, "play_secs": 0, "pauses": [{"at": 0, "secs": 150, "why": "away"}]}}}
w = Backend.__new__(Backend)
w._every_session = lambda: [live]; w.settings = {"game_names": {}}; w.session_chart = lambda sid: {}; w._smart = {}; w._layout = {}; w._sparks = {}
w.session_store = NS(samples=lambda sid: None, list=lambda: [live])
chk("a game that is being recorded behind Lmonitor: the time it runs, not 0 s", w.session_groups()[0]["sessions"][0]["dur"] == "2 min")
r = w.session_report(1)
s = Scene(); s.front = False; s.play(200); kept = len(s.store.list()); live_row = s.store.list()[0]["summary"]
chk("recorded behind another window: in the list while it runs, all of it a pause", kept == 1 and live_row["live"] and live_row["smart"]["play_secs"] == 0)
chk("... and gone when it was never played", s.end() == [])
s = Scene(); s.front = False; s.play(100); s.front = True; s.play(100); row = s.end()
chk("looked at Lmonitor first, then played: only the play counts", len(row) == 1 and abs(row[0]["summary"]["smart"]["play_secs"] - 100) <= 4 and row[0]["summary"]["paused"] > 80)      # (recording starts some seconds after the game)
s = Scene(); s.rec._about = lambda cur: {"watch": True}; s.front = False; s.play(200); s.closed(30); row = s.store.every()
chk("a watched program works behind other windows: no pause", len(row) == 1 and not row[0]["summary"].get("paused"))
chk("... and no numbers of the pause, no \"smooth\"", r["tiles"] == [] and r["tone"] == "none" and "behind another window" in r["verdict"])

print("%d passed, %d failed" % (ok, bad)); sys.exit(1 if bad else 0)
