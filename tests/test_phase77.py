"""v1.40.0 - release readiness: settings that survive a damaged file, every kind of warning that can be
switched off stays off, damaged databases, updates with any Windows user name, no made-up zero,
the graphics driver restarting, laptops without a known case type, honest drawings, no helper
program left behind."""
import os as _os, sys, json, tempfile, time, subprocess, hashlib, random, sqlite3
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
from srcread import engine_source
import lmonitor.engine as E
from lmonitor import updater as U
from lmonitor.hardware import hardware_layout as H, partitions as P
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
tmp = tempfile.mkdtemp(prefix="lm77_")
E.Paths.CFG_DIR = tmp
for a, f in (("CFG_FILE", "settings.json"), ("CFG_BACKUP", "settings.bak.json"), ("LOG_FILE", "error.log"), ("OLD_CFG_DIR", "none")):
    setattr(E.Paths, a, _os.path.join(tmp, f))

# ---- settings
s = E.Settings(); s["alerts_off"] = ["disk", "batt", "cpu"]; s["ui_accent"] = "mint"; s.save()
s = E.Settings()
chk("switched-off disk and battery warnings stay off after a restart", s["alerts_off"] == ["batt", "cpu", "disk"])
open(E.Paths.CFG_FILE, "wb").write(b"\x00" * 900)                      # what a power cut leaves
s = E.Settings()
chk("a damaged settings file: the last good copy is used", s["ui_accent"] == "mint" and s["alerts_off"] == ["batt", "cpu", "disk"])
chk("... and the damaged one is kept aside", _os.path.exists(_os.path.join(tmp, "settings.bad.json")))
s.save(); chk("... and saving works again", json.load(open(E.Paths.CFG_FILE))["ui_accent"] == "mint")
chk("no temporary files are left", not [f for f in _os.listdir(tmp) if f.endswith(".tmp")])
rnd = random.Random(7)
junk = [None, True, False, -1, 0, 3.7, 1e308, float("inf"), float("nan"), "", "x" * 5000, "\u0000", [], [1, [2]], {}, {"a": {"b": 1}}, [None], -10 ** 30]
crash = None
for i in range(1500):
    raw = {k: (rnd.choice(junk) if rnd.random() < 0.4 else v) for k, v in E.Settings.DEFAULTS.items()}
    raw["show"], raw["order"] = rnd.choice(junk), rnd.choice(junk)
    raw["game_profiles"] = rnd.choice(junk + [{"g.exe": {"x": rnd.choice(junk), "text": rnd.choice(junk)}}])
    open(E.Paths.CFG_FILE, "w").write(json.dumps(raw))
    try:
        x = E.Settings()
        if set(x.data) < set(E.Settings.DEFAULTS) or not isinstance(x.show, dict):
            crash = "missing keys"
        x.begin_game("g.exe"); x.end_game(); x.save()
    except Exception as e:
        crash = "%s: %s" % (type(e).__name__, e); break
chk("1500 settings files full of wrong values: never a crash (%s)" % crash, crash is None)

# ---- databases
p = _os.path.join(tmp, "sessions.db"); open(p, "wb").write(b"this is not a database" * 200)
st = E.SessionStore(p)
sid = st.save({"game": "a.exe", "start": 1.0, "duration": 60.0}, {"t": [1, 2]})
chk("a damaged session file: a new one is started, the old one kept aside", len(st.list()) == 1 and _os.path.exists(p + ".damaged"))
p = _os.path.join(tmp, "netmeter.db"); open(p, "wb").write(b"\x01\x02" * 900)
m = E.NetMeter(p, read=dict); m._pending = {300: [5, 6]}; m.flush(now=400)
chk("a damaged network count: counted again", m.slots(0) == [(300, 5, 6)])

src_engine = engine_source()

from types import SimpleNamespace as NS_

