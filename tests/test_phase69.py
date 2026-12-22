"""v1.30.0 - FPS in real time (the trace session flushed while an overlay shows frames; one swap
chain per program; the bar's frame time = the FPS window's average); the GPU hot spot everywhere
the GPU temperature is shown; the overlay bar redesigned (number / unit / tag parts); temperature
colors per kind of part (white / yellow / red / dark red)."""
import os as _os, sys, types
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
import lmonitor.engine as E
import lmonitor.backend as BK
Th, T = E.Thresholds, E.Theme

# ---- 1. temperature colors per kind of part
chk("CPU: 60 white, 80 yellow, 90 red, 97 dark red",
    [Th.temp(v) for v in (60, 80, 90, 97)] == [T.WHITE, T.YELLOW, T.RED, T.DARKRED])
chk("GPU: 65 white, 75 yellow, 83 red, 88 dark red",
    [Th.temp(v, "gpu") for v in (65, 75, 83, 88)] == [T.WHITE, T.YELLOW, T.RED, T.DARKRED])
chk("hot spot: 80 white, 90 yellow, 100 red, 106 dark red",
    [Th.temp(v, "hot") for v in (80, 90, 100, 106)] == [T.WHITE, T.YELLOW, T.RED, T.DARKRED])
chk("drive: 50 white, 60 yellow, 70 red, 78 dark red",
    [Th.temp(v, "drive") for v in (50, 60, 70, 78)] == [T.WHITE, T.YELLOW, T.RED, T.DARKRED])
chk("a normal 41 / 60 °C is no longer yellow / red", Th.temp(41) == T.WHITE and Th.temp(60, "gpu") == T.WHITE)
chk("no reading: no color", Th.temp(None, "gpu") is None or Th.temp(None, "gpu") == T.WHITE)
tk = read(*Q, "Lmonitor", "Tokens.qml")
chk("QML uses the same limits", "cpu: [95, 88, 75], gpu: [87, 81, 72], hot: [105, 95, 85]" in tk
    and "drive: [75, 65, 55], board: [95, 85, 70]" in tk)
chk("QML: white (text) / yellow / red / dark red", "tempWarm" in tk and "tempHot" in tk and "tempMax" in tk
    and ": ypText" in tk.split("function ypTemp")[1].split("}")[0])
import re, glob
calls = []
for f in glob.glob(_os.path.join(ROOT, *Q, "**", "*.qml"), recursive=True):
    calls += re.findall(r"Tokens\.ypTemp\(([^()]*)\)", open(f, encoding="utf-8").read())
gpu_calls = [c for c in calls if "gpu" in c.lower() or "sink" in c.lower() or ".hot" in c]
chk("every GPU / hot spot color names its kind (%d)" % len(gpu_calls),
    gpu_calls and all(("," in c) for c in gpu_calls))
chk("every drive color names its kind", all("drive" in c for c in calls if "dl.temp" in c))

# ---- 2. the GPU hot spot
nv = read("lmonitor", "hardware", "nvhot.py")
chk("NVIDIA: NVAPI thermal sensors, index 1 / 256", "0x65FE3AAD" in nv and "temperatures[1] / 256.0" in nv)
from lmonitor.hardware import nvhot
v = nvhot.hot_spot()
chk("nvhot: a plausible number or None (never raises) -> %r" % (v,), v is None or 10 < v < 130)
src = engine_source()
chk("other cards: the sensor library's own hot spot sensor", '("GPU Hot Spot", "Hot Spot", "GPU Hotspot")' in src)
chk("snapshot / history / charts carry g_hot", '"g_hot": self.gpu.hot()' in src and '"g_hot")' in src)
chk("overlay bar: a hot spot item right after the GPU temperature",
    [k for k, _, _ in E.Metrics.items("GPU")][:3] == ["g_use", "g_temp", "g_hot"])
chk("existing settings show it too (missing = on)", "g_hot" in E.Metrics.KEYS)
chk("a saved order without it: the hot spot right after the GPU temperature, not after VRAM",
    E.Metrics.clean_order({"items": {"GPU": ["g_use", "g_temp", "g_pow", "g_clk", "g_mem"]}})["items"]["GPU"]
    == ["g_use", "g_temp", "g_hot", "g_pow", "g_clk", "g_mem"]
    and E.Metrics.clean_order({"items": {"GPU": ["g_mem", "g_temp", "g_use", "g_pow", "g_clk"]}})["items"]["GPU"]
    == ["g_mem", "g_temp", "g_hot", "g_use", "g_pow", "g_clk"])
