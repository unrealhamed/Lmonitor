"""How the overlay comes and goes, and the pointer over the menu beside the clock: a core of its own with made-up frames, on the desktop it is started on
(python tools/desk.py python tools/verify/slide.py [CORE]: a hidden one). Prints one line of JSON: for every change what moved, as [ms, visible, x, y]."""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes as W

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CORE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "native", "core", "LmonitorCore.exe")
NAME = "Slide%d" % os.getpid()
u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
k.CreateEventW.restype = u.LoadCursorW.restype = u.GetCursor.restype = ctypes.c_void_p
k.SetEvent.argtypes = u.SetCursor.argtypes = [ctypes.c_void_p]
u.LoadCursorW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
u.PostMessageW.argtypes = [W.HWND, W.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)


def windows(pid):
    """class or title -> window, of this program on this desktop."""
    out = {}

    def one(h, _):
        q, c, t = W.DWORD(), ctypes.create_unicode_buffer(60), ctypes.create_unicode_buffer(60)
        u.GetWindowThreadProcessId(h, ctypes.byref(q))
        if q.value == pid:
            u.GetClassNameW(h, c, 60)
            u.GetWindowTextW(h, t, 60)
            out[t.value if c.value == "LmonitorOverlay" else "menu" if c.value == "LmonitorMenu" else t.value] = h
        return True
    u.EnumDesktopWindows(None, CB(one), 0)
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="lmonitor_slide_", ignore_cleanup_errors=True) as d:
        os.makedirs(os.path.join(d, "Lmonitor"))
        f = os.path.join(d, "Lmonitor", "settings.json")
        have = {"on": True, "hud_on": False, "ov_preset": "custom", "ov_design": "bar", "pos": "center", "hud_pos": "tl", "motion": "full", "ui_solid": False,
                "profiles_on": False, "language": "en",
                "show": {n: True for n in ("fps", "low", "g_use", "g_temp", "g_pow", "c_use", "c_temp", "r_use")}}
        ev = k.CreateEventW(None, False, False, "Local\\LmonitorChanged" + NAME)

        def put(**ch):
            have.update(ch)
            with open(f, "w", encoding="utf-8") as o:
                json.dump(have, o)
            k.SetEvent(ev)
        put()
        p = subprocess.Popen([CORE, "--startup", "/fake", "/data", d, "/name", NAME, "/window", "none --window"])
        out = {}
        try:
            end = time.time() + 8
            while time.time() < end and len([n for n in windows(p.pid) if "overlay" in n]) < 2:
                time.sleep(.1)
            time.sleep(2)
            ws = {("graph" if "graph" in n else "bar"): h for n, h in windows(p.pid).items() if "overlay" in n}

            def watch(name, **ch):
                put(**ch)
                t, z, r = time.perf_counter(), {n: [] for n in ws}, W.RECT()
                while time.perf_counter() - t < 1.3:
                    for n, h in ws.items():
                        u.GetWindowRect(h, ctypes.byref(r))
                        v, l = [int(bool(u.IsWindowVisible(h))), r.left, r.top], z[n]
                        if not l or l[-1][1:] != v:
                            l.append([round((time.perf_counter() - t) * 1000)] + v)
                    time.sleep(.003)
                out[name] = z
            watch("off", on=False)
            watch("on", on=True)
            watch("custom to dashboard", ov_preset="card", ov_design="card")
            watch("dashboard to graphs", ov_preset="graph", on=False, hud_on=True)
            put(motion="saver", hud_on=False, ov_preset="custom", ov_design="bar")
            time.sleep(.6)
            watch("calm on", on=True)
            # the menu: opened as a right click on the icon does it; the pointer is the overlay's four arrows before
            core = windows(p.pid)["Lmonitor core"]
            u.PostMessageW(core, 0x8000 + 2, 0, 0x205)
            end, menu = time.time() + 3, None
            while time.time() < end and not menu:
                time.sleep(.05)
                menu = windows(p.pid).get("menu")
            out["pointer"] = "no menu"
            if menu:
                a, b = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(menu, None)
                u.PeekMessageW(ctypes.byref(W.MSG()), None, 0, 0, 0)
                u.AttachThreadInput(a, b, True)
                arrow, four = u.LoadCursorW(None, 32512), u.LoadCursorW(None, 32646)
                u.SetCursor(four)
                u.PostMessageW(menu, 0x200, 0, 60 << 16 | 60)
                time.sleep(.3)
                now = u.GetCursor()
                out["pointer"] = "arrow" if now == arrow else "four arrows" if now == four else str(now)
                u.AttachThreadInput(a, b, False)
        finally:
            p.kill()                     # my own core, started above
            p.wait()
    print(json.dumps(out))


if __name__ == "__main__":
    main()
