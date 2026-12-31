"""The real window with the real core, driven without a mouse: open, every page, a look change, made small -> the program ends, opened again -> the same page, dragging the overlay.
Uses the screen: only while nobody is at the PC (run.py waits for that).   flows.py [ROOT144]  -> list of (name, passed, words, pictures)"""
import ctypes
import ctypes.wintypes
import json
import os
import re
import shutil
import subprocess
import sys
import time

import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify"); CORE = os.path.join(ROOT, "native", "core", "LmonitorCore.exe")
OLD = os.environ.get("LMONITOR_144") or r"D:\Desktop\Lmonitor"
sys.path[:0] = [HERE, os.path.join(ROOT, "tests", "ui_smoke")]
import smoke                                                                  # noqa: E402
PAGES = ["Your PC", "Hardware", "Overlay", "Graphs", "Network usage", "PC check", "Storage", "Optimizer", "Cooling test", "Settings", "About", "Sessions"]
END_S, LOOK_S = 3.5, 0.2          # a window made small: 3 s by design + .5 s to end; a new look on the overlay
u = ctypes.windll.user32


def windows():
    out = []                                    # (only of Python programs the command line is read: with administrator rights those of all took 2 s, and the test measured itself)
    for p in psutil.process_iter(["name"]):
        try:
            n = (p.info["name"] or "").lower(); c = p.cmdline() if n.startswith("python") or n == "lmonitorwindow.exe" else []
        except psutil.Error:
            continue
        if ("lmonitor.qt" in " ".join(c) or n == "lmonitorwindow.exe") and "--window" in c:
            out.append(p)
    return out


WINDOW = subprocess.list2cmdline(smoke.window("--window"))      # what the core starts


def in_front():
    b = ctypes.create_unicode_buffer(24); u.GetWindowTextW(ctypes.c_void_p(u.GetForegroundWindow()), b, 24); return b.value == "Lmonitor"


class Win(smoke.Window):
    """The window the core opened (no Popen of its own)."""
    class P:
        returncode = None

        def poll(self):
            return None if windows() else 0

    def __init__(self, folder):
        super().__init__(folder); self.proc = self.P()

    def ready(self, secs=40):
        t = time.perf_counter()
        while time.perf_counter() - t < secs:
            try:
                if self.js("!!backend.dashboard && backend.dashboard.ready === true") is True:
                    return time.perf_counter() - t
            except RuntimeError:
                time.sleep(.05)
        return None