# ---- readings
c = E.CpuLoad(); vals = [(0, 0), (50, 100), (50, 100)]
c._times = lambda: vals.pop(0); c.prev = c._times(); a, b = c.read(), c.read()
chk("CPU load asked twice in one clock tick: the same value, not 0", a == 50 and b == 50)
chk("CPU load asked right after start: a number (the bar and the charts format it)", all(isinstance(E.CpuLoad().read(), float) for _ in range(20)))
class NV:
    calls = []
    def nvmlShutdown(self): self.calls.append("down")
    def nvmlInit(self): self.calls.append("init")
    def nvmlDeviceGetHandleByIndex(self, i): return "new"
    def __getattr__(self, n):
        if n in ("NVML_TEMPERATURE_GPU", "NVML_CLOCK_GRAPHICS"): return 0
        if n.startswith("nvmlDevice"):
            def f(h, *a):
                if h != "new": raise RuntimeError("GPU is lost")
                return type("U", (), {"gpu": 12, "total": 8 << 30, "used": 1 << 30})() if ("Utilization" in n or "Memory" in n) else 44
            f.__name__ = n
            return f
        raise AttributeError(n)
real = E.pynvml; E._patch("pynvml", NV())
try:
    g = E.GpuReader.__new__(E.GpuReader); g.host, g.handle, g.available, g.errors, g.name = None, "old", True, {}, "x"
    for _ in range(g.REINIT_AFTER): g._poll()
    g._poll()
    chk("graphics driver restarted: connected again, readings are back", NV.calls == ["down", "init"] and g._cache[0] == 12 and g._cache[1] == 44)
finally:
    E._patch("pynvml", real)
f = E.FpsMonitor(); d = f.ProcData(); d.last = time.time() - 100; f.procs[5] = d; d2 = f.ProcData(); d2.last = time.time(); f.procs[6] = d2
f.forget_old(); chk("programs that stopped drawing are let go", list(f.procs) == [6])
be, br = read("lmonitor", "backend.py"), read("lmonitor", "qt", "bridge.py")
chk("failed readings are never shown as live", "self.telemetry.snap = {}" in be and "OLD_AFTER" in be)

# ---- FPS that follows the game
F = E.FpsMonitor
steady = [1000 / 60.0] * 600
chk("1% Low: one hitch of half a second does not hold the number down for 10 s", abs(F.low_now(steady[:20] + [500.0] + steady) - 60) < 1)
chk("1% Low: frames that are slow again and again do show", F.low_now(([50.0] + [10.0] * 49) * 12) <= 21)
chk("1% Low: not guessed from a few frames", F.low_now([10.0] * 29) is None and F.low_now([10.0] * 98 + [20.0]) == 50.0 and F.low_now([40.0] * 130) == 25.0)
chk("frames come through a trace session of Lmonitor's own", F.SESSION == "LmonitorFrames" and '"--session_name", self.SESSION' in src_engine)
class Pr:
    def __init__(self, lines): self.stdout = lines
    def poll(self): return None
m = F(); m.proc = pr = Pr(["Application,ProcessID,MsBetweenPresents\n", "g.exe,5,94000\n"] + ["g.exe,5,10\n"] * 20); m._reader(pr)
chk("the time before the first frame is not a frame", m.counters(5)[0] == 20 and m.counters(5)[1] == 200.0)
m._lags.clear(); n_ = time.time(); m._lags.extend([(n_, 0.2)] * 99 + [(n_, 1.9)])
chk("one late frame does not push the frame-time line back", m.lag() < 0.3)
m.proc = None

class Dead:
    ended = False
    def poll(self): return None
    def terminate(self): self.ended = True
def watch(rc, lines, age, wanted=0.0, dry=0):
    w = F(); pp = Dead(); t_ = time.time(); w.flush_session = lambda n=None: rc; w.stop_session = lambda n=None: 0
    w._lines, w._started, w._want_t, w._dry = lines, t_ - age, t_ - wanted, dry
    return w._restart_if_dead(pp, t_) and pp.ended
chk("no frame ever came while FPS is shown: PresentMon is started again after a minute", watch(0, 0, 70) and not watch(0, 0, 20))
chk("... less and less often, and not while nobody looks at FPS", not watch(0, 0, 100, dry=2) and watch(0, 0, 250, dry=2) and not watch(0, 0, 70, wanted=10))
PQ = E.PresentQueue; began = []
class FakeQ(PQ):
    def start(self): began.append(1); return True
    def stop(self): began.append(0)
