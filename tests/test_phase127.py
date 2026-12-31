"""1.45.0: the window beside LmonitorCore: sessions the core recorded come out as if the app had recorded them itself; the window
leaves the always-on jobs to the core. (native/core/check.py tests the C++ side.)"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests", "stubs")]
import lmonitor.engine as E
from lmonitor.engine import CoreRecorder, CoreSessions, SessionStore

T0 = 1798480000.0


def session(n=200, menu=(), live=False, start=T0, game="Game.exe", fps=60, note=None):
    """What the core writes: n readings; in `menu` the game stands in a pause menu (half the FPS, the card nearly idle)."""
    keys = E.SessionRecorder.KEYS
    c = {k: [None] * n for k in keys}
    hist, fh, count, ms = [0] * 4001, [], 0, 0.0
    for i in range(n):
        f = 30 if i in menu else fps
        for k, v in dict(t=start + 2 * i, fps=float(f), c_use=30, c_temp=60, c_clk=3000, c_pow=30, g_use=15 if i in menu else 80, g_temp=65, g_clk=2200, g_pow=90, vram=5.0, vram_total=8.0,
                         ram=50, avail=8.0, g_plim=False, g_therm=False, core=50, fg=True, ac=True, io=1.0, ft_med=1000.0 / f, hitch=0, frames=2 * f, sync=0.0, bg="", jit=0.05, g_hot=75).items():
            c[k][i] = v
        b = int(1000.0 / f * 4)
        hist[b] += 2 * f
        fh.append([b, 2 * f])
        count, ms = count + 2 * f, ms + 2000.0
    c["fh"] = fh
    s = {"game": game, "start": start, "end": start + 2 * n, "duration": 2.0 * n, "samples": n, "raw": 1, "shift": 0.0, "live": live, "cpu_name": "12th Gen Intel(R) Core(TM) i7-12700H",
         "gpu_name": "nvidia geforce rtx 4070 laptop gpu", "avg_fps": 1000 * count / ms, "low1": 1.0, "low01": None, "frames": count, "total_ms": ms, "scans": 3, "apps": {"x.exe": [30.0, 5 << 20, 0.0]},
         "marks": [12.0], "gaps": [], "hz": 144, "overlay": True, "mode": "balanced", "plan": "Turbo", "windows": "26100.1", "driver": "617.42", "exe": "", "modes": {"Hardware Composed: Independent Flip": 9, "Composed: Flip": 1},
         "hist": [x for i, v in enumerate(hist) if v for x in (i, v)]}
    if note:
        s["note"] = note
    return s, c


class Core(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.store = SessionStore(os.path.join(self.dir, "s.db"))

    def put(self, s, c):
        return self.store.save(s, c)

    def test_taken_over(self):
        self.put(*session(menu=range(80, 110), note="low shadows"))
        self.assertEqual(CoreSessions.adopt(self.store), 1)
        x = self.store.list()[0]
        s = x["summary"]
        self.assertNotIn("raw", s)
        self.assertEqual((s["note"], s["marks"], s["driver"], s["plan"], s["mode"], s["live"]), ("low shadows", [12.0], "617.42", "Turbo", "balanced", False))
        self.assertEqual(s["cpu_name"], "12th gen intel core i7-12700h")      # one name for one processor in every session
        self.assertTrue(s["findings"] and s["smart"])
        self.assertEqual(s["present_modes"], {"Hardware Composed: Independent Flip": 0.9, "Composed: Flip": 0.1})
        self.assertAlmostEqual(s["avg_fps"], 60, delta=0.5)                    # the pause menu is not played time
        self.assertEqual(sum(p["secs"] for p in s["smart"]["pauses"]), 60)
        c = self.store.samples(x["id"])
        self.assertEqual((set(c), len(c["t"])), (set(E.SessionRecorder.KEYS), 200))
        self.assertEqual(CoreSessions.adopt(self.store), 0)                    # once

    def test_running_session_is_shown_and_left_alone(self):
        self.put(*session(live=True))
        self.assertEqual(CoreSessions.adopt(self.store), 0)
        x = self.store.every()[0]["summary"]
        self.assertTrue(x["live"] and x["findings"])
        self.assertIn('"raw"', self.store._con().execute("SELECT summary FROM sessions").fetchone()[0])      # the core writes it again
        r = CoreRecorder(None, None, None, self.store)
        r.step(0)
        self.assertTrue(r.status()[1])
        self.assertIn("Game.exe", r.status()[0])
        self.assertEqual(r.version, 1)
        r.step(0)
        self.assertEqual(r.version, 1)

    def test_only_a_menu_is_no_session(self):
        s, c = session(n=60)
        c["fg"] = [False] * 60
        self.put(s, c)
        CoreSessions.adopt(self.store)
        self.assertEqual(self.store.every(), [])

    def test_closed_and_opened_again(self):
        s, c = session()
        s["gaps"], s["shift"], s["end"] = [{"at": 100.0, "secs": 40, "who": "game"}], 40.0, s["end"] + 40
        self.put(s, c)
        CoreSessions.adopt(self.store)
        x = self.store.list()[0]["summary"]
        self.assertEqual((x["gaps"], round(x["duration"])), (s["gaps"], 400))

    def test_other_sessions_are_not_touched(self):
        self.store.save({"game": "a.exe", "start": T0 - 9999, "duration": 60, "live": False, "note": '"raw": 1'}, {"t": [1]})
        CoreSessions.adopt(self.store)
        self.assertEqual(self.store.every()[0]["summary"]["note"], '"raw": 1')

    def job(self, code):
        """Runs code with the rare jobs of the core on a settings folder of its own."""
        os.makedirs(os.path.join(self.dir, "Lmonitor"), exist_ok=True)
        r = subprocess.run([sys.executable, "-c", "import json, os, time\nfrom lmonitor import jobs, updater\nfrom lmonitor.engine import AppInfo, Paths, Settings\n" + code], cwd=ROOT, capture_output=True, text=True,
                           env=dict(os.environ, APPDATA=self.dir, PYTHONPATH=os.pathsep.join([ROOT, os.path.join(ROOT, "tests", "stubs")])))
        self.assertIn("fine", r.stdout, r.stderr[-1500:])

    def test_a_new_version_is_told_and_a_mandatory_one_kept(self):
        self.job("""
