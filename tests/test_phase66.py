"""v1.28.2 - desktop map label sizes; fan speeds in both overlays; FPS that follows the newest
frames (no 4.5 s lag / 5 s hold); charts without holes or steps (fresh values only, the overlay
thread woken at once); a shared chart clock that steps only as often as a line moves."""
import os as _os, sys, types, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
import lmonitor.engine as E

# ---- 1. desktop map: one set of sizes, kept about the same on screen at any window size
ds = read(*Q, "yourpc", "DesktopScene.qml")
chk("map: sizes follow the overview scale (not the zoom), clamped", "parent.fit" in ds and "Math.max(0.8, Math.min(1.3, 1 / fit))" in ds)
chk("map: every tag uses the same three sizes", "font.pixelSize: sc.fsCaps" in ds and "font.pixelSize: sc.fsValue" in ds and "font.pixelSize: sc.fsSub" in ds
    and "font.pixelSize: 15;" not in ds and "font.pixelSize: 9;" not in ds)
chk("map: digits of one width (values do not jump)", '"tnum": 1' in ds)
chk("map: no letter spacing in Persian (it pulls the letters apart)", 'Tr.lang === "fa" ? 0 : 0.8' in ds)
chk("map: drives / PSU have a main value too (temperature / watts, or a dash)", ds.count("value: F.known(dl.temp) ? F.temp(dl.temp) : F.DASH") == 3)
lap = read(*Q, "yourpc", "LaptopScene.qml")
chk("laptop drawing untouched (no new sizing there)", "fsValue" not in lap and "capsSpacing" not in lap)

# ---- 2. fans in the overlays
chk("bar: a FAN group with the fan speeds", ("FAN", [("fans", "Fan speeds", 22)]) in E.Metrics.GROUPS)
chk("bar: shown by default for existing settings too", E.Settings._clean is not None and "fans" in E.Metrics.KEYS)
om = E.OverlayModel.__new__(E.OverlayModel)
om.fan_source = lambda: [("CPU Fan", 2400), ("Fan #2", None), ("GPU fan", 2750.4)]
chk("bar: each fan with its name and speed, '--' for one without a reading", om.fans_text() == "CPU 2400 · #2 -- · GPU 2750 rpm")
om.fan_source = lambda: []
chk("bar: no fans reported -> N/A", om.fans_text() == "N/A")
chk("graph overlay: a fan chart", "fans" in E.Hud.ITEMS and "fans" in E.Hud.ORDER and E.Hud.clean_items(["fps", "fans"]) == ["fps", "fans"])
import lmonitor.backend as BK
be = read("lmonitor", "backend.py")
chk("one fan list for the bar, both graph overlays and the charts", "def fan_list(self" in be and "fan_source = lambda: self.fan_list(fast=True)" in be)
chk("fan list: confirmed channels once, GPU fans, else the ASUS driver; None stays None", 'c["confirmed"] and not c["dup_of"]' in be
    and '"GPU fan"' in be and "AsusFans.read()" in be and 'None if c["state"] == "unreadable"' in be)
b = BK.Backend.__new__(BK.Backend)
item = BK.Backend._hud_fans_item(b, {"fans": {"CPU fan": [2000.0, None, 2100.0], "GPU fan": [None, None, 2600.0]}}, [],
                                 {"fans": [("CPU fan", 2100), ("GPU fan", None)]}, 3, ["#111111", "#222222", "#333333"], 0)
chk("graph overlay: one line per fan, its own color", len(item["lines"]) == 2 and item["lines"][0]["color"] == "#111111"
    and item["lines"][1]["color"] == "#222222" and item["lines"][0]["name"] == "CPU")
chk("graph overlay: every fan's speed, '--' without a reading", item["text"] == "2100 / --")
chk("graph overlay: holes stay holes (no made-up values)", item["lines"][0]["series"][1] is None)
item0 = BK.Backend._hud_fans_item(b, {"fans": {}}, [], {"fans": []}, 3, ["#111111"], 0)
chk("graph overlay: no fans -> '--' and no line", item0["text"] == "--" and item0["lines"] == [])
hud = read(*Q, "components", "GraphHud.qml")
chk("graph overlay draws every fan line + a legend", "function drawLine(ctx, v, c, area)" in hud and "model: tile.it.lines || []" in hud)
sr = read("lmonitor", "engine.py")
chk("sensors: read every second while a fan display is on screen, with their read time", "def read(self, fast=False):" in sr
    and "self.t = time.time()" in sr)

# ---- 3. FPS: the newest frames, a stall shows at once
chk("PresentMon gives each frame's exact time (QPC ms)", '"--qpc_time_ms"' in sr and '"cpustartqpctime"' in sr)
class Clk:
    t = 1000.0