chk("bar: units and tags at the numbers' size (no small font)", "size='2'" not in read(*Q, "components", "OverlayBar.qml"))
be = read("lmonitor", "backend.py")
chk("Your PC and the dashboard get the hot spot", '"hot": s.get("g_hot")' in be and be.count('"hot": s.get("g_hot")') >= 2)
chk("graph overlay: GPU temperature as core + hot spot lines", "_hud_gpu_temp_item" in be and '"hot spot"' in be)
gp = read(*Q, "pages", "GraphsPage.qml")
# 1.40.0: the hot spot is a line of its own you can add (and part of the Temperatures preset)
chk("Graphs page: the hot spot as a line", 'key: "g_hot"' in gp and '"c_temp", "g_temp", "g_hot"' in gp)
pn, lp = read(*Q, "yourpc", "Panel.qml"), read(*Q, "yourpc", "LivePanel.qml")
chk("Your PC: hot spot stat, overview and live card", 'Tr.t("Hot spot")' in pn and "gpuStat(" in pn and "Math.round(gpu.hot)" in pn)
chk("maps: the GPU label names the hot spot", all('Tr.t("hot spot")' in read(*Q, "yourpc", f)
                                                   for f in ("LaptopScene.qml", "DesktopScene.qml")))
chk("Hardware: the hot spot among the card's facts (1.40.0)", '["Hot spot", page.n0(page.yg.hot' in read(*Q, "pages", "HardwarePage.qml"))
fa = read(*Q, "Lmonitor", "fa.js")
chk("Persian", '"Hot spot": "داغ‌ترین نقطه"' in fa and '"hot spot": "داغ‌ترین نقطه"' in fa)
# a card without a hot spot: no empty item in the bar
b = BK.Backend.__new__(BK.Backend)
b.settings = types.SimpleNamespace(show={"g_temp": True, "g_hot": True}, __getitem__=None)
class S(dict):
    show = {"g_temp": True, "g_hot": True}
st = S(order=E.Metrics.default_order())
b.settings = st
b.value_hex = lambda: "#ffffff"
b.group_colors = lambda: {}
view = b.overlay_view({"g_temp": ("62°C", None), "g_hot": ("--", None)})
keys = [it["key"] for g in view["groups"] for it in g["items"]]
chk("bar: no hot spot reported -> no '--' item", keys == ["g_temp"])
view = b.overlay_view({"g_temp": ("62°C", None), "g_hot": ("74°C", T.WHITE)})
it = [i for g in view["groups"] for i in g["items"]]
chk("bar: core and hot spot", [i["key"] for i in it] == ["g_temp", "g_hot"] and it[1]["tag"] == "hot" and it[1]["value"] == "74")

# ---- 3. the overlay bar: number / unit / tag
P = BK.Backend.overlay_parts
chk("parts: 62°C", P("g_temp", "62°C") == ("", "62", "°C"))
chk("parts: Avg / 1% Low", P("avg", "Avg 118") == ("avg", "118", "") and P("low", "1%Low 90") == ("1% Low", "90", ""))
chk("parts: arrows become the tag", P("n_down", "↓ 1.2 MB/s") == ("↓", "1.2", "MB/s"))
chk("parts: N/A, --, fan list stay whole", P("fps", "N/A") == ("", "N/A", "") and P("ft", "-- ms") == ("", "--", "ms")
    and P("fans", "CPU 2400 · GPU 2700 rpm")[1] == "CPU 2400 · GPU 2700 rpm")
ob = read(*Q, "components", "OverlayBar.qml")
chk("bar: no '|' text separators, thin lines instead", 'text: "|"' not in ob and "a thin line between two groups" in ob)
chk("bar: still one styled text per group (cheap)", ob.count("textFormat: Text.StyledText") == 2)
chk("bar: the user's font really used (was Text.style inside the delegates)", "bar.fontName" in ob and "style.font_resolved ||" in ob
    and "font.family: style.font_resolved" not in ob)
chk("bar: group names as big as the numbers, one space between items (feedback: too small, too long)",
    "readonly property int labelPx: px" in ob and 'if (i > 0) s += "&nbsp;"' in ob)