doc = {"payload": "x", "signature": "y"}
assert jobs.update(lambda v: None) == ""
assert jobs.update(lambda v: {"version": "9.1", "mandatory": False}) == "9.1" and Settings().data["mandatory_manifest"] is None
assert jobs.update(lambda v: {"version": "9.2", "mandatory": True, "manifest": doc}) == "9.2" and Settings().data["mandatory_manifest"] == doc
def gone(v): raise OSError("no internet")
try: jobs.update(gone)
except OSError: pass
assert Settings().data["mandatory_manifest"] == doc          # no connection: what was known stays
updater.verify_manifest = lambda d, key=None: {"version": "9.2", "mandatory": True}
assert jobs.update(lambda v: {"version": "9.2"}) == "9.2" and Settings().data["mandatory_manifest"] == doc      # its signed file could not be read this time
assert jobs.update(lambda v: {"version": "9.3", "mandatory": False, "manifest": doc}) == "9.3" and Settings().data["mandatory_manifest"] is None
assert jobs.update(lambda v: None) == ""
print("fine")""")

    def test_reminder_and_daily_check(self):
        self.job("""
now = 2e9
assert not jobs.cooling(now, [])                                # off by default
jobs.keep(cool_remind=True)
assert not jobs.cooling(now, [{"when": now - 5}])
assert jobs.cooling(now, [{"when": now - 100 * 86400}]) and Settings().data["cool_reminded"] == int(now)
assert not jobs.cooling(now + 60, [])
class R:
    when, running, n = None, False, 0
    def start(self): self.n += 1
r = R()
assert jobs.scan(now, r) and r.n == 1 and Settings().data["scan_ver"] == AppInfo.VERSION
r.when = now
assert not jobs.scan(now + 3600, r) and jobs.scan(now + 90000, r) and r.n == 2
jobs.keep(scan_ver="1.0")
assert jobs.scan(now + 60, r)                                   # once after an update
print("fine")""")

    def test_a_job_does_not_load_the_window(self):
        self.job("""