clk = Clk()
fake = types.SimpleNamespace(**{k: getattr(E.time, k) for k in dir(E.time) if not k.startswith("_")})
fake.time = lambda: clk.t
fake.perf_counter = lambda: clk.t - 900.0
fake.monotonic = lambda: clk.t
real_time = E.time
E.time = fake
E.WinApi.foreground_pid = classmethod(lambda cls: 77)
try:
    m = E.FpsMonitor()
    class P:
        def __init__(self, lines): self.stdout = lines
        def poll(self): return None
    head = "Application,ProcessID,SwapChainAddress,PresentRuntime,SyncInterval,PresentFlags,AllowsTearing,PresentMode,CPUStartQPCTime,FrameTime\n"
    frames, t = [], 1000.0
    while t < 1016.0:
        ms = 2000.0 if 1012.0 <= t < 1014.0 else (1000 / 144 if t < 1006.0 else 1000 / 30)
        frames.append((t, ms)); t += ms / 1000.0
    pending, nb, nr, out = list(frames), 1001.0, 1000.0, []
    while clk.t < 1015.5:
        clk.t += 0.01
        if clk.t >= nb:
            nb += 1.0
            batch = [f for f in pending if f[0] + f[1] / 1000.0 <= clk.t]
            pending = pending[len(batch):]
            lines = [head] + ["game.exe,77,0x1,DXGI,0,0,1,Hardware: Independent Flip,%.4f,%.4f\n" % ((f[0] - 900.0) * 1000.0, f[1]) for f in batch]
            pr = P(lines); m.proc = pr; m._reader(pr)
        if clk.t >= nr:
            nr += 0.2
            st = m.snapshot(False)
            out.append((clk.t - 1000.0, None if st is None else st[0]))
    first = lambda cond, after: next((tt for tt, v in out if tt >= after and v is not None and cond(v)), 99)
    drop, frz = first(lambda v: v < 60, 6.0) - 6.0, first(lambda v: v < 10, 12.0) - 12.0
    steady = [v for tt, v in out if 2 <= tt < 5.5]
    chk("FPS: a sudden drop shows within one delivery batch (%.2f s, was 1.8 s)" % drop, drop <= 1.1)
    chk("FPS: a frozen game shows within ~2 s (%.2f s, was 3.2 s)" % frz, frz <= 2.2)
    chk("FPS: steady 144 stays 144, no N/A", steady and min(steady) > 143 and max(steady) < 145
        and not any(v is None for tt, v in out if 1.5 <= tt < 15))
finally:
    E.time = real_time
br = read("lmonitor", "qt", "bridge.py")
chk("bar FPS 5 times a second", "BAR_FPS_PERIOD = 0.2 " in br)

# ---- 4. charts: no holes when they open, no steps from repeated values
chk("overlay thread woken at once when a chart / overlay opens", "self._ov_wake.wait(wait)" in br and br.count("self._ov_wake.set()") >= 4)
chk("history: a once-a-second value goes in once (no 4x repeats in real time)", "fresh = stamp is None or stamp != self._hud_snap" in be
    and "(live.get(k) if fresh else None)" in be)
chk("real time: CPU usage really read 4x a second (own counters, one cheap call)", "vals[\"c_use\"] = self._hud_load.read()" in be)
chk("fan history: only new readings, at their read time", "if ft > self._graph_fan_t else {}" in be)
from lmonitor.graphs import GraphHistory
h = GraphHistory(keys=["a"])
for i, v in enumerate([10, None, None, None, 14]):
    h.add({"a": v}, None, 100.0 + i * 0.25)
s = h.series(1.25, 5, 101.1, 2.5)
chk("history: a slow value between two readings is a straight line, not steps", s["a"][-5:] == [10, 11, 12, 13, 14] or s["a"][-4:] == [11, 12, 13, 14])

# ---- 5. animations: the chart clock steps only as often as a line moves
clkq = read(*Q, "Lmonitor", "Clock.qml")
chk("clock: charts ask for the step they need; no chart on screen -> no ticks", "function want(key, ms)" in clkq
    and "running: clk.active && clk._n > 0" in clkq)
gc, lc = read(*Q, "components", "GraphChart.qml"), read(*Q, "components", "LiveCanvas.qml")
chk("charts: ~0.6 px per step, dropped when hidden", "0.6 * slotMs / step" in gc and "0.6 * interval / step" in lc
    and "Clock.drop(clockKey)" in gc and "Clock.drop(clockKey)" in lc)
chk("graph overlay: ~0.7 px per redraw over a game", "Math.round(0.7 / pxPerMs)" in hud)
chk("Persian titles of the graph overlay without letter spacing", 'font.letterSpacing: Tr.lang === "fa" ? 0 : 1.2' in hud)

chk("version 1.28.2 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 28, 2))
chk("What's new 1.28.2", any(e["version"] == "1.28.2" for e in E.WhatsNew.ENTRIES))
fa = read(*Q, "Lmonitor", "fa.js")
for k in ("FPS that keeps up", "Fan speeds in both overlays", "Smoother, lighter charts", "Fan speeds"):
    chk("fa: " + k, '"%s":' % k in fa)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
