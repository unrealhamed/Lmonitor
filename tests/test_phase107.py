"""1.42.0 - the new overlay looks (what is "off"), the frame-rate cap, old settings carried over, and a game that is closed
and opened again: one session."""
import os as _os, sys, tempfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

import lmonitor.engine as E
from lmonitor.qt import pace

# ================================================================ 1. a game that is closed and opened again
class Fps:
    alive = True
    def __init__(self): self.pid, self.name, self.cnt, self.on = 77, "game.exe", [0, 0.0, [0] * 4001, {}], True
    def current(self): return (self.pid, self.name) if self.on else None
    def counters(self, pid): return [self.cnt[0], self.cnt[1], list(self.cnt[2]), {}] if pid == self.pid and self.on else None
    def recent(self, pid, within): return pid == self.pid and self.on
class Cpu:
    name = "cpu"
    def read(self, *a): return 60.0, 40.0, 4000.0, False
class Gpu:
    power_limit = False
    def read(self, want): return 90.0, 70.0, 100.0, 2000.0, (4.0, 8.0)
    def display_name(self): return "gpu"

class Scene:
    """A recorder on a store of its own; time and the game are played by hand."""
    def __init__(self):
        self.dir = tempfile.mkdtemp()
        self.store, self.t = E.SessionStore(_os.path.join(self.dir, "s.db")), 100000.0
        self.fps = Fps()
        self.new()
    def new(self):                                  # Lmonitor (again)
        self.rec = r = E.SessionRecorder(self.fps, Cpu(), Gpu(), self.store)
        r._ptime = lambda pid: float(pid)
        r._alive = lambda cur: self.fps.on and cur["pid"] == self.fps.pid
        r._options = lambda pid, title: None
    def play(self, secs):
        for _ in range(int(secs / 2)):
            self.fps.cnt[0] += 120; self.fps.cnt[1] += 2000.0; self.fps.cnt[2][66] += 120
            self.rec.step(self.t); self.t += 2
    def closed(self, secs, pid=None, name=None):
        self.fps.on = False
        for _ in range(int(secs / 2)):
            self.rec.step(self.t); self.t += 2
        self.fps.on, self.fps.cnt = True, [0, 0.0, [0] * 4001, {}]
        self.fps.pid, self.fps.name = pid or self.fps.pid + 1, name or self.fps.name
    def end(self):
        self.closed(30)
        return self.store.list()

s = Scene(); s.play(200); s.closed(10); s.play(200); rows = s.end()
one = rows[0]["summary"] if rows else {}
chk("closed for 10 s: one session", len(rows) == 1)
chk("... with one mark, at the place where it was closed", len(one.get("gaps", [])) == 1 and abs(one["gaps"][0]["at"] - 192) <= 6
    and 8 <= one["gaps"][0]["secs"] <= 14 and one["gaps"][0]["who"] == "game")
chk("... the closed time is not played time, the frames of both parts count", 380 <= one["duration"] <= 396 and 22500 <= one["frames"] <= 24000 and round(one["avg_fps"]) == 60)
smp = s.store.samples(rows[0]["id"])
chk("... and its readings run on without a hole", all(1.5 <= b - a <= 10 for a, b in zip(smp["t"], smp["t"][1:])) and len({len(v) for v in smp.values()}) == 1)
chk("closing and opening is not a drop", not (one.get("smart") or {}).get("drops"))
g = E.SessionRecorder.gap_text({"secs": 10, "who": "game"})
chk("the mark's words", g[0] == "closed for 10 s" and g[1].replace("\u2066", "").replace("\u2069", "") == "10 ثانیه بسته بود")

s = Scene(); s.play(100); s.closed(E.SessionRecorder.RESUME + 20); s.play(100)
chk("closed for longer than the limit: two sessions", len(s.end()) == 2)
s = Scene(); s.play(100); s.closed(10, name="other.exe"); s.play(100)
chk("another game in between: two sessions", len(s.end()) == 2)
s = Scene(); s.play(40); s.closed(300)
chk("opened by accident (40 s): nothing is kept", s.end() == [])
s = Scene(); s.play(40); s.closed(10); s.play(60); rows = s.end()
chk("two short parts right after each other are one session", len(rows) == 1 and len(rows[0]["summary"]["gaps"]) == 1)
s = Scene(); s.play(100); s.closed(10); s.play(100); s.closed(20); s.play(100); rows = s.end()
chk("closed twice: two marks", len(rows) == 1 and len(rows[0]["summary"]["gaps"]) == 2)

