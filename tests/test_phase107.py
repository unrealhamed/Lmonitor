"""1.43.0 - the new overlay looks (what is "off"), the frame-rate cap, old settings carried over, and a game that is closed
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
chk("the mark's words", g[0] == "The game was closed for 10 s and opened again" and g[1].replace("\u2066", "").replace("\u2069", "") == "بازی 10 ثانیه بسته بود و دوباره باز شد")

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
chk("... with other words", "Lmonitor" in E.SessionRecorder.gap_text(one["gaps"][0])[1])
s = Scene(); s.play(200); s.closed(4); s.store.delete([s.store.list()[0]["id"]]); s.play(100); rows = s.end()
chk("a session that was deleted does not come back", len(rows) == 1 and not rows[0]["summary"].get("gaps"))

# ================================================================ 2. at most 60 pictures a second, whatever the screen
for hz in (50, 60, 75, 100, 120, 144, 165, 240, 360):
    ms = pace.step_ms(hz, False)
    chk("%d Hz: at most 60 a second (%d ms)" % (hz, ms), 1000 / ms <= 62.6 and ms <= 22)
chk("Power saver and Lite: 30 a second", all(pace.step_ms(hz, True) == 33 for hz in (60, 144, 240)))

# ================================================================ 3. what is "off"
w = E.OverlayWatch()
def run(secs, cpu=90, gpu=85, off=(), **v):
    out = set()
    for i in range(int(secs * 4)):
        run.t += 0.25
        out = w.look(v, run.t, cpu, gpu, off)
    return out
run.t = 1000.0
calm = dict(c_temp=78, g_temp=74, g_hot=88, c_use=60, g_use=80, r_use=70, g_mem=(4.0, 8.0))
chk("nothing is off in a normal game on a laptop", not run(30, **calm))
for k, v in (("c_temp", 85), ("g_temp", 80), ("g_hot", 95), ("c_use", 100), ("g_use", 99), ("r_use", 91), ("g_mem", (7.8, 8.0))):
    w = E.OverlayWatch(); run.t += 1
    chk("%s at %s is off, that one only" % (k, v), run(4, **dict(calm, **{k: v})) == {k})
    chk("... and quiet again after it", not run(10, **calm))
chk("one short peak is not told", not run(2, **dict(calm, c_use=100)) and not run(4, **calm))
chk("around the limit it does not blink", run(4, **dict(calm, c_temp=85)) and all(run(1, **dict(calm, c_temp=x)) for x in (83, 85, 83, 83, 83, 84)))
w = E.OverlayWatch(); _full = run(4, **dict(calm, r_use=94)); _freed = run(.3, **dict(calm, r_use=60))
chk("RAM that was freed is not orange any more", "r_use" in _full and "r_use" not in _freed)
w = E.OverlayWatch(); run(4, **dict(calm, g_use=99))
chk("a warning stays until all is normal again", all(run(5, **dict(calm, g_use=x)) == {"g_use"} for x in (99, 91, 97, 88, 99)) and not run(4, **dict(calm, g_use=80)))
w = E.OverlayWatch()
chk("a lower limit of the user's own wins", run(4, cpu=80, **dict(calm, c_temp=81)) == {"c_temp"})
chk("a warning that was switched off is not shown", not run(5, off=("cpu",), **dict(calm, c_temp=99, c_use=100)))
w = E.OverlayWatch()
chk("the FPS is no alarm, and no sensor is no alarm", not run(10, fps=1.0) and "fps" not in w.GROUP and "ft" not in w.GROUP)
# the numbers that are compared are the ones on the bar, not old readings of a graph overlay that is switched off
from types import SimpleNamespace as NS
import time as _t
from lmonitor.backend import Backend
b = Backend.__new__(Backend)
class St(dict):
    show = E.OverlayPresets.simple_show()
    data = property(lambda s: dict(E.Settings.DEFAULTS, **dict(s)))
b.settings = St(E.Settings.DEFAULTS, order=E.Metrics.default_order()); b.fps = NS(alive=True); b.group_colors = lambda: {}
b.telemetry = NS(snap={"g_use": 97.0, "g_temp": 71.0, "c_use": 20.0, "c_temp": 60.0, "r_use": 50.0, "g_mem": (4.0, 8.0)})
b.overlay_model = E.OverlayModel.__new__(E.OverlayModel); b.overlay_model.settings = b.settings
b._hud_t, b._hud_live = _t.time() - 60, {"g_use": 3.0}
b._sys_ok, b._sys_cache = _t.monotonic(), {"g_use": ("98%", None), "c_use": ("20%", None), "r_use": ("50%", None)}
b.watch_tick(); b._watch.since["g_use"] -= 4; b._watch_t -= 1; b.watch_tick()
chk("a busy graphics card is seen although old readings say 3 %", b.off_now == {"g_use"})
tx = dict(b._sys_cache, g_temp=("--", None), g_pow=("--", None), fps=("60 FPS", None), low=("1%Low 50", None))
v = {g["name"]: [(i["key"], i["value"] + i["unit"], i["off"]) for i in g["items"]] for g in b.overlay_view(tx, simple=True)["groups"]}
chk("... the bar shows its load and its temperature side by side: %s" % v["GPU"], v["GPU"] == [("g_use", "98%", True), ("g_temp", "71°C", False)] and [x[0] for x in v["CPU"]] == ["c_use"])
v = {g["name"]: [(i["key"], i["off"]) for i in g["items"]] for g in b.overlay_view(tx, simple=False)["groups"]}
chk("only the Simple bar opens: the others just colour the number", v["GPU"] == [("g_use", True)])
qq = lambda n: open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "components", n), encoding="utf-8").read()
chk("no glow on the dashboard, no warnings at all on the graph overlay", "alarm" not in qq("OverlayCard.qml") and not any(x in qq("GraphHud.qml") for x in ("alarm", ".off", "warm")))
b.telemetry.snap["g_temp"] = None
chk("... no temperature: only the load", [x["key"] for g in b.overlay_view(tx, simple=True)["groups"] if g["name"] == "GPU" for x in g["items"]] == ["g_use"])
# another look: its numbers are there at once, and a reading made for the look before is thrown away
from lmonitor.qt.bridge import Bridge
from lmonitor.qt import pace
s = NS(_ov_rev=4, got=[]); s._on_overlay = s.got.append
Bridge._on_overlay_sampled(s, (3, "old")); Bridge._on_overlay_sampled(s, (4, "new"))
chk("a reading of the look before is not drawn", s.got == ["new"])
s = NS(_ov_rev=0, got=[], host=NS(wanted=lambda: True), _last_texts={"g_use": ("50%", None), "c_temp": ("--", None)}, _last_texts_t=_t.monotonic(),
       _b=NS(overlay_model=NS(from_snap=lambda x: {"g_use": ("9%", None), "c_temp": ("60°C", None)}), telemetry=NS(snap={}), overlay_view=lambda x: x)); s._on_overlay = s.got.append
Bridge._overlay_now(s)
chk("the new look has every number at once, the newest ones first", s._ov_rev == 1 and s.got == [{"g_use": ("50%", None), "c_temp": ("60°C", None)}])
from lmonitor.qt.overlay import _Slide
mk = lambda x, on: NS(win=NS(isVisible=lambda: on, width=lambda: 100, height=lambda: 50), wanted=lambda: not on, _target=lambda: (x, 0))
new, out, far = mk(0, False), mk(20, True), mk(500, True)
new.bridge = NS(host=new, hud_hosts=[out]); a = _Slide._must_wait(new); new.bridge.hud_hosts = [far]
chk("an overlay waits until the one before it has left its place", a and not _Slide._must_wait(new))
_e = dict(_os.environ); _os.environ.pop(pace.WAIT, None); pace.prepare()
chk("Qt never waits a second for the graphics card", _os.environ[pace.WAIT] == "0"); _os.environ.clear(); _os.environ.update(_e)
import colorsys as _cs
hue = lambda h: _cs.rgb_to_hsv(*(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
chk("no part's name looks like a warning (yellow / orange)", all(hue(c)[1] < .1 or not 15 < hue(c)[0] * 360 < 65 for c in E.Theme.OVERLAY_GROUPS.values()))
mv = lambda **raw: (lambda d: (d["alert_cpu"], d["alert_gpu"]))(E.Settings.__new__(E.Settings)._from_raw(raw))
chk("the old late limits move, a chosen one stays", mv(alert_cpu=96, alert_gpu=88) == (90, 85) and mv(alert_cpu=93, alert_gpu=78) == (93, 78)
    and mv(alert_cpu=96, alert_gpu=88, alert_v=2) == (96, 88))

# ================================================================ 4. old settings are carried over
def clean(**raw):
    s = E.Settings.__new__(E.Settings)
    return s._from_raw(raw)
got = clean(hud_layout="grid", alpha=0, ov_side="left")
chk("the graph's old layout goes quietly", "hud_layout" not in got)
chk("the background may be 0 %", got.get("alpha") == 0)
chk("the new settings are kept", got.get("ov_side") == "left")

# ================================================================ 5. the lines of the overlays move evenly
rd = lambda *p: open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "components", *p), encoding="utf-8").read()
chk("no timer beside Qt's own beat moves a line (33 ms against 21: uneven steps)", all("Timer {" not in rd(f).replace("Timer { interval: 100; repeat: true; running: hud.smooth && hud.visible && hud.slow;", "") and "FrameAnimation {" in rd(f)
    for f in ("FrameGraph.qml", "GraphHud.qml", "OverlayCard.qml")))
card, win = rd("OverlayCard.qml"), rd("..", "OverlayWindow.qml")
chk("dashboard: the rings glide with and without a game, the graph only in one", "card.still || Motion.still" in card and "!card.game || Motion" not in card and "visible: card.game" in card)
chk("no Persian words on the overlays themselves", all("Tr.t(" not in rd(f) for f in ("OverlayBar.qml", "OverlayCard.qml", "GraphHud.qml")))
chk("... and its window gets smaller at once", "if (w.card) w.fit()" in win)
glass = rd("Glass.qml")
chk("glass: colours of the program only, none of it in Lite mode", "#" not in glass and "active: root.lit" in glass and glass.count("visible: root.lit") == 2)

# ================================================================ 6. the key for the next look
from lmonitor.engine.hotkey import Hotkey as HK
for k, want in (("F9", "Ctrl+F9"), ("F8", "Ctrl+F8"), ("Ctrl+O", "Ctrl+Shift+O"), ("Shift+F9", "Ctrl+Shift+F9"), ("K", "Shift+K"), ("Num +", "Alt+Num +"), ("Mouse 4", "Ctrl+Mouse 4"),
                ("Ctrl+Alt+Shift+P", ""), ("", ""), (None, "")):
    chk("%s -> %s" % (k, want or "none"), HK.look(k) == want)
chk("no usable key gets a look key that is taken", not [k for k in HK.VK if HK.look(k) in set(HK.TAKEN) | HK.APP or HK.look(k) == k])
OP = E.OverlayPresets
def walk(n, **s):
    s = dict(E.Settings.DEFAULTS, **s); s["show"] = dict(OP.simple_show()); seen = []
    for _ in range(n):
        s.update(OP.values(OP.after(s), s)); seen.append((OP.current(s), bool(s["on"]), bool(s["hud_on"])))
    return seen
one = walk(4, on=True, hud_on=False, ov_preset="minimal", ov_design="bar")
chk("the four looks, one after the other, one at a time %s" % one, one == [("custom", True, False), ("card", True, False), ("graph", False, True), ("minimal", True, False)])
two = walk(3, on=True, hud_on=True, ov_preset="minimal", ov_design="bar")
chk("a graph beside it stays %s" % two, [x[0] for x in two] == ["custom", "card", "minimal"] and all(x[2] for x in two))
from lmonitor.qt import overlay as OV
class _H(OV.OverlayHost):
    def __init__(self): self.b = type("B", (), {"settings": {"overlay_key": "F9", "mark_key": "Ctrl+Shift+M"}, "sessions": NS(cur={}, mark=lambda s=self: s.did.append("mark")), "cooling_test": NS(state="idle", mark=lambda s=self: s.did.append("test mark"))})(); self.bridge = None; self._f9 = False; self.did = []
    def press(self): self.did.append("on/off")
    def press_look(self): self.did.append("look")
    def _grab_check(self): pass
    def _stay_on_top(self): pass
_down, _real = set(), OV.WinApi.key_down
OV.WinApi.key_down = staticmethod(lambda vk: vk in _down)
h = _H()
for held in ({0x78}, set(), {0x11}, {0x11, 0x78}, {0x78}, set(), {0x10, 0x78}, {0x11, 0x10, 0x4D}, {0x11, 0x10, 0x4D}):
    _down.clear(); _down.update(held); h._poll()
OV.WinApi.key_down = _real
chk("F9 / Ctrl+F9 / Shift held while running %s" % h.did, h.did == ["on/off", "look", "on/off", "mark"])
_main = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Main.qml"), encoding="utf-8").read()
chk("Page Up / Page Down as the overlay's key do not scroll too", 'win.free("Page Down")' in _main and 'win.free("Page Up")' in _main)
print("%d passed, %d failed" % (ok, bad))