E._patch("PresentQueue", FakeQ)
w = F(); w.flush_session = lambda n=None: 0; w._started, w._want_t = time.time() - 6, time.time()
w._program_in_front = lambda: False; w._restart_if_dead(Dead(), time.time())
chk("only the desktop in front: nothing is listened to", began == [] and w.direct is None)
w._program_in_front = lambda: True; w.proc = Dead(); w._restart_if_dead(w.proc, time.time())
chk("PresentMon gives nothing for 4 s: the frames are read directly", began == [1] and w.direct is not None)
w._names[77] = "game.exe"; q0 = time.perf_counter() - 2.0
for i in range(200): w._direct_frame(77, 1, q0 + i * 0.01)
E.WinApi.foreground_pid = classmethod(lambda c: 77); sn = w.snapshot(True, 2.0)
chk("... with the same numbers (100 FPS, 10 ms)", sn is not None and abs(sn[0] - 100) < 1 and abs(sn[3] - 10) < 0.1 and abs(sn[2] - 100) < 1)
w.proc = pr = Pr(["Application,ProcessID,MsBetweenPresents\n", "game.exe,77,10\n"]); w._reader(pr)
chk("... until PresentMon gives frames again", began == [1, 0] and w.direct is None); w.proc = None
E._patch("PresentQueue", PQ)
chk("its trace session was ended by another program: started again", watch(4201, 500, 60) and not watch(0, 500, 60))

m = F(); m.proc = pr = Pr(["Application,ProcessID,MsBetweenPresents,CPUStartQPCTimeInMs\n"] + ["g.exe,5,10,%.3f\n" % ((time.perf_counter() - 0.5) * 1000 + i * 10) for i in range(20)]); m._reader(pr)
chk("the exact time of each frame is read with PresentMon 2.6's column names too", 0.2 < time.time() - m.procs[5].recent[-1][0] < 0.5); m.proc = None

C_ = E.CalmNumbers({"fps": 1.0}); out = []
for i in range(100): out.append(C_.read({"fps": 100 + (i % 5) - 2 + (0.4 if i % 2 else 0)}, 50 + i * 0.1)["fps"])
chk("a steady game: the number stands still", len(set(out[10:])) == 1)
C_ = E.CalmNumbers({"fps": 1.0}); out = [C_.read({"fps": 100.0 if i < 50 else 60.0}, 50 + i * 0.1)["fps"] for i in range(100)]
chk("a real change is on screen with the very next reading", out[49] == 100.0 and out[50] == 60.0)
def dwell(o): i = [n for n in range(1, len(o)) if o[n] != o[n - 1]]; return min([b - a for a, b in zip(i, i[1:])] or [99])
C_ = E.CalmNumbers({"fps": 1.0}); out = [C_.read({"fps": 60.0 + i}, 50 + i * 0.1)["fps"] for i in range(60)]
chk("a number that climbs: close behind, and each one stands for half a second", all(abs(v - (60 + i)) <= 6 for i, v in enumerate(out)) and dwell(out) >= 5)
C_ = E.CalmNumbers({"fps": 1.0}); out = [C_.read({"fps": 69.0 if i % 10 == 3 else 72.0}, 50 + i * 0.1)["fps"] for i in range(90)]
chk("one small hitch does not make the number flicker", len(set(round(v) for v in out)) == 1)
C_ = E.CalmNumbers({"fps": 1.0}); out = [C_.read({"fps": v}, 50 + i * 0.1)["fps"] for i, v in enumerate([120.0] * 30 + [95.0] + [60.0] * 30)]
chk("a big drop is complete 0.3 s after its start", out[30] == 95.0 and out[32] == 60.0)
chk("no frames: N/A at once, and back at once", C_.read({"fps": None}, 60.0)["fps"] is None and C_.read({"fps": 80.0}, 60.1)["fps"] == 80.0)

from lmonitor.backend import Backend as _Bk
bk = _Bk.__new__(_Bk); bk.telemetry = NS_(interval=1.0, snap={}); seen_ = set(); t_end = time.time() + 1.6
while time.time() < t_end:
    seen_.add(bk._now_numbers({"c_use": time.perf_counter()})["c_use"]); time.sleep(0.05)
chk("the window's numbers change once a second, as in 1.31.5", len(seen_) == 2)