import sys
assert not [m for m in sys.modules if m.startswith("PySide6")]
print("fine")""")

    def test_the_window_stands_still_behind_a_game(self):
        code = ("import sys; sys.argv += ['--window']\n"
                "from types import SimpleNamespace as NS\nfrom lmonitor.qt.bridge import Bridge\nfrom lmonitor.engine import BackgroundReader\n"
                "class F: pass\nf = F(); f._aside = lambda: Bridge._aside(f)\n"
                "f.dark = f.resting = False; f._covered = True; f._b = NS(cooling_test=NS(state='idle'), watch=NS(want=None), in_game=lambda: True)\n"
                "assert Bridge._at_rest(f) and BackgroundReader.resting\n"
                "f._b.watch.want = {}; assert not Bridge._at_rest(f); f._b.watch.want = None\n"          # a program is watched: that is recorded here
                "f._b.cooling_test.state = 'running'; assert not Bridge._at_rest(f); f._b.cooling_test.state = 'idle'\n"
                "f._covered = False; assert not Bridge._at_rest(f) and not BackgroundReader.resting\nprint('fine')")
        for args, word in (([], "fine"),):
            r = subprocess.run([sys.executable, "-c", code] + args, cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen", APPDATA=self.dir))
            self.assertIn(word, r.stdout, r.stderr[-1500:])

    def test_the_launcher(self):
        from lmonitor import launcher as L
        from lmonitor.engine import AppInfo
        calls = []

        class P:
            code = 0

            def __init__(self, cmd, **k):
                calls.append(cmd)

            def wait(self, t):
                if self.code is None:
                    raise subprocess.TimeoutExpired("x", t)
                return self.code
        go = lambda *a: L.hand_over(list(a), path=r"C:\x\LmonitorCore.exe", folder=self.dir, start=P, wait=0)
        old, L.prepare = L.prepare, lambda folder: None
        try:
            self.assertFalse(L.hand_over([]))                          # from the source: no core beside it
            for code, ok in ((None, True), (0, True), (3221225781, False)):      # it runs / one was running / it does not start here
                P.code = code
                self.assertEqual(go(), ok)
            P.code = None
            self.assertTrue(go("--startup"))
            self.assertEqual(calls[-1][1:], ["--startup"])
            n = len(calls)
            self.assertFalse(go("--window") or go("--one"))
            now = time.time()
            with open(os.path.join(self.dir, "core_crashes.txt"), "w") as f:
                f.write("%d %s\n%d 1.0.0\n%d %s\n" % (now - 90000, AppInfo.VERSION, now - 5, now - 50, AppInfo.VERSION))
            self.assertTrue(go())                                      # one of today and of this version
            with open(os.path.join(self.dir, "core_crashes.txt"), "a") as f:
                f.write("%d %s\n" % (now - 9, AppInfo.VERSION))
            self.assertFalse(go())
            self.assertEqual(len(calls), n + 1)
        finally:
            L.prepare = old

    def test_older_settings_are_ready_before_the_core_reads_them(self):
        self.job("""
