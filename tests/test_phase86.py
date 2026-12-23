"""1.41.0 - Sessions: smart, fully automatic analysis (engine SessionSmart; reads only, changes nothing)
- each sample's state: cap / V-Sync, GPU, CPU (the BUSIEST core), power (driver or battery), heat,
  and loading / menu / alt-tab left out of every number and every drop
- a drop = under 75 % of the cap or of this game's normal learned from its earlier sessions
- hitches (frames over twice the median) per minute
- each drop: its most likely cause with how sure (high / medium) or "not visible in the sensors", a tip
- a colour-coded timeline and one sentence for the whole game, English + Persian
- the recorder's new samples (busiest core, in front, mains power, disk reads, frame times, V-Sync, busy app)
- old sessions (without the new samples) still open"""
import io, os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

import lmonitor.engine as E
S = E.SessionSmart

def make(n=300, fps=None, **cols):
    """n samples (2 s apart) of a played game: 100 FPS, GPU 70 %, busiest core 50 %, in front, on mains."""
    c = {"t": [1000.0 + 2 * i for i in range(n)], "fps": list(fps) if fps else [100.0] * n,
         "g_use": [70] * n, "c_use": [30] * n, "core": [50] * n, "fg": [True] * n, "ac": [True] * n, "io": [1.0] * n,
         "ft_med": [10.0] * n, "hitch": [0] * n, "sync": [0.0] * n, "g_plim": [False] * n, "g_therm": [False] * n,
         "c_temp": [70] * n, "c_clk": [4000] * n, "ram": [60] * n, "avail": [8.0] * n, "vram": [4] * n,
         "vram_total": [8] * n, "bg": [None] * n}
    for k, v in cols.items():
        c[k] = v
    return c

# ---- 1. a cap: flat FPS with power to spare; V-Sync from PresentMon's SyncInterval
c = make(fps=[120.0 + (i % 3) * 0.5 for i in range(300)], g_use=[60] * 300)
r = S.analyze(c, None, 144)
chk("cap: found at 120, an FPS limit (no V-Sync)", r["cap"] == {"fps": 120, "kind": "limit"} and r["main"] == "cap")
c2 = make(fps=[143.5] * 300, g_use=[60] * 300, sync=[1.0] * 300)
chk("V-Sync: SyncInterval on at a cap near the screen's Hz", S.analyze(c2, None, 144)["cap"]["kind"] == "vsync")
chk("no cap when the graphics card was full at the plateau (that is a limit)",
    S.analyze(make(fps=[90.0] * 300, g_use=[99] * 300), None, 144)["cap"] is None)
chk("verdict: one sentence in both languages", isinstance(r["verdict"], list) and len(r["verdict"]) == 2
    and r["verdict"][0] == "The game was smooth the whole time. The game was locked at 120 FPS." and r["verdict"][1])

# ---- 2. GPU-bound and CPU-bound (the busiest core, not the average)
g = S.analyze(make(fps=[60.0 + (i % 40) for i in range(300)], g_use=[98] * 300), None, None)
chk("GPU-bound: the graphics card at 95 %+", g["main"] == "gpu" and g["cap"] is None)
cpu = S.analyze(make(fps=[50.0 + (i % 30) for i in range(300)], g_use=[60] * 300, c_use=[22] * 300, core=[97] * 300), None, None)
chk("CPU-bound from the busiest core while the processor's average is only 22 %", cpu["main"] == "cpu")
chk("older sessions without the busiest core fall back to the average", S.analyze(
    {k: v for k, v in make(fps=[50.0 + (i % 30) for i in range(300)], g_use=[60] * 300, c_use=[95] * 300).items() if k != "core"},
    None, None)["main"] == "cpu")

# ---- 3. power and heat
chk("power: on battery", S.analyze(make(fps=[50.0 + (i % 30) for i in range(300)], ac=[False] * 300), None, None)["main"] == "power")
chk("power: the driver's power limit while busy", S.analyze(make(fps=[50.0 + (i % 30) for i in range(300)], g_use=[90] * 300,
                                                                 g_plim=[True] * 300), None, None)["main"] == "power")
chk("heat: the driver said slowed by heat", S.analyze(make(fps=[50.0 + (i % 30) for i in range(300)], g_therm=[True] * 300),
                                                      None, None)["main"] == "thermal")