# ---- helper programs
if _os.name == "nt":
    code = ("import sys,subprocess,os; sys.path[:0]=[%r,%r]; import lmonitor.engine as E\n"
            "p=subprocess.Popen([E.sys32('ping.exe'),'-n','60','127.0.0.1'],stdout=subprocess.DEVNULL,creationflags=0x08000000)\n"
            "print(p.pid, E.ChildJob.add(p), flush=True); os._exit(3)") % (ROOT, _os.path.join(ROOT, "tests", "stubs"))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.split()
    time.sleep(0.6)
    import psutil
    chk("a helper program is closed by Windows when Lmonitor ends in any way", out[1:] == ["True"] and not psutil.pid_exists(int(out[0])))
    chk("PowerShell answers in UTF-8", E.powershell("\"ü® سلام\"") == "ü® سلام")
src = {n: (engine_source() if n == "engine.py" else read("lmonitor", *n.split("/"))) for n in ("engine.py", "backend.py", "hardware/partitions.py", "hardware/hardware_layout.py", "qt/bridge.py", "qt/tools.py")}
import re
chk("Windows' own programs are started by their full path", not any(re.search(r'\[\s*"(powershell|cmd\.exe|schtasks|powercfg|esentutl\.exe|control|explorer)"', t) for t in src.values()))

# ---- updates
w = _os.path.join(tmp, "کاربر ü 100% (x)"); _os.makedirs(w)
setup = _os.path.join(w, "Lmonitor_Setup_9.9.9.exe"); exe = _os.path.join(w, "Lmonitor برنامه.exe")
import shutil
shutil.copy(E.sys32("whoami.exe"), setup); shutil.copy(E.sys32("whoami.exe"), exe)       # any small program that ends by itself
sc = U.write_install_script(setup, exe, 999999, "9.9.9", w)
subprocess.run([E.sys32("cmd.exe"), "/d", "/c", sc], creationflags=0x08000000, timeout=60)
res = U.read_install_result(w)
# whoami.exe ends with 1 for setup's switches; 9009 / 3 would mean "not found"
chk("the install script works in a folder with Persian letters and a % sign: the installer really ran", res == (1, "9.9.9"))
inf = {"name": "x.exe", "url": "https://github.com/x", "size": 3, "sha256": None, "mandatory": False}
try: U.download(inf, tmp, opener=lambda *a, **k: 1 / 0); r = False
except U.UpdateError: r = True
chk("an installer without a checksum is never downloaded and run", r)
chk("updates are kept next to the installed program", U.updates_folder(tmp) == _os.path.join(tmp, "updates") and U.updates_folder(None) == U.old_updates_folder())
chk("every download is checked again right before it runs", 'if i.get("sha256"):' in br)

def refuses(f):
    try: f(); return False
    except ValueError: return True
chk("a changed history file cannot write other registry values", refuses(lambda: E.GameSettings.restore({r"HKLM|SOFTWARE\Evil|x": 1}))
    and refuses(lambda: E.StartupManager.restore(r"HKLM|..\..\Evil|x", None)))
chk("battery saver: moving things at 30 a second", "self._weak or self._saver" in br and isinstance(E.WinApi.power_saver(), bool))

# ---- which drawing
K = H.chassis_kind
chk("case type left open + battery + mobile PC = laptop", K([2], True, "AMD Radeon Graphics", True) == "laptop" and K([], True, "", True) == "laptop" and K([1], True, "", True) == "laptop")
chk("a tower with a UPS stays a desktop", K([3], True, "", True) == "desktop" and K([2], True, "", False) == "desktop" and K([2], False, "", True) == "desktop")
chk("one odd value does not hide the others", K(["x", 10]) == "laptop")
# ---- 1.40.1: old laptops whose WMI timed out were drawn as towers (Windows' own answers decide)
chk("WMI silent, battery + lid = laptop", K([], True, "radeon r7 m265 series", None, True) == "laptop")
chk("case says desktop, but battery + lid = laptop", K([3], True, "", None, True) == "laptop")
chk("WMI silent, battery + mobile role = laptop", K([], True, "", True, None) == "laptop")
chk("laptop without its battery (lid + mobile) = laptop", K([2], False, "", True, True) == "laptop")
chk("desktop: no battery, no lid", K([], False, "", False, False) == "desktop" and K([], False, "", None, False) == "desktop")
chk("desktop on a UPS stays a desktop", K([2], True, "", False, False, ups=True) == "desktop" and K([], True, "", True, False, ups=True) == "desktop"
    and K([3], True, "", None, None, ups=True) == "desktop")