from lmonitor import launcher
os.makedirs(Paths.CFG_DIR, exist_ok=True)
json.dump({"ov_preset": "full", "graph_off": [], "hotkey_secs": 3}, open(Paths.CFG_FILE, "w"))
assert launcher.prepare(Paths.CFG_DIR)
d = json.load(open(Paths.CFG_FILE))
assert d["ov_preset"] == "custom" and "hotkey_secs" not in d and d["overlay_key"] == "F9"
old = json.load(open(os.path.join(Paths.CFG_DIR, "before_1.45", "settings.json")))
assert old["ov_preset"] == "full"                               # what was there before stays beside it
assert not launcher.prepare(Paths.CFG_DIR)
os.remove(Paths.CFG_FILE)
assert launcher.prepare(Paths.CFG_DIR) and os.path.exists(Paths.CFG_FILE)                 # a new install
print("fine")""")

    def test_a_dragged_overlay(self):
        from lmonitor import core
        p = os.path.join(self.dir, "core_place.json")
        self.assertEqual(core.dropped(p), {})
        with open(p, "w") as f:
            json.dump({"hud_x": 5, "hud_y": True, "hud_pos": "custom", "ov_side": "left", "on": True, "language": "xx"}, f)
        self.assertEqual(core.dropped(p), {"hud_x": 5, "hud_pos": "custom", "ov_side": "left"})      # only a place, only of the right kind
        with open(p, "w") as f:
            f.write("[1]")
        self.assertEqual(core.dropped(p), {})

    def test_a_window_made_small_comes_back_where_it_was(self):
        from lmonitor import core
        p, was = os.path.join(self.dir, "core_back.json"), core.BACK
        try:
            core.BACK = True
            self.assertEqual(core.kept_place(p), {})
            self.assertTrue(core.keep_place(p, {"page": "Settings", "y": 418.0, "keep": None, "hist": [], "window": [1, 5, 6, 1300, 800]}))
            self.assertEqual(core.kept_place(p)["y"], 418.0)
            self.assertFalse(os.path.exists(p))                        # only once: a later start begins on Home
            for bad in ("[1]", "{", ""):
                with open(p, "w") as f:
                    f.write(bad)
                self.assertEqual(core.kept_place(p), {})
            core.keep_place(p, {"page": "Settings"})
            core.BACK = False                                          # opened by the icon: not a return
            self.assertEqual(core.kept_place(p), {})
        finally:
            core.BACK = was

    def test_a_window_made_small_ends(self):
        # it has to end: hidden or minimized, it keeps the graphics card and NVIDIA's driver holds the next game at a low clock
        with open(os.path.join(ROOT, "lmonitor", "qt", "app.py"), encoding="utf-8") as f:
            s = f.read()
        rest = s[s.index("    def rest():"):s.index("    small.timeout.connect(rest)")]
        for part in ("busy()", "core.alive()", 'core.tell("Small")', "win.hide()"):
            self.assertIn(part, rest)
        self.assertIn("win.visibilityChanged.connect(sized)", s)
        self.assertIn("win.frameSwapped.disconnect(drew)", s)      # else the window that came back would draw without an end
        with open(os.path.join(ROOT, "native", "core", "core.cpp"), encoding="utf-8") as f:
            c = f.read()
        self.assertTrue('named(L"Small")' in c and 'L" --back"' in c)

    def test_a_closed_window_ends_at_once(self):
        # waiting for the threads, the sensor library and Qt kept the window's name taken: a click could not open it again for seconds
        def read(*p):
            with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
                return f.read()
        s = read("lmonitor", "qt", "app.py")
        end = s[s.index("    def end():"):s.index("    def closed(_v=None):")]
        self.assertTrue("bridge.leave" in end and "TerminateProcess(" in end)
        b = read("lmonitor", "qt", "bridge.py")
        leave = b[b.index("    def leave(self):"):b.index("    def stop(self):")]
        self.assertIn("save_settings()", leave)                # what the person has comes first
        self.assertNotIn(".join(", leave)
        done = []

        class Part:
            def __init__(self, name, bad=False):
                self.name, self.bad = name, bad

            def stop(self):
                done.append(self.name)
                if self.bad:
                    raise OSError("test")
        from lmonitor.backend import Backend
        x = Backend.__new__(Backend)
        x.watch, x.sessions, x.net_meter, x.fps = Part("watch"), Part("sessions", True), Part("net"), Part("fps")
        was, error = E.BackgroundReader.stopped, E.Logger.error
        E.Logger.error = lambda *a, **k: None
        try:
            x.leave()
        finally:
            E.BackgroundReader.stopped, E.Logger.error = was, error
        self.assertEqual(done, ["watch", "sessions", "net", "fps"])      # one that fails does not keep the others (PresentMon would stay)

    def test_the_sensor_library_does_not_wait_behind_a_game(self):
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentThread.restype, k.GetThreadPriority.argtypes = wintypes.HANDLE, [wintypes.HANDLE]
        now = lambda: k.GetThreadPriority(k.GetCurrentThread())
        was = now()
        with self.assertRaises(ValueError):
            with E.WinApi.first():
                self.assertEqual(now(), 15)
                raise ValueError
        self.assertEqual(now(), was)                           # also after a reading that failed

    def test_home_rests_beside_a_running_game(self):
        with open(os.path.join(ROOT, "lmonitor", "qt", "qml", "Main.qml"), encoding="utf-8") as f:
            main = f.read()
        self.assertIn('property: "away"; value: win.away || win.beside && win.page === 0 && !(win.active && win.settled)', main)
        self.assertIn("Clock.dash.now.recording === true : backPage >= 0", main)      # opened again: at rest until the first numbers say

    def test_the_window_opens_lighter(self):
        read = lambda *p: open(os.path.join(ROOT, "lmonitor", "qt", *p), encoding="utf-8").read()
        from lmonitor.qt import gpu_pick
        real = [a[0] for a in gpu_pick.adapters() if not a[4]]
        if real:
            self.assertTrue(gpu_pick.ready(real[0]))
        self.assertFalse(gpu_pick.ready(99))                    # no such card
        main = read("qml", "Main.qml")
        self.assertIn("sourceComponent: ErrorReport {}", main)  # the two rare boxes are made when they are needed
        self.assertIn("sourceComponent: MandatoryUpdate {", main)
        from lmonitor.qt.tools import Tools
        from lmonitor import core
        done, later = [], []

        class B:
            sessions = type("S", (), {"live": ("Game.exe", 1, 0, 2)})()

            def smart_warm(self):
                done.append(1)
        import lmonitor.qt.tools as T
        was, timer = core.WINDOW, T.QTimer
        t = type("X", (), {"paused": False, "_b": B(), "_fill": lambda s: None, "_warm": Tools._warm})()
        core.WINDOW, T.QTimer = True, type("Q", (), {"singleShot": staticmethod(lambda ms, *a: later.append(ms))})
        try:
            t._warm()
            self.assertEqual((done, later), ([], [5000]))       # a game runs beside the window: later
            t._b.sessions.live = None
            t._warm()
            self.assertEqual(done, [1])
        finally:
            core.WINDOW, T.QTimer = was, timer

    def test_no_look_sends_anything_between_its_numbers(self):
        core = open(os.path.join(ROOT, "native", "core", "core.cpp"), encoding="utf-8").read()
        self.assertIn("lines = game && always &&", core)                # a picture with the display's beat only when a test asks for it (dwm.exe: 19 % of a core beside a game)
        self.assertIn("bool slides = !beside || sample || always;", core)
        self.assertIn("bool beside = game || (follow && f == follow);", core)      # also while it loads
        self.assertEqual(core.count("if (!slides) over["), 2)                      # the bar / dashboard and the graphs
        self.assertIn("always = false;", core)

    def test_no_nvidia_card_is_no_error(self):
        # every AMD / Intel PC was offered an error report at its first start (found with made-up PCs, 2026-12-29)
        import lmonitor.engine.readers as R

        class NVMLError_LibraryNotFound(Exception):
            pass

        def none():
            raise NVMLError_LibraryNotFound("NVML Shared Library Not Found")
        said, notes = [], []
        was = R.pynvml, R.Logger
        R.pynvml = type("N", (), {"nvmlInit": staticmethod(none)})
        R.Logger = type("L", (), {"error": staticmethod(lambda *a, **k: said.append(a)), "note": staticmethod(lambda *a: notes.append(a))})
        try:
            self.assertFalse(R.GpuReader(None).available)
        finally:
            R.pynvml, R.Logger = was
        self.assertEqual((said, len(notes)), ([], 1))

    def test_the_first_page_comes_in_steps(self):
        read = lambda *p: open(os.path.join(ROOT, "lmonitor", "qt", *p), encoding="utf-8").read()
        main, app = read("qml", "Main.qml"), read("app.py")
        self.assertIn("once.asynchronous = !begun && win.backPage >= 0 && !win.introOn; begun = true", main)     # only the first page of a window that comes back
        self.assertIn("function came() {\n            once.asynchronous = false", main)
        self.assertIn("!stay.active && !win.beside && content.status === Loader.Ready", main)    # Sessions is not built ahead beside a game
        self.assertIn('if bridge.hud_hosts or not engine.rootObjects()[0].property("onOverlay"):', app)      # the core draws the overlays: only the Overlay page asks for them
        from lmonitor.qt import app as A
        steps, visible, building = [], [False], [True]

        class T:
            def __init__(self, parent=None):
                self.timeout, self.on = self, False

            def setInterval(self, ms):
                pass

            def connect(self, f):
                self.f = f

            def start(self):
                self.on = True

            def stop(self):
                self.on = False
        W = type("W", (), {"property": lambda s, n: building[0], "isVisible": lambda s: visible[0]})()
        C = type("C", (), {"incubateFor": lambda s, ms: steps.append(ms)})()
        E = type("E", (), {"rootObjects": lambda s: [W], "incubationController": lambda s: C})()
        was, A.QTimer = A.QTimer, T
        try:
            holder = type("App", (), {})()
            A.piecewise(holder, E)
            t = holder._pieces
            t.f()
            self.assertEqual((steps, t.on), ([], True))         # not shown yet
            visible[0] = True
            t.f()
            self.assertEqual((steps, t.on), ([10], True))
            building[0] = False
            t.f()
            self.assertEqual((steps, t.on), ([10], False))      # the page is there: it ends
        finally:
            A.QTimer = was

    def test_the_window_takes_the_processor_from_the_core(self):
        """Opening the sensor library cost the opening window 0.7 s of processor time: the core's readings come first, the library later or when a page needs it."""
        code = ("import sys, time, ctypes, threading; sys.argv += ['--window']\n"
                "from ctypes import wintypes\nfrom lmonitor import core\nimport lmonitor.engine as E\nfrom lmonitor.engine import winapi as W\n"
                "core._name = lambda w: 'Local\\\\LmonitorTest127' + w\nassert core.processor() is None\n"
                "k = ctypes.WinDLL('kernel32'); k.CreateFileMappingW.restype = wintypes.HANDLE; k.CreateFileMappingW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR]\n"
                "k.MapViewOfFile.restype = ctypes.c_void_p; k.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]\n"
                "v = (ctypes.c_double * 4).from_address(k.MapViewOfFile(k.CreateFileMappingW(wintypes.HANDLE(-1), None, 4, 0, 32, core._name('Read')), 2, 0, 0, 32))\n"
                "v[1], v[2], v[3], v[0] = 71.0, float('nan'), 3500.0, time.time()\n"
                "assert core.processor() == (71.0, None, 3500.0), core.processor()\n"
                "opened = []; W.LibreHardwareHost._open = lambda s: opened.append(time.time())\n"
                "h = W.LibreHardwareHost(); r = E.CpuReader(h).read(True, True, True); assert r[:3] == (71.0, None, 3500.0), r\n"
                "h.enable_extras(soon=False); time.sleep(.3); assert not opened and h.loading\n"
                "h.enable_extras(); time.sleep(.8); assert opened and not h.loading\n"
                "opened.clear(); W.LibreHardwareHost.LATER = .2; W.LibreHardwareHost.spare = staticmethod(lambda: True); h = W.LibreHardwareHost(); time.sleep(1.2); assert not opened\n"        # nothing on Home needs it
                "v[1] = float('nan'); time.sleep(.8); assert opened\n"                                  # no temperature from the core: the library may know why
                "v[0] = time.time() - 30; assert core.processor() is None\nprint('fine')")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, APPDATA=self.dir, LMONITOR_DEV_CTL="x", PYTHONPATH=os.pathsep.join([ROOT, os.path.join(ROOT, "tests", "stubs")])))
        self.assertIn("fine", r.stdout, r.stderr[-1500:])

    def test_the_battery_from_windows(self):
        from lmonitor.hardware import battery_native as B
        i = B._Info(caps=0x80000000, designed=90005, full=65834); st = B._Status(state=1, capacity=52668, voltage=15951, rate=-12500)
        d = {x[3]: x[4] for x in B.words("B", i, st)}
        self.assertEqual((d["Designed Capacity"], d["Fully-Charged Capacity"], d["Remaining Capacity"], d["Voltage"], d["Discharge Rate"], round(d["Degradation Level"], 2)), (90005, 65834, 52668, 15.951, 12.5, 26.86))
        none = B._Status(state=1, capacity=B.UNKNOWN, voltage=B.UNKNOWN, rate=B.UNKNOWN_RATE)
        self.assertEqual(B.words("B", B._Info(caps=0, designed=B.UNKNOWN, full=0), none), [])        # what it does not know is left out, never 0
        self.assertEqual([x[3] for x in B.words("B", B._Info(caps=B.RELATIVE, designed=100, full=90), st)], ["Degradation Level", "Voltage"])
        self.assertIsInstance(B.rows(), list)

    def test_an_nvidia_card_is_left_out_of_the_library(self):
        """23 MB for readings NVIDIA's own driver gives; the library reads the card only when the driver leaves something out."""
        import lmonitor.engine as E
        class Host:
            gpu_wanted, gpu_known, needed, gpu_hw, loading, added = True, threading.Event(), threading.Event(), None, False, 0

            def add_gpu(self):
                self.added += 1; self.gpu_wanted = True
        h = Host(); g = E.GpuReader(h)
        self.assertTrue(h.gpu_known.is_set())
        self.assertEqual(h.gpu_wanted, not g.available)
        g.available, h.gpu_wanted = True, False
        g._bg = type("B", (), {"runs": 9, "poke": lambda s, *a: None, "stale": lambda s: False})(); g._reader = lambda: g._bg
        want = dict.fromkeys(("g_use", "g_temp", "g_pow", "g_clk", "g_mem"), True)
        g._cache = (5, 40, 20.0, 900, (1, 8), 0)
        for _ in range(9): g.read(want)
        self.assertEqual(h.added, 0)
        g._cache = (5, 40, None, 900, (1, 8), 0)
        for _ in range(9): g.read(want)
        self.assertEqual(h.added, 1)

    def test_what_windows_says_is_kept(self):
        """Every opened window asked PowerShell twice for facts that do not change."""
        import lmonitor.engine as E
        from lmonitor.engine import appinfo as AI
        asked = []
        old = AI.Paths.CFG_DIR
        AI.Paths.CFG_DIR = self.dir

        class S(E.SystemInfo):
            @staticmethod
            def _powershell(script, timeout=12, strict=False):
                asked.append("PhysicalDisk" in script)
                return json.dumps([{"DeviceId": "0", "FriendlyName": "D", "Health": "Healthy", "State": "OK", "Media": "SSD", "Bus": "NVMe"}] if asked[-1] else
                                  {"video": [{"Name": "Card", "DriverVersion": "1", "PNPDeviceID": "P"}], "bdes": [90], "bful": [80]})

        def one(disk="D"):
            i = S(None, type("G", (), {"available": False})())
            i.disks = [{"id": "0", "name": disk, "size": 5}]
            o = i._kept("inventory", i.KEEP)
            if not o:
                o = json.loads(i._powershell("x")); i._keep("inventory", o)
            i._apply_wmi(o); i._physical_disks()
            return i
        try:
            a, b = one(), one()
            self.assertEqual(asked, [False, True])                                   # the second start asked nothing
            self.assertEqual((b.gpu_drivers, b.battery_wmi, b.disks[0]["health"]), (a.gpu_drivers, (90.0, 80.0), "Healthy"))
            one("another drive")
            self.assertEqual(asked, [False, True] * 2)
            p = os.path.join(self.dir, S.KEPT_FILE)
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            d["health"]["t"] -= 3700
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f)
            one("another drive")
            self.assertEqual(asked, [False, True] * 2 + [True])                      # the health is an hour old at most
            open(p, "w").write("broken"); one()
            self.assertEqual(len(asked), 7)
        finally:
            AI.Paths.CFG_DIR = old

    def test_the_jobs_of_the_core(self):
        code = ("import sys; sys.argv += ['--window', '--page', 'PC check']\n"
                "from lmonitor import core; from lmonitor.backend import Backend; from lmonitor.engine import CoreRecorder, WinApi\n"
                "b = Backend(); assert isinstance(b.sessions, CoreRecorder) and core.start_page() == 'PC check'\n"
                "assert [a['key'] for a in b.alerts.recent] == ['cpu_hot', 'ram_full'], b.alerts.recent\n"
                "assert WinApi._instance() == 'Local\\\\LmonitorWindow'\nprint('fine')")
        os.makedirs(os.path.join(self.dir, "Lmonitor"))
        with open(os.path.join(self.dir, "Lmonitor", "core_alerts.json"), "w") as f:
            json.dump([["cpu_hot", time.time()], ["ram_full", time.time() - 60], ["unknown", 1]], f)
        env = {k: v for k, v in os.environ.items() if k != "LMONITOR_DEV_CTL"}
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, env=dict(env, APPDATA=self.dir, PYTHONPATH=os.pathsep.join([ROOT, os.path.join(ROOT, "tests", "stubs")])))
        self.assertIn("fine", r.stdout, r.stderr[-1500:])


if __name__ == "__main__":
    unittest.main()