# ---- 4. loading / menu / alt-tab are left out of everything
n = 300
f = [100.0] * n
for i in range(100, 110): f[i] = 2.0                   # a loading screen
for i in range(150, 160): f[i] = 400.0                 # a menu
fg = [True] * n
for i in range(200, 215): fg[i] = False                # alt-tab
r = S.analyze(make(fps=f, fg=fg), None, None)
chk("loading, menu and alt-tab left out: no drop, the played FPS unchanged", r["drops"] == [] and r["play_fps"] == 100.0
    and r["left_out_secs"] == (10 + 10 + 15) * 2)
st = [x[0] for x in r["timeline"]]
chk("... and shown on the timeline", "loading" in st and "menu" in st and "pause" in st)
io_load = [1.0] * n
f2 = [100.0] * n
for i in range(50, 60): f2[i], io_load[i] = 30.0, 200.0
chk("heavy disk reads at a low frame rate = loading, not a drop", S.analyze(make(fps=f2, io=io_load), None, None)["drops"] == [])

# ---- 5. a drop is under the cap / this game's normal, never "under the last minute"
slow = S.analyze(make(fps=[40.0] * 300, g_use=[99] * 300), None, None)
chk("a game slow all along has no drops (it has a limit)", slow["drops"] == [])
norm = S.learn([{"smart": {"play_fps": 100, "main": "gpu"}}, {"smart": {"play_fps": 110, "main": "gpu"}}, {"avg_fps": 90}])
chk("this game's normal learned from earlier sessions", norm["fps"] == 100 and norm["n"] == 3)
chk("no normal from fewer than two sessions", S.learn([{"avg_fps": 80}]) is None and S.learn([{"avg_fps": 80, "live": True}] * 5) is None)
r = S.analyze(make(fps=[60.0] * 300, g_use=[99] * 300), norm, None)
chk("against the learned normal: 60 FPS all session is a long drop from 100", r["ref_kind"] == "normal" and len(r["drops"]) == 1)
f3 = [120.0] * 300
for i in range(100, 104): f3[i] = 60.0
r = S.analyze(make(fps=f3, g_use=[60] * 300), None, None)
chk("a drop under the cap: when, how far, how long", r["ref_kind"] == "cap" and len(r["drops"]) == 1
    and r["drops"][0]["at"] == 200 and r["drops"][0]["low"] == 60 and r["drops"][0]["secs"] == 8)
f4 = [120.0] * 300
f4[1] = 30.0
chk("nothing is counted in the first seconds (the game settling in)", S.analyze(make(fps=f4, g_use=[60] * 300), None, None)["drops"] == [])

# ---- 6. causes, with how sure
def drop_with(low=50.0, **cols):
    f = [120.0] * 300
    for i in range(100, 103): f[i] = low
    base = make(fps=f, g_use=[60] * 300)
    for k, (i0, i1, v) in cols.items():
        for i in range(i0, i1): base[k][i] = v
    return S.analyze(base, None, None)["drops"][0]
d = drop_with(bg=(99, 100, ["chrome.exe", 40.0, 2.0]))
chk("a background app that took the processor at that moment", d["cause"] == "bg" and d["conf"] == "medium"
    and "chrome.exe" in d["text"][0] and "chrome.exe" in d["text"][1] and "chrome.exe" in d["tip"][0])
chk("... or the disk", drop_with(bg=(101, 102, ["onedrive.exe", 1.0, 80.0]))["cause"] == "bg")
chk("the busiest core at its limit while the GPU waited: CPU, sure", drop_with(core=(100, 103, 99))["conf"] == "high")
chk("the driver's heat flag: sure", drop_with(g_therm=(100, 102, True))["cause"] == "thermal_drv")
chk("the game reading from the disk during play (not a loading screen): loading a new area",
    drop_with(low=80.0, io=(100, 103, 60.0))["cause"] == "stream")
chk("full memory: sure", drop_with(ram=(100, 103, 95))["cause"] == "ram")
u = drop_with()
chk("nothing in the sensors: 'cause not visible', never a guess", u["cause"] == "unknown" and u["conf"] == "unknown"
    and u["text"][0] == "Lmonitor could not see the reason.")