chk("all-in-one / mini PC cases are desktops", K([13]) == "desktop" and K([35]) == "desktop")
chk("docking station case says nothing", K([12]) == "unknown" and K([10, 12]) == "laptop")
chk("nothing to go on = unknown (no wrong drawing)", K([], True, "", None, None) == "unknown" and K([], False) == "unknown")
chk("never from the CPU / GPU model alone", K([], False, "NVIDIA GeForce 920M") == "unknown" and K([], False, "RTX 4060 Laptop GPU") == "unknown")
M = H.mobile_of
chk("platform role: mobile / slate / desktop / unknown", M(None, 2) is True and M(None, 8) is True and M(1, None) is False and M(None, 0) is None and M("x", None) is None and M(1, 2) is True)
from types import SimpleNamespace as NS0
inf0 = NS0(disks=[], letter_disk={}, gpu_adapters=[], battery_wmi=None)
lay0 = H.build({"ok": False, "native": {"chassis": [], "role": 2, "lid": True, "ups": False}}, inf0, battery=True)
chk("inventory failed + Windows says mobile with a lid = laptop drawing", lay0["kind"] == "laptop" and lay0["chassis"] is not None and lay0["summary"].startswith("Laptop"))
lay1 = H.build({"ok": False, "native": {}}, inf0, battery=True)
chk("nothing known = no desktop case, no power supply", lay1["kind"] == "unknown" and lay1["chassis"] is None and lay1["psu"] is None and lay1["summary"].startswith("Computer"))
lay2 = H.build({"chassis": [3], "native": {"chassis": [3], "role": 1, "lid": False}}, inf0, battery=False)
chk("a tower stays a tower", lay2["kind"] == "desktop" and lay2["chassis"]["key"])
nat = H.native_signals()
chk("native signals read without WMI", set(nat) == {"chassis", "role", "lid", "ups"} and isinstance(nat["chassis"], list))
ypp = read(*Q, "yourpc", "YourPcPage.qml")
chk("an unknown type shows no drawing", "active: page.known && !page.unsure" in ypp and "page.unsure" in ypp)
brs = read("lmonitor", "qt", "bridge.py")
chk("the page takes the fuller reading after a slow start", 'not v.get("again")' in brs and '"again"' in read("lmonitor", "backend.py"))
from types import SimpleNamespace as NS
L = H.build({"chassis": [10], "ram": [{"Capacity": 2 << 30, "SMBIOSMemoryType": 35, "FormFactor": 0}] * 4, "sys": {"Manufacturer": "Acme", "Model": "Book"}}, NS(disks=[], letter_disk={}, gpu_adapters=[{"name": "Intel(R) Iris(R) Xe Graphics", "pnp": "PCI\\VEN_8086"}], battery_wmi=(50000, 51000)), battery=True)
chk("LPDDR memory is called soldered, not a module", L["ram"]["sticks"][0]["form"] == "soldered" and L["kind"] == "laptop")
chk("battery health is never over 100 %", L["battery"]["health"] == 100)
ls, ds, lc = read(*Q, "yourpc", "LaptopScene.qml"), read(*Q, "yourpc", "DesktopScene.qml"), read(*Q, "yourpc", "details", "LaptopChips.qml")
chk("an estimated laptop shows dashed places, not fans", "visible: sc.fansSure" in ls and "model: sc.fansSure || sc.neutral ? [] : sc.fanList" in ls and 'level !== "estimate" || fansL.length > 0' in ls)
chk("the inside view has as many fans as the layout", "dv.fanN === 1 ? [125] : [-125, 125]" in lc and "dv.fanN >= 3" in lc)
chk("the desktop drawing says its places are not measured", "in their usual places" in ds)
chk("modules of different sizes are not shown as equal", "F.sticks(" in ls and "F.sticks(" in ds and "sticks[0].gb" not in ls + ds)

# ---- Avg, 1% Low and the frame time after a switch, and at 1 FPS (simulated clock)
class Clk:
    t = 5000.0
    time = staticmethod(lambda: Clk.t); perf_counter = monotonic = time
    sleep = staticmethod(lambda s: None)