def data(name, **sets):
    d = os.path.join(V, "flow", name); shutil.rmtree(d, ignore_errors=True); shutil.copytree(os.path.join(V, "profile"), d)
    p = os.path.join(d, "Lmonitor", "settings.json"); s = json.load(open(p, encoding="utf-8"))
    ver = re.search(r'VERSION = "([^"]+)"', open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8").read()).group(1)
    s.update(dict(seen_version=ver, scan_ver=ver, intro_version=ver, motion="full", intro="off", on=True, language="en"), **sets); json.dump(s, open(p, "w", encoding="utf-8")); return d


def run():
    out = []; chk = lambda n, ok, w="", pics=(): out.append((n, bool(ok), str(w), list(pics)))
    if windows():
        return [("window", False, "another window from the source is open", [])]
    d = data("now", ov_preset="custom", ov_design="bar", ov_places={}, pos="tl"); env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt"))
    open(os.path.join(d, "rows.txt"), "w").write("41 83 58 3570 88 71 80 112 2310 6.4 8 71 4300 4600 -\n"); texts = os.path.join(d, "texts.txt")
    cmd = [CORE, "/data", d, "/window", WINDOW]; t0 = time.perf_counter()
    core = subprocess.Popen(cmd + ["/replay", os.path.join(d, "rows.txt"), "/texts", texts, "/log", os.path.join(d, "core.log")], cwd=ROOT, env=env); w = Win(d)
    again = lambda: subprocess.run(cmd, cwd=ROOT, env=env, timeout=10)
    try:
        r = w.ready(); first = time.perf_counter() - t0; chk("the window opens with its numbers", r is not None and first < 12, "%.1f s from the click" % first)
        bad = []
        for p in PAGES:
            w.send("page " + p); t = time.perf_counter()
            while w.js("content.status") != 1 and time.perf_counter() - t < 6:
                pass
            if w.js("content.status") != 1 or w.js("pages[page].label") != p:
                bad.append(p)
        chk("every page opens", not bad, ", ".join(bad) or "%d pages" % len(PAGES))
        # a new look: how long until the overlay's next picture has it (the core writes the time of each picture)
        slow, looks = [], {"card": "4", "custom": "2"}
        for k in ("card", "custom", "card", "custom"):
            n = len(open(texts, encoding="utf-8").read().splitlines()); was = open(texts, encoding="utf-8").read().splitlines()[-1].split()[2] if n else ""
            w.js("backend.setOverlayPreset('%s')" % k); told = time.perf_counter(); got = None
            while time.perf_counter() - told < 3 and got is None:
                ln = open(texts, encoding="utf-8").read().splitlines()
                if len(ln) > n and ln[-1].split("|")[0].split()[2] != was:
                    got = time.perf_counter() - told
                time.sleep(.004)
            slow.append(got if got is not None else 9.0); time.sleep(1.2)
        chk("a new look stands at once", max(slow) <= LOOK_S, "slowest %.2f s (at most %.1f)" % (max(slow), LOOK_S))
        # made small: the program ends; opened again: the same page
        w.send("page Settings"); time.sleep(1); w.send("window min"); t = time.perf_counter()
        while windows() and time.perf_counter() - t < 12:
            time.sleep(.02)
        gone = time.perf_counter() - t; chk("a window made small ends", gone <= END_S, "after %.1f s (at most %.1f)" % (gone, END_S))
        time.sleep(1); t = time.perf_counter(); again(); r = w.ready(); back = time.perf_counter() - t
        chk("opened again: the page of before", r is not None and w.js("pages[page].label") == "Settings", "%s, %.1f s" % (w.js("pages[page].label") if r is not None else "no window", back))
        # dragging: the mouse takes the bar and leaves it elsewhere
        w.js("raise()"); w.js("requestActivate()"); t = time.perf_counter()
        while not in_front() and time.perf_counter() - t < 6:                 # (the bar can be taken only while Lmonitor's window is in front)
            time.sleep(.05)
        time.sleep(1.2); rect = ctypes.wintypes.RECT(); hs = []
        F = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def one(h, _):
            b = ctypes.create_unicode_buffer(40); u.GetClassNameW(ctypes.c_void_p(h), b, 40); q = ctypes.c_uint(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(q))
            if b.value == "LmonitorOverlay" and q.value == core.pid and u.IsWindowVisible(ctypes.c_void_p(h)):
                hs.append(h)
            return True
        u.EnumWindows(F(one), None)
        if hs and not u.GetCursorPos(ctypes.byref(ctypes.wintypes.POINT())):
            # a desktop that is not shown has no mouse (tools/desk.py): the overlay gets the messages a mouse would send it
            h = ctypes.c_void_p(hs[0]); u.GetWindowRect(h, ctypes.byref(rect)); x, y = rect.left + 60, rect.top + 22

            def msg(m, px, py):
                r = ctypes.wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r)); u.PostMessageW(h, m, 0, ((py - r.top) & 0xFFFF) << 16 | (px - r.left) & 0xFFFF); time.sleep(.03)
            msg(0x200, x, y); time.sleep(.8); msg(0x201, x, y)
            for i in range(1, 21):
                msg(0x200, x + 12 * i, y + 9 * i)
            msg(0x202, x + 240, y + 180); time.sleep(1.5); s = w.settings()
            chk("a dragged overlay stays where it was left", s["pos"] == "custom" and abs(s["y"] - (rect.top + 180)) < 40, "pos %s, x %s, y %s (began at %d, %d; moved by 240, 180; without a mouse)" % (s["pos"], s["x"], s["y"], rect.left, rect.top))
        elif hs:
            u.GetWindowRect(ctypes.c_void_p(hs[0]), ctypes.byref(rect)); x, y = rect.left + 60, rect.top + 22; old = ctypes.wintypes.POINT(); u.GetCursorPos(ctypes.byref(old))
            u.SetCursorPos(x, y); time.sleep(.5); u.mouse_event(2, 0, 0, 0, 0)
            for i in range(1, 21):
                u.SetCursorPos(x + 12 * i, y + 9 * i); time.sleep(.016)
            u.mouse_event(4, 0, 0, 0, 0); time.sleep(1.5); s = w.settings(); u.SetCursorPos(old.x, old.y)
            chk("a dragged overlay stays where it was left", s["pos"] == "custom" and abs(s["y"] - (rect.top + 180)) < 40, "pos %s, x %s, y %s (began at %d, %d; moved by 240, 180)" % (s["pos"], s["x"], s["y"], rect.left, rect.top))
        else:
            chk("a dragged overlay stays where it was left", False, "no overlay window found")
        t = time.perf_counter()
        try:
            w.js("close()")
        except RuntimeError:                                                  # (it is gone before it can answer)
            pass
        while windows() and time.perf_counter() - t < 8:
            time.sleep(.02)
        chk("closed: the program ends at once", time.perf_counter() - t < 1.5, "%.1f s" % (time.perf_counter() - t))
        chk("the core goes on without the window", core.poll() is None)
    except Exception as e:
        chk("the window answers", False, repr(e))
    finally:
        subprocess.run([CORE, "/quit", "/data", d], timeout=10)
        try:
            core.wait(10)
        except subprocess.TimeoutExpired:
            core.kill(); chk("the core ends when asked", False)
        for p in windows():
            p.kill()
    e = w.errors(); chk("nothing in the error log", not e.strip(), e[-500:]); return out


if __name__ == "__main__":
    import ctypes.wintypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    for n, ok, words, pics in run():
        print("ok  " if ok else "FAIL", n, "|", words)