chk("every cause has its text and tip in both languages", all(len(S.T[k]) == 2 and len(S.TIPS[k]) == 2 for k in S.T))

# ---- 7. hitches per minute and tips
h = S.analyze(make(hitch=[1] * 300), None, None)
chk("hitches per minute (one per 2 s sample = 30 a minute)", h["hitches_pm"] == 30.0)
chk("old sessions without frame times: no hitch number (not 0)", S.analyze(
    {k: v for k, v in make().items() if k not in ("hitch", "ft_med")}, None, None)["hitches_pm"] is None)
tips = S.tips(S.analyze(make(fps=[120.0] * 300, g_use=[60] * 300), None, None))
chk("tip for a cap: raise the frame limit", tips and "Raise the FPS lock" in tips[0][0] and tips[0][1])
chk("an old session with only the original samples still opens", S.analyze(
    {"t": [1.0 * i for i in range(40)], "fps": [60.0] * 40, "g_use": [50] * 40, "c_use": [30] * 40}, None, None)["play_fps"] == 60.0)
chk("empty or tiny sessions: nothing said, no error", S.analyze({"t": [1, 2], "fps": [None, None]}, None, None)["verdict"] is None)

# ---- 8. the recorder and the page
src = read("lmonitor", "engine", "sessions.py")
chk("recorder: the new samples", all(k in src for k in ('"core", "fg", "ac", "io", "ft_med", "hitch", "frames", "sync", "bg"',
                                                         "psutil.cpu_percent(percpu=True)", "WinApi.foreground_pid() == cur[\"pid\"]",
                                                         "io_counters().read_bytes", "self.fps.frame_window(", '"hz": screen_hz()')))
chk("recorder: the app scan every 6 s, the busiest app kept with its moment", "SCAN_EVERY = 3" in src and 'c["bg"][-1] = top' in src)
chk("recorder: saves the analysis, with this game's learned normal", 'summary["smart"] = smart' in src and '"normal": self._normal(name)' in src)
fp = read("lmonitor", "engine", "fps.py")
chk("PresentMon: SyncInterval read, frames of a moment available", '"syncinterval"' in fp and "def frame_window(self, pid, since)" in fp)
hz = E.screen_hz()
chk("the screen's refresh rate (or None)", hz is None or 20 <= hz <= 1000)
be = read("lmonitor", "backend.py")
chk("report: the analysis, older sessions worked out from their samples", "def session_smart(self, sid, sm, earlier)" in be
    and '"smart": smart, "tips": tips' in be and 'first = SessionSmart.tips(smart)' in be and 'tips = GameOptions.tips(first' in be and 'timeline=(smart or {}).get("timeline")' in be)
sp = read(*Q, "pages", "SessionsPage.qml")
chk("page: one sentence, chips, timeline, drops with cause / how sure / tip",
    all(x in sp for x in ("page.part(page.sm.verdict, true)", 'objectName: "smartChips"', 'objectName: "timeline"', 'objectName: "smartDrops"',
                          "page.both(modelData.tip)", "page.rep.tips")))
fa = read(*Q, "Lmonitor", "fa.js")
need = ("Played", "not counted", "Usual without an FPS lock", "Cap", "Stutter", "a minute", "FPS lock", "Power limit", "Heat", "Loading",
        "Menu", "The game was behind another window", "Different reasons", "When FPS fell", "sure", "likely", "not known", "75% of the FPS lock", " s")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)
# ---- 9. follow-up: frame generation, Reflex / VRR caps, latency, the menu order, the redesign
fpg = E.FpsMonitor.generated
chk("frame type: generated (DLSS / FSR / XeSS FG, AFMF), rendered, repeated",
    fpg("Intel XeFG") is True and fpg("AMD_AFMF") is True and fpg("Application") is False and fpg("") is False
    and fpg(None) is False and fpg("Repeated") is None)
n = 300
fgc = make(fps=[120.0] * n, g_use=[60] * n, rfps=[60.0] * n, gen=[0.5] * n)
for i in range(100, 104): fgc["rfps"][i] = 30.0                          # the GAME's pace fell; the shown FPS did not
r = S.analyze(fgc, None, 144)
chk("frame generation: analysed on the rendered frames, both numbers kept",
    r["fgen"] is True and r["play_fps"] == 120.0 and r["play_rfps"] == 60.0 and r["cap"]["fps"] == 60 and r["cap"]["shown"] == 120)