_time, _fg = E.time, E.WinApi.foreground_pid
front = [1]
E._patch("time", Clk); E.WinApi.foreground_pid = staticmethod(lambda: front[0])
try:
    fm = E.FpsMonitor(); ov = E.OverlayModel.__new__(E.OverlayModel); ov.fps = fm; ov._calm = None
    nxt, ms_of = {}, {}
    def play(secs, **ms):
        """Programs draw (a=1 game, b=2 app; ms a frame), frames arrive 0.1 s late, a reading every 0.1 s."""
        pid = {"a": 1, "b": 2}; out = []; end = Clk.t + secs
        for k, v in ms.items():
            ms_of[k] = v; nxt[k] = max(nxt.get(k) or 0, Clk.t + v / 1000.0) if v else None
        read = Clk.t
        while Clk.t < end:
            Clk.t += 0.005
            for k, v in ms_of.items():
                while v and nxt[k] <= Clk.t - 0.1:
                    fm._frame(pid[k], k + ".exe", v, Clk.t, nxt[k], "c", None); nxt[k] += v / 1000.0
            if Clk.t >= read + 0.1:
                read = Clk.t; it, g = ov.frames(True, 2.0); out.append((it, g, fm._target))
        return out
    def num(it, k): return float("".join(c for c in it[k][0].replace("1%Low", "").replace("Avg", "") if c in "0123456789.") or -1)
    play(6, a=10.0, b=None)
    front[0] = 2; ms_of["b"] = 1385.0; nxt["b"] = Clk.t + 0.3
    o = play(8, a=33.3)
    chk("an app that is hardly ever drawn does not take the overlay from the game", all(x[2] == 1 for x in o) and 29 < num(o[-1][0], "fps") < 31)
    o = play(3, b=8.0)
    chk("a switch does not wipe the line: the frames before it stay", o[-1][2] == 2 and all(sum(x[1]) > 1900 for x in o))
    ms_of["b"] = None
    front[0] = 1
    o = play(2, a=10.0)
    chk("... and back", all(sum(x[1]) > 1900 for x in o) and o[-1][2] == 1)
    chk("back in the game: Avg and 1%% low are right within a second (%.0f, %.0f)" % (num(o[10][0], "avg"), num(o[10][0], "low")), num(o[10][0], "avg") > 95 and num(o[10][0], "low") > 95)
    play(3, a=None); ms_of["a"] = None
    fm._frame(1, "a.exe", 30000.0, Clk.t, Clk.t - 0.1, "c", None)
    o = play(2, a=10.0)
    chk("a pause of 30 s is not a frame time", num(o[-1][0], "avg") > 95 and num(o[-1][0], "low") > 95 and num(o[-1][0], "ft") == 10.0)
    o = play(8, a=12.0)
    chk("Avg follows a change within 3.5 s", abs(num(o[34][0], "avg") - 1000 / 12) < 1.5)
    chk("the frame time fits the FPS", abs(num(o[-1][0], "ft") - 12.0) < 0.15)
    o = play(5, a=40.0); o = play(4, a=41.2)
    chk("the frame time moves when the FPS changes by less than 1", abs(num(o[-1][0], "ft") - 41.2) < 0.15)
    o = play(12, a=900.0)[50:]
    chk("at 1 FPS: always a line and a number, no guessed 1% Low", all(x[1] and len(x[1]) > 1 and num(x[0], "fps") >= 1 and "--" in x[0]["low"][0] for x in o))
    d = [x[0]["__graph_ms"] for x in o]
    chk("at 1 FPS: the line moves on evenly (no jumps back)", all(80 < b - a < 130 for a, b in zip(d, d[1:])))
finally:
    E.time, E.WinApi.foreground_pid = _time, _fg
fgq = read(*Q, "components", "FrameGraph.qml")
chk("the frame-time line goes on to the right edge", "c.moveTo(width, yOf(Math.max(v[n - 1], fg.gap * 1000 - 250)))" in fgq)
nt = read("docs", "licenses", "NOTICES.txt")
chk("every license text the notices name is there", all(_os.path.isfile(_os.path.join(ROOT, "docs", "licenses", n)) for n in ("LGPL-3.0.txt", "GPL-3.0.txt", "GPL-2.0.txt", "MPL-2.0.txt", "Apache-2.0.txt") if n in nt) and "LGPL-3.0.txt" in nt)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
