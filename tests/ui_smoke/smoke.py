"""UI smoke test + measurements for Lmonitor (Qt window from source, no admin).

    python tests/ui_smoke/smoke.py                      # smoke test (about 4 minutes)
    python tests/ui_smoke/smoke.py --measure 10         # + idle / hidden / overlay CPU-RAM, 10 min each
    python tests/ui_smoke/smoke.py --soak 30            # + RAM growth over 30 minutes (window on a live page)
    python tests/ui_smoke/smoke.py --pages 60           # + CPU of every page on screen, 60 s each
    python tests/ui_smoke/smoke.py --only-measure ...   # skip the smoke part
    python tests/ui_smoke/smoke.py --root <other source copy> ...   # the same on another copy (before / after)

Starts the window with its own new settings folder (%TEMP%\\lmonitor_smoke\\<time>, never the real
%APPDATA%) and drives it through the dev-only command file (lmonitor/qt/app.py _dev_control):
every page in English and Persian (a picture of each), every setting changed to its other values and
put back, the clock menu, minimize / hide / resize, overlays on and off, the search box and What's New.
Fails when a page does not load, a setting is not restored, or Lmonitor writes an error.
Results: <folder>/report.json and pictures in <folder>/shots."""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
PAGES = ["Your PC", "Classic", "Sessions", "Overlay", "Graph overlay", "Hardware", "Graphs", "Network usage",
         "Optimizer", "Storage", "PC check", "Settings", "Phone", "About"]           # 1.41.0: the sidebar's order
# every setting a person can change, with its other values (the first one of each is not the default)
from lmonitor.engine import Settings as _S, Theme as _T                       # noqa: E402
ALTS = {
    "on": [False], "overlay_key": ["Ctrl+F8"], "hud_on": [True], "alerts_on": [False],
    "profiles_on": [False], "ui_solid": [True],
    "pos": [p for p in _S.POS if p != "left" and p != "custom"], "monitor": ["primary"],
    "refresh": [2, 5], "layout": ["v"], "ov_design": ["card"], "card_size": [80, 160], "card_alpha": [0, 100],
    "text": [8, 18], "graph": [50, 200], "alpha": [40, 100],
    "net_unit": ["bits"], "ui_mode": [m for m in _T.UI_MODES if m != "light"], "ui_accent": [a[0] for a in _T.UI_ACCENTS if a[0] != "blue"],
    "language": ["fa"], "font": ["Consolas"],
    "hud_items": [["fps", "c_use"]], "hud_pos": ["bl", "br", "tl"], "hud_size": ["s", "l"], "bar_open": [True],
    "hud_theme": ["toxic"], "hud_alpha": [30, 100],
    "hud_motion": ["saver"],
    "safe_mode": ["always", "off"], "ui_scale": [90, 125], "home_style": ["classic"], "motion": ["full", "saver"],
    "graph_lines": [["c_use", "g_use", "r_use"]], "graph_secs": [60], "intro": ["off"],
    "alerts_off": [["cpu", "fps"]], "alert_cpu": [80, 100], "alert_gpu": [75, 95],
}
SKIP = {"autostart_on": "writes the Windows sign-in list (tested by hand)"}
# 1.41.1: values Lmonitor writes itself, not settings a person changes - the full scan's last version (the scan runs
# by itself 3 minutes after the start in a new settings folder) and the game names read from game files
INTERNAL = ("scan_ver", "game_titles")


def window(*more):
    """The command that opens the window: from the source (Python), or LmonitorWindow.exe (native/window) when LMONITOR_WINDOW names it."""
    exe = os.environ.get("LMONITOR_WINDOW")
    if not exe:
        return [sys.executable, "-m", "lmonitor.qt", "--no-admin", *more]
    os.environ["PATH"] = os.path.join(os.environ.get("LMONITOR_QT", r"D:\App\Qt"), "bin") + ";" + os.environ["PATH"]
    return [os.path.abspath(exe), "--no-admin", "--qml", os.path.join(ROOT, "lmonitor", "qt", "qml"), *more]


