"""1.47.0: started by Windows. Only the icon beside the clock, and the overlay where it is switched on; the window comes with the first click, not before.
Run it on another desktop (tools/desk.py): the overlay is really shown. LMONITOR_WINDOW = the C++ window."""
import ctypes as C
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from ctypes import wintypes as W

import psutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests", "ui_smoke")]
import smoke

CORE = os.path.join(ROOT, "native", "core", "LmonitorCore.exe")
HIDE = 0x08000000
U = C.WinDLL("user32")
U.GetThreadDesktop.restype = W.HANDLE


def shown(pids):
    """The windows of these programs that can be seen: [(class, title)]."""
    out = []

    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def one(h, _):
        p, c, t = W.DWORD(), C.create_unicode_buffer(80), C.create_unicode_buffer(80)
        U.GetWindowThreadProcessId(W.HWND(h), C.byref(p))
        if p.value in pids and U.IsWindowVisible(W.HWND(h)):
            U.GetClassNameW(W.HWND(h), c, 80)
            U.GetWindowTextW(W.HWND(h), t, 80)
            out.append((c.value, t.value))
        return True
    U.EnumWindows(one, 0)
    return out


def family(p):
    return [p.pid] + [c.pid for c in psutil.Process(p.pid).children(recursive=True)]


def helpers(p):
    """What the core has started: the last words of each command line (the daily jobs have no window: --job NAME)."""
    out = set()
    for c in psutil.Process(p.pid).children(recursive=True):
        try:
            out.add(" ".join(c.cmdline()[-2:]))
        except psutil.Error:
            pass
    return out


def hidden():
    """Not the desktop the person looks at?"""
    b = C.create_unicode_buffer(80)
    U.GetUserObjectInformationW(W.HANDLE(U.GetThreadDesktop(C.windll.kernel32.GetCurrentThreadId())), 2, b, 160, None)
    return b.value.lower() != "default"


@unittest.skipUnless(os.path.exists(CORE) and hidden(), "needs the built core and tools/desk.py (it shows the overlay)")
class StartedByWindows(unittest.TestCase):
    def one(self, **sets):
        d = tempfile.mkdtemp(prefix="lm_boot_")
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "Lmonitor"))
        with open(os.path.join(d, "Lmonitor", "settings.json"), "w", encoding="utf-8") as f:
            json.dump(dict({"on": False, "hud_on": False, "language": "en", "err_offer": False, "safe_mode": "off", "intro": "off"}, **sets), f)
        cmd = [CORE, "--startup", "/data", d, "/window", subprocess.list2cmdline(smoke.window("--window"))]
        env = dict(os.environ, APPDATA=d)
        p = subprocess.Popen(cmd, creationflags=HIDE, env=env)

        def end():
            all_ = [psutil.Process(i) for i in family(p)]
            subprocess.run([CORE, "/quit", "/data", d], creationflags=HIDE, timeout=15)
            left = psutil.wait_procs(all_, 12)[1]
            for x in left:              # (only what this test has started)
                x.kill()
            self.assertEqual([str(x) for x in left], [], "still there after Exit")
        self.addCleanup(end)
        seen, jobs = set(), set()
        for _ in range(48):             # 12 s: nothing may come up late either
            time.sleep(.25)
            seen |= set(shown(family(p)))
            jobs |= helpers(p)
        self.assertEqual([j for j in jobs if j.endswith("--window")], [], "the window was started")
        self.assertIsNone(p.poll())
        subprocess.run([a for a in cmd if a != "--startup"], creationflags=HIDE, timeout=15, env=env)      # what a click on the icon in Start does
        t = time.time()
        while time.time() - t < 20 and not any(c.startswith("Qt") for c, _ in shown(family(p))):
            time.sleep(.2)
        after = shown(family(p))
        return seen, after

    def test_overlay_off(self):
        seen, after = self.one()
        self.assertEqual(seen, set())
        self.assertTrue(any(c.startswith("Qt") for c, _ in after), after)

    def test_overlay_on(self):
        seen, after = self.one(on=True)
        self.assertEqual({c for c, _ in seen}, {"LmonitorOverlay"})
        self.assertTrue(any(c.startswith("Qt") for c, _ in after), after)


if __name__ == "__main__":
    unittest.main(verbosity=2)
