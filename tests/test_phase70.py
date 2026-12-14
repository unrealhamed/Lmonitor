"""v1.30.1 - the bar's other numbers follow the game too: Avg and 1% low are measured over the newest
10 s of frames on every reading (Avg was the average of every frame since the program was first
seen; 1% low was worked out only every 2 s over 60 s), and while a game draws the bar's sensors
are read every 0.5 s with the NVIDIA card and network polled that often (was once a second)."""
import os as _os, sys, types
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
import lmonitor.engine as E

# ---- 1. Avg / 1% low over the newest frames, on every reading
class Clk:
    t = 1000.0
clk = Clk()
fake = types.SimpleNamespace(**{k: getattr(E.time, k) for k in dir(E.time) if not k.startswith("_")})
fake.time = lambda: clk.t
fake.perf_counter = lambda: clk.t - 900.0
fake.monotonic = lambda: clk.t
real_time, real_fg = E.time, E.WinApi.foreground_pid
E.time = fake
E.WinApi.foreground_pid = classmethod(lambda cls: 77)
try:
    m = E.FpsMonitor()
    p = m.procs[77] = m.ProcData()
    p.name = "game.exe"

    def feed(t0, t1, fps, spike_every=None, spike_ms=None):
        """frames from t0 to t1 at fps (every spike_every-th frame takes spike_ms)."""
        t, i = t0, 0
        while t < t1:
            ms = spike_ms if spike_every and i % spike_every == spike_every - 1 else 1000.0 / fps
            t += ms / 1000.0
            p.recent.append((t, ms)); p.count += 1; p.total_ms += ms; p.last = t; i += 1
        return t

    # 2 minutes of a menu at 30 FPS, then 20 s of play at 144 FPS
    t = feed(1000.0, 1120.0, 30)
    t = feed(t, t + 20.0, 144)
    clk.t = t + 0.05
    fps, avg, low, ft, _g = m.snapshot(False)
    chk("FPS 144 (%.1f)" % fps, 142 < fps < 146)
    chk("Avg follows the game: 144, not the lifetime average with the menu (%.1f, lifetime %.1f)"
        % (avg, 1000.0 * p.count / p.total_ms), 142 < avg < 146)
    chk("1%% low of a steady game = the FPS (%.1f)" % low, low is not None and 140 < low < 147)

    # stutter starts: every 50th frame takes 50 ms
    t = feed(t, t + 3.0, 144, spike_every=50, spike_ms=50.0)
    clk.t = t + 0.05
    _f, avg2, low2, _ft, _g = m.snapshot(False)
    chk("1%% low shows stutter within the same reading (%.1f), no 2 s wait" % low2, low2 is not None and low2 < 60)
    clk.t += 0.2
    _f, _a, low3, _ft, _g = m.snapshot(False)
    chk("1%% low on every reading (still there 0.2 s later: %.1f)" % low3, low3 is not None and low3 < 60)
    # 12 s of smooth play again: the stutter leaves the 10 s window
    t = feed(t, t + 12.0, 144)
    clk.t = t + 0.05
    _f, avg4, low4, _ft, _g = m.snapshot(False)
    chk("stutter older than 10 s is gone from 1%% low (%.1f)" % low4, low4 is not None and low4 > 140)
    chk("Avg back to 144 (%.1f)" % avg4, 142 < avg4 < 146)

    # a game just started: fewer than 100 frames -> the slowest one (1.40.0; it showed "--")
    m2 = E.FpsMonitor()
    q = m2.procs[77] = m2.ProcData()
    q.name = "game.exe"
    tt = 2000.0
    for _ in range(50):
        tt += 1 / 60; q.recent.append((tt, 1000 / 60)); q.last = tt
    clk.t = tt + 0.05
    st = m2.snapshot(False)
    chk("fewer than 100 frames: the slowest frame counts", st is not None and st[2] is not None and abs(st[2] - 60) < 1)
    chk("sessions still use their own counters (unchanged)", E.FpsMonitor.counters.__doc__.startswith("-> (frames, total ms"))
finally:
    E.time = real_time
    E.WinApi.foreground_pid = real_fg

# ---- 2. the bar's sensors while a game draws
src = open(_os.path.join(ROOT, "lmonitor", "engine.py"), encoding="utf-8").read()
bk = open(_os.path.join(ROOT, "lmonitor", "backend.py"), encoding="utf-8").read()
br = open(_os.path.join(ROOT, "lmonitor", "qt", "bridge.py"), encoding="utf-8").read()
chk("fast period 0.5 s", E.OverlayModel.FAST == 0.5)


class Reader:
    def __init__(self): self.pokes = []
    def poke(self, fast=None): self.pokes.append(fast)


gr, nr = Reader(), Reader()
gpu = types.SimpleNamespace(available=True, _lhm=False, _reader=lambda: gr,
                            read=lambda show, nvml_only=False: (50, 60, 100, 2000, (2.0, 8.0)), hot=lambda: 70)
net = types.SimpleNamespace(_bg=nr, read=lambda: None, total=lambda: (1000.0, 500.0))
settings = types.SimpleNamespace(show={k: True for k in E.Metrics.KEYS}, data={}, __getitem__=None)


class S(dict):
    show = {k: True for k in E.Metrics.KEYS}


st = S(net_unit="bytes")
cpu = types.SimpleNamespace(usage=lambda: 10.0, read=lambda a, b, c: (50, 20, 3000, False))
mem = types.SimpleNamespace(ram=lambda: types.SimpleNamespace(percent=40, used=4 * 1024 ** 3, total=16 * 1024 ** 3),
                            swap=lambda: types.SimpleNamespace(total=0, percent=0, used=0))
om = E.OverlayModel(st, cpu, gpu, mem, None)
om.network = net
om.system(fast=False)
chk("not in a game: card / network at their normal pace", gr.pokes == [] and nr.pokes == [])
om.system(fast=True)
chk("in a game: the NVIDIA card and network asked for every 0.5 s", gr.pokes == [0.5] and nr.pokes == [0.5])
gpu._lhm = True
gr.pokes.clear()
om.system(fast=True)
chk("not when the card needs the (slower) sensor library", gr.pokes == [])
chk("backend: in a game the bar's sensors every 0.5 s", "period = OverlayModel.FAST if game else" in bk
    and "system(need, fast=game)" in bk)
chk("bridge: fast only while the bar shows a game's FPS", "b.overlay_read(game=bool(fps_in_bar and self._bar_game))" in br)
chk("CPU sensors keep their pace in a game (the sensor library visits every core)", E.CpuReader.GAME_PERIOD == 2.0)

fa = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
wn = [e for e in E.WhatsNew.ENTRIES if e["version"] == "1.30.1"][0]
chk("version 1.30.1 (or newer) with What's new in Persian too",
    tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 30, 1)
    and all(x["title"] in fa and x["text"] in fa for x in wn["slides"]))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