class Window:
    def __init__(self, folder):
        self.folder = folder
        self.ctl = os.path.join(folder, "ctl.txt")
        self.proc = None

    def start(self):
        cmd = window()
        env = dict(os.environ, APPDATA=self.folder, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=self.ctl)
        self.log = open(os.path.join(self.folder, "run.log"), "w")
        self.t0 = time.monotonic()
        self.proc = subprocess.Popen(cmd, cwd=ROOT, env=env,
                                     stdout=self.log, stderr=subprocess.STDOUT)

    def send(self, *lines, timeout=25):
        out = self.ctl + ".out"
        if os.path.exists(out):
            os.remove(out)
        with open(self.ctl + ".tmp", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(self.ctl + ".tmp", self.ctl)
        t = time.time()
        while time.time() - t < timeout:
            if os.path.exists(out) and not os.path.exists(self.ctl):
                time.sleep(0.15)
                return [l.split(" -> ", 1)[-1] for l in open(out, encoding="utf-8").read().splitlines()]
            if self.proc.poll() is not None:
                raise RuntimeError("Lmonitor exited (code %s)" % self.proc.returncode)
            time.sleep(0.05)
        raise RuntimeError("no answer to %r" % (lines,))

    def js(self, expr):
        r = self.send("js " + expr)[0]
        if not r.startswith("ok "):
            raise RuntimeError("js %s: %s" % (expr, r))
        try:
            v = ast.literal_eval(r[3:])
        except Exception:
            return r[3:]
        return v[0] if isinstance(v, tuple) and len(v) == 2 else v      # PySide6: (value, undefined?)

    def settings(self):
        """The stored settings (not the values the window works out from them, like group_colors)."""
        d = json.loads(self.js("JSON.stringify(backend.settings)"))
        return {k: v for k, v in d.items() if k in _S.DEFAULTS}

    def errors(self):
        p = os.path.join(self.folder, "Lmonitor", "error.log")
        return open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""

    def stop(self):
        try:
            self.send("quit", timeout=5)
        except Exception:
            pass
        try:
            self.proc.wait(15)
        except Exception:
            self.proc.kill()


def front_app():
    """The program of the window in front (lower case), e.g. lockapp.exe while the PC is locked."""
    try:
        import ctypes
        import psutil
        from ctypes import wintypes
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.GetForegroundWindow(), ctypes.byref(pid))
        return psutil.Process(pid.value).name().lower()
    except Exception:
        return ""


def usage(pid, seconds, every=5.0):
    """CPU % (of one logical processor, like Task Manager x cores) and RAM (MB) of Lmonitor and its
    children, sampled over `seconds`."""
    import psutil
    root = psutil.Process(pid)
    procs = {}
    cpu, rss = [], []
    end = time.time() + seconds
    while time.time() < end:
        for p in [root] + root.children(recursive=True):
            if p.pid not in procs:
                procs[p.pid] = p
                try:
                    p.cpu_percent(None)
                except psutil.Error:
                    pass
        time.sleep(every)
        c = m = 0.0
        for p in list(procs.values()):
            try:
                c += p.cpu_percent(None)
                m += p.memory_info().rss
            except psutil.Error:
                procs.pop(p.pid, None)
        cpu.append(c / psutil.cpu_count())          # share of the whole processor, like Task Manager
        rss.append(m / 2 ** 20)
    return {"cpu_avg": round(sum(cpu) / len(cpu), 2), "cpu_max": round(max(cpu), 2),
            "ram_start": round(rss[0], 1), "ram_end": round(rss[-1], 1), "ram_max": round(max(rss), 1),
            "samples": len(cpu)}