s = Scene(); s.play(200); s.store.clear_live(); s.new(); s.t += 40; s.play(200); rows = s.end()      # Lmonitor crashed, the game ran on
one = rows[0]["summary"]
chk("Lmonitor itself was closed for a moment: the same session goes on", len(rows) == 1 and one["gaps"][0]["who"] == "app" and one["frames"] > 20000)
chk("... with other words", "ضبط نشد" in E.SessionRecorder.gap_text(one["gaps"][0])[1])
s = Scene(); s.play(200); s.closed(4); s.store.delete([s.rec.last_id]); s.play(100); rows = s.end()
chk("a session that was deleted does not come back", len(rows) == 1 and not rows[0]["summary"].get("gaps"))

# ================================================================ 2. at most 60 pictures a second, whatever the screen
for hz in (50, 60, 75, 100, 120, 144, 165, 240, 360):
    ms = pace.step_ms(hz, False)
    chk("%d Hz: at most 60 a second (%d ms)" % (hz, ms), 1000 / ms <= 62.6 and ms <= 22)
chk("Power saver and Lite: 30 a second", all(pace.step_ms(hz, True) == 33 for hz in (60, 144, 240)))

# ================================================================ 3. what is "off"
w = E.OverlayWatch()
def run(secs, **v):
    out = set()
    for i in range(secs * 2):
        run.t += 0.5
        out = w.look(v, run.t, 95, 87)
    return out
run.t = 1000.0
calm = dict(c_temp=60, g_temp=60, g_hot=70, r_use=40, g_mem=(4.0, 8.0), fps=100.0)
chk("nothing is off in a calm game", not run(30, **calm))
chk("a processor over the user's limit", run(5, **dict(calm, c_temp=96)) == {"c_temp"})
chk("... and quiet again after it", not run(10, **calm))
chk("a big fall of the FPS", "fps" in run(4, **dict(calm, fps=30.0)))
chk("no game, nothing measured: nothing is off", not run(10, c_temp=None, g_temp=None, g_hot=None, r_use=None, g_mem=None, fps=None))
w = E.OverlayWatch(); run.t += 1
for i in range(20):
    w.frames(5, [8.0] * 60 + [40.0], run.t); run(1, **calm)
chk("short pauses again and again are a Stutter", "ft" in run(1, **calm))
chk("every part has a label and a plain word", all(len(v) == 2 and v[1] for v in E.OverlayWatch.WORDS.values()))

# ================================================================ 4. old settings are carried over
def clean(**raw):
    s = E.Settings.__new__(E.Settings)
    return s._from_raw(raw)
got = clean(hud_layout="grid", alpha=0, ov_side="left", card_idle="gpu")
chk("the graph's old layout goes quietly", "hud_layout" not in got)
chk("the background may be 0 %", got.get("alpha") == 0)
chk("the new settings are kept", got.get("card_idle") == "gpu")

# ================================================================ 5. the lines of the overlays move evenly
rd = lambda *p: open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "components", *p), encoding="utf-8").read()
chk("no timer beside Qt's own beat moves a line (33 ms against 21: uneven steps)", all("Timer {" not in rd(f) and "FrameAnimation {" in rd(f)
    for f in ("FrameGraph.qml", "GraphHud.qml", "OverlayCard.qml")))
import time
from lmonitor.backend import Backend
b = Backend.__new__(Backend); b.settings = E.Settings(); b.telemetry = type("T", (), {"interval": 1.0})()
from lmonitor.graphs import GraphHistory
b.hud_hist = GraphHistory(E.Hud.HIST_KEYS if hasattr(E.Hud, "HIST_KEYS") else ("c_use", "g_use", "r_use"), 60)
now = time.time()
for i in range(48):
    b.hud_hist.add({"c_use": float(i)}, None, now - 12 + i * 0.25)
b.card_moving = True; b._fps_charted = lambda: False
l = b.idle_line()
chk("dashboard without a game: 10 s, 4 readings a second, sliding", l["moving"] and l["points"] == 80 and l["extra"] > 0 and len(l["series"]) == 80 + l["extra"]
    and None not in l["series"][-60:] and b.hud_realtime())
b.card_moving = False
l = b.idle_line()
chk("... Lite mode / Power saver: it stands between two readings", not l["moving"] and l["extra"] == 0 and len(l["series"]) == 80)
print("%d passed, %d failed" % (ok, bad))