# ---- 4. FPS in real time
chk("the trace session is flushed (ControlTraceW, FLUSH) every 0.02 s while FPS is shown",
    "EVENT_TRACE_CONTROL_FLUSH" in src and E.FpsMonitor.FLUSH_PERIOD == 0.02 and "def _flusher" in src)
rc = E.FpsMonitor.flush_session("LmonitorTestNoSuchSession")
chk("flush call accepted by Windows (no such session -> 4201, not a crash): %s" % rc, rc in (4201, 5))

class Clk:
    t = 1000.0
clk = Clk()
fake = types.SimpleNamespace(**{k: getattr(E.time, k) for k in dir(E.time) if not k.startswith("_")})
fake.time = lambda: clk.t
fake.perf_counter = lambda: clk.t - 900.0
fake.monotonic = lambda: clk.t
real_time = E.time
E._patch("time", fake)
E.WinApi.foreground_pid = classmethod(lambda cls: 77)
head = "Application,ProcessID,SwapChainAddress,PresentRuntime,SyncInterval,PresentFlags,AllowsTearing,PresentMode,CPUStartQPCTime,FrameTime\n"
class Pr:
    def __init__(self, lines): self.stdout = lines
    def poll(self): return None


def run(batch_s, chains=False):
    """A game at 144 FPS that drops to 40 at t=6 s; frames delivered every batch_s seconds.
    -> seconds until the bar shows the drop, steady FPS seen, bar frame times seen."""
    clk.t = 1000.0
    m = E.FpsMonitor()
    frames, t = [], 1000.0
    while t < 1010.0:
        ms = 1000 / 144 if t < 1006.0 else 1000 / 40
        frames.append((t, ms, "0x1")); t += ms / 1000.0
    if chains:                                       # a second swap chain at 30 FPS (a launcher layer)
        t = 1000.0
        while t < 1010.0:
            frames.append((t, 1000 / 30, "0x2")); t += 1 / 30
        frames.sort()
    pending, nb, nr, out = list(frames), 1000.0 + batch_s, 1000.0, []
    while clk.t < 1009.5:
        clk.t += 0.01
        if clk.t >= nb:
            nb += batch_s
            batch = [f for f in pending if f[0] + f[1] / 1000.0 <= clk.t]
            pending = [f for f in pending if f[0] + f[1] / 1000.0 > clk.t]
            lines = [head] + ["game.exe,77,%s,DXGI,0,0,1,Hardware: Independent Flip,%.4f,%.4f\n"
                              % (f[2], (f[0] - 900.0) * 1000.0, f[1]) for f in batch]
            pr = Pr(lines); m.proc = pr; m._reader(pr)
        if clk.t >= nr:
            nr += 0.2
            st = m.snapshot(False)
            out.append((clk.t - 1000.0, None if st is None else st[0], None if st is None else st[3]))
    drop = next((tt for tt, v, _ in out if tt >= 6.0 and v is not None and v < 60), 99) - 6.0
    steady = [v for tt, v, _ in out if 2 <= tt < 5.5 and v is not None]
    fts = [f for tt, v, f in out if 2 <= tt < 5.5 and f is not None]
    return drop, steady, fts


try:
    slow, _, _ = run(1.0)
    fast, steady, fts = run(0.15)
    chk("FPS: with 1 s batches (before) a drop shows after %.2f s" % slow, slow > 0.6)
    chk("FPS: with the session flushed (0.1 s + PresentMon's 0.1 s) it shows after %.2f s" % fast, fast <= 0.45 and fast < slow / 2)
    chk("FPS: steady 144 stays 144 (%.1f - %.1f)" % (min(steady), max(steady)), min(steady) > 142 and max(steady) < 146)
    chk("frame time: the average of the same frames (6.9 ms, no single-frame noise)", fts and all(6.8 < f < 7.1 for f in fts))
    _, steady2, _ = run(0.15, chains=True)
    chk("two swap chains: the main one only (%.1f - %.1f, was ~174)" % (min(steady2), max(steady2)),
        min(steady2) > 142 and max(steady2) < 146)
finally:
    E._patch("time", real_time)

# ---- 5. version
_e130 = [e for e in E.WhatsNew.ENTRIES if e["version"] == "1.30.0"]
chk("version 1.30.0 or later with its What's new (4 slides) in Persian too",
    tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 30, 0)
    and len(_e130) == 1 and len(_e130[0]["slides"]) == 4
    and all(s["title"] in fa and s["text"] in fa for s in _e130[0]["slides"]))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