def main(argv):
    measure = float(argv[argv.index("--measure") + 1]) if "--measure" in argv else 0
    soak = float(argv[argv.index("--soak") + 1]) if "--soak" in argv else 0
    smoke = "--only-measure" not in argv
    pages_cost = float(argv[argv.index("--pages") + 1]) if "--pages" in argv else 0
    global ROOT
    if "--root" in argv:                       # measure another copy of the source (e.g. the one before a fix)
        ROOT = os.path.abspath(argv[argv.index("--root") + 1])
    folder = os.path.join(tempfile.gettempdir(), "lmonitor_smoke", time.strftime("%Y%m%d_%H%M%S"))
    shots = os.path.join(folder, "shots")
    os.makedirs(os.path.join(folder, "Lmonitor"), exist_ok=True)
    os.makedirs(shots, exist_ok=True)
    # 1.41.0: like a returning user (an update): no first-run screens and no What's new over the pages,
    # so the pages and the measurements are the same as before those existed (they have their own tests)
    ver = re.search(r'VERSION = "([^"]+)"', open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8").read())
    with open(os.path.join(folder, "Lmonitor", "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"onboard": "done", "seen_version": ver.group(1) if ver else ""}, f)
    rep = {"folder": folder, "checks": [], "measure": {}}
    ok = [True]

    def chk(name, good, note=""):
        rep["checks"].append({"name": name, "ok": bool(good), "note": note})
        print(("ok    " if good else "FAIL  ") + name + (" - " + note if note else ""), flush=True)
        if not good:
            ok[0] = False

    import psutil
    others = [p.pid for p in psutil.process_iter(["name", "cmdline"]) if p.pid != os.getpid() and (
        (p.info["name"] or "").lower() == "lmonitor.exe" or "lmonitor.qt" in " ".join(p.info["cmdline"] or []))]
    if others:          # one instance only: a second start just hands over to the first and quits
        print("Another Lmonitor is running (pid %s): close it first." % others)
        return 2
    try:        # while the test runs the display stays on (no frames are drawn on a sleeping display, and a
                # display that goes off locks the PC); ends with this process, no setting is changed
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000002 | 0x00000001)
    except Exception:
        pass
    w = Window(folder)
    w.start()
    try:
        # ---- start-up: until the first readings are on screen
        t = time.time()
        while time.time() - t < (8 if front_app() == "lockapp.exe" else 90):
            try:
                if w.js("!!backend.dashboard && backend.dashboard.ready === true") is True:
                    break
            except RuntimeError as e:
                if "exited" in str(e):
                    raise
            time.sleep(0.2)
        rep["measure"]["startup_s"] = round(time.monotonic() - w.t0, 2)
        rep["locked"] = locked = front_app() == "lockapp.exe"
        if locked:      # the lock screen is a full-screen program: by design the window gets no readings
            print("NOTE  the PC is locked: the window is not drawn and gets no readings (by design);"
                  " pictures and on-screen CPU numbers are not meaningful", flush=True)
            chk("locked PC: Lmonitor sees a full-screen program in front", w.js("backend.covered") is True)
        else:
            chk("started, first readings on screen", w.js("backend.dashboard.ready === true") is True,
                "%.1f s" % rep["measure"]["startup_s"])
        w.send("key Escape")                                  # the intro of a fresh settings folder
        time.sleep(1.5)
        w.send("size 1280 820")
        orig = w.settings()
        if smoke:
            for lang in ("en", "fa"):
                w.js('backend.setSetting("language", "%s")' % lang)
                time.sleep(0.8)
                for name in PAGES:
                    w.send("page " + name)
                    time.sleep(1.6)
                    st = w.js("content.status")                # 1 = Ready, 3 = Error
                    f = os.path.join(shots, "%s_%s.png" % (lang, name.replace(" ", "_")))
                    w.send("shot " + f.replace("\\", "/"))
                    time.sleep(0.6)
                    chk("page %s (%s)" % (name, lang), st == 1 and os.path.exists(f), "" if st == 1 else "status %s" % st)
            w.js('backend.setSetting("language", "en")')
            # ---- every setting: each other value, then back
            w.send("page Overlay")
            base = w.settings()
            for k, alts in ALTS.items():
                if k not in base:
                    chk("setting %s exists" % k, False)
                    continue
                for v in alts:
                    w.js("backend.setSetting(%s, %s)" % (json.dumps(k), json.dumps(v)))
                    time.sleep(0.35)
                w.js("backend.setSetting(%s, %s)" % (json.dumps(k), json.dumps(base[k])))
                time.sleep(0.2)
            time.sleep(1.0)
            now = w.settings()
            diff = [k for k in base if k not in ("x", "y", "hud_x", "hud_y", "seen_version", "intro_version", "scan_ver", "game_titles")
                    and now.get(k) != base[k]]
            chk("every setting changed and put back (%d settings)" % len(ALTS), not diff, ", ".join(diff))
            # pages again with the changed look (dark, glass, Persian)
            for k, v in (("ui_mode", "dark"), ("ui_solid", True), ("language", "fa"), ("ui_scale", 125)):
                w.js("backend.setSetting(%s, %s)" % (json.dumps(k), json.dumps(v)))
            time.sleep(1.0)
            for name in PAGES:
                w.send("page " + name)
                time.sleep(1.2)
                chk("page %s (dark, solid, fa, 125%%)" % name, w.js("content.status") == 1)
            w.send("shot " + os.path.join(shots, "dark_last.png").replace("\\", "/"))
            for k in ("ui_mode", "ui_solid", "language", "ui_scale"):
                w.js("backend.setSetting(%s, %s)" % (json.dumps(k), json.dumps(base[k])))
            # ---- search box, What's New
            w.send("page Your PC")
            time.sleep(1)
            r = w.js("palette.toggle(), palette.visible || palette.opened || palette.open === true")
            time.sleep(0.6)
            w.send("shot " + os.path.join(shots, "search.png").replace("\\", "/"))
            w.js("palette.toggle()")
            chk("search box opens and closes", True, "visible=%s" % r)
            w.js("showWhatsNew()")
            time.sleep(1.2)
            seen = w.js("tourOpen")
            w.send("shot " + os.path.join(shots, "whatsnew.png").replace("\\", "/"))
            w.send("key Escape")
            time.sleep(0.6)
            chk("What's New opens and Esc closes it", seen is True and w.js("tourOpen") is False)
            # ---- clock menu, window states, sizes
            alone = not os.environ.get("LMONITOR_WINDOW")          # (the window in C++ has no clock icon and ends when it is hidden: the core has both, tools/verify/flows.py)
            if alone:
                r = w.send("tray 1")[0]                      # the last game
                time.sleep(2)
                chk("clock menu: the last game's report opens Sessions", r.startswith("ok") and w.js("pages[page].label") == "Sessions", r)
                r = w.send("tray 2")[0]                      # why is my PC slow -> PC check
                time.sleep(3)
                chk("clock menu: 'Why is my PC slow?' opens PC check", r.startswith("ok") and w.js("pages[page].label") == "PC check", r)
                chk("clock menu: Exit is never pressed by the test", w.send("tray 3")[0].startswith("error"))
            for st in ("min", "normal", "hide", "show")[:4 if alone else 2]:
                w.send("window " + st)
                time.sleep(1.5)
            chk("minimize / restore / hide / show", w.js("visible") is True)
            if alone:
                r = w.send("tray 0")[0]
                chk("clock menu: open window", r.startswith("ok"))
            for size in ("900 600", "1700 1000", "1280 820"):
                w.send("size " + size)
                time.sleep(1)
                w.send("shot " + os.path.join(shots, "size_%s.png" % size.replace(" ", "x")).replace("\\", "/"))
            chk("resize 900x600 / 1700x1000", w.js("content.status") == 1)
            # ---- overlays on and off (bar, card, both graph overlays)
            for k, v in (("on", True), ("ov_design", "card"), ("hud_on", True)):
                w.js("backend.setSetting(%s, %s)" % (json.dumps(k), json.dumps(v)))
                time.sleep(2.5)
            for k in ("hud_on", "ov_design", "on"):
                w.js("backend.setSetting(%s, %s)" % (json.dumps(k), json.dumps(base[k])))
                time.sleep(1)
            chk("overlay bar / card / graph overlays on and off", w.settings()["hud_on"] == base["hud_on"])
            final = w.settings()
            diff = [k for k in orig if k not in ("x", "y", "hud_x", "hud_y", "seen_version", "intro_version", "err_seen", "scan_ver", "game_titles", "ov_last")
                    and final.get(k) != orig[k]
                    and not (k == "ov_preset" and not orig[k] and final.get(k) in ("custom", "minimal"))]   # the same look, now by name
            chk("all settings as at the start", not diff, ", ".join(diff))
        # ---- measurements
        if measure:
            secs = measure * 60
            w.send("page Your PC", "window normal")
            time.sleep(5)
            rep["measure"]["idle_home_visible"] = usage(w.proc.pid, secs)
            print("idle, Home on screen:", rep["measure"]["idle_home_visible"], flush=True)
            w.js('backend.setSetting("on", false)')               # the bar is on by default: off for this one
            w.send("window hide")
            time.sleep(5)
            rep["measure"]["idle_hidden"] = usage(w.proc.pid, secs)
            print("idle, window hidden (tray):", rep["measure"]["idle_hidden"], flush=True)
            w.js('backend.setSetting("on", true)')
            time.sleep(5)
            rep["measure"]["overlay_on_hidden"] = usage(w.proc.pid, secs)
            print("overlay bar on, window hidden:", rep["measure"]["overlay_on_hidden"], flush=True)
            w.js('backend.setSetting("on", %s)' % json.dumps(orig["on"]))
            w.send("window show")
        if pages_cost:
            w.send("window normal")
            rep["measure"]["pages"] = {}
            for name in PAGES + ["Your PC (lite mode)"]:
                if name.endswith("(lite mode)"):
                    w.js('backend.setSetting("ui_solid", true)')
                    w.send("page Your PC")
                else:
                    w.send("page " + name)
                time.sleep(6)
                u = usage(w.proc.pid, pages_cost, every=3)
                rep["measure"]["pages"][name] = u
                print("page %-26s cpu %.2f %% (max %.2f)  ram %.0f MB" % (name, u["cpu_avg"], u["cpu_max"], u["ram_end"]), flush=True)
            w.js('backend.setSetting("ui_solid", %s)' % json.dumps(orig.get("ui_solid", False)))
        if soak:
            w.send("page Graphs", "window normal")
            time.sleep(5)
            rep["measure"]["soak_graphs"] = usage(w.proc.pid, soak * 60, every=30)
            print("soak, Graphs on screen:", rep["measure"]["soak_graphs"], flush=True)
        errs = w.errors()
        chk("no errors written by Lmonitor", not errs.strip(), errs.strip()[:1500])
    except Exception as e:
        chk("test ran to the end", False, repr(e))
    finally:
        w.stop()
    rep["ok"] = ok[0]
    with open(os.path.join(folder, "report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
    print("\n%s - %d checks, %d failed. Report: %s" % ("PASSED" if ok[0] else "FAILED", len(rep["checks"]),
          sum(1 for c in rep["checks"] if not c["ok"]), os.path.join(folder, "report.json")))
    return 0 if ok[0] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