chk("frame generation: a fall of the rendered frames is a drop even when the shown FPS stays", len(r["drops"]) == 1 and r["drops"][0]["low"] == 30)
chk("frame generation: the verdict says both", "locked at 120 FPS" in r["verdict"][0] and "made 60 of them" in r["verdict"][0] and "60 تا را ساخت" in r["verdict"][1])
chk("no frame generation: the shown FPS is analysed", S.analyze(make(fps=[120.0] * n, g_use=[60] * n, gen=[0.0] * n), None, 144)["fgen"] is False)
vr = S.analyze(make(fps=[138.0 + (i % 3) * 0.4 for i in range(n)], g_use=[70] * n, sync=[0.0] * n), None, 144)
chk("Reflex / VRR: 138 on a 144 Hz screen is a cap, not a drop", vr["cap"]["kind"] == "vrr" and vr["drops"] == [] and vr["main"] == "cap")
chk("... and no 'raise the frame limit' tip for it (it is meant to be there)",
    not any("FPS lock" in x[0] for x in S.tips(vr)) and "just right for your screen" in vr["verdict"][0])
lat = S.analyze(make(lat=[25.0] * n), None, None)
chk("PC latency averaged over the played time; none when the game does not report it",
    lat["lat_ms"] == 25.0 and S.analyze(make(), None, None)["lat_ms"] is None)
chk("recorder: rendered FPS, generated share and latency per sample", all(k in src for k in ('"rfps", "gen", "lat"', 'w.get("rms")', 'out["lat"] = round(')))
chk("PresentMon: FrameType and the PC latency columns read", '"frametype"' in fp and '"mspclatency"' in fp and "def frame_window" in fp)
mq = read(*Q, "Main.qml")
order = [l.split('label: "')[1].split('"')[0] for l in mq.splitlines() if l.strip().startswith('{label: "')]
chk("menu order: Hardware -> Sessions -> Overlay, the Home pages stay first", order[:5] == ["Your PC", "Classic", "Hardware", "Sessions", "Overlay"])
grp = [l.split('key: "')[1].split('"')[0] for l in mq.splitlines() if l.strip().startswith('{key: "')]
chk("sidebar groups in the same order", grp[:4] == ["home", "hw", "ses", "ovl"])
sm_ = read("tests", "ui_smoke", "smoke.py")
chk("the window test walks the pages in the new order", 'PAGES = ["Your PC", "Classic", "Hardware", "Sessions", "Overlay",' in sm_)
chk("page search still hides the Home page that is not chosen (by index 0 / 1)", "hidden: [1 - win.homePage]" in mq)
chk("redesign: verdict, key numbers, timeline, drops, limits (1.42.0: what, then why), then details closed by default",
    sp.index("id: verdictBox") < sp.index('objectName: "keyNumbers"') < sp.index('objectName: "timeline"') < sp.index('objectName: "smartDrops"')
    < sp.index('objectName: "smartLimits"') < sp.index('objectName: "tipsBlock"') < sp.index('objectName: "sessionDetails"') and "visible: detailsOpen.open" in sp)
chk("redesign: key numbers wrap to two columns in a small window", "columns: width < 520 ? 2 : 4" in sp)
chk("redesign: only the design system's colours (no colour written in the page)", not __import__("re").search(r'"#[0-9A-Fa-f]{3,8}"', sp))
chk("old sessions: analysis falls back to what they have", "if smp else None" in be and "page.sm && page.sm.verdict ? page.part(page.sm.verdict, true) : Tr.t(page.rep.verdict" in sp)
need2 = ("drawn by the game", "average", "Moment by moment", "What decided the FPS", "Also noticed", "Charts and details", "Delay until you see it", "Hottest",
         "°C processor / graphics")
miss2 = [k for k in need2 if ('"%s":' % k) not in fa]
chk("Persian texts, follow-up %s" % (miss2 or ""), not miss2)

code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
chk("reads only: nothing in Windows, the game or the hardware is changed",
    not any(x in code for x in ("SetWindowPos", "powercfg", "SetPriority", "nice(", "suspend(", "kill(", "terminate(")))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
