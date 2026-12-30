"""Lmonitor.exe without a switch, or with --startup (1.45.0): hands over to LmonitorCore.exe and is gone.

Lmonitor.exe asks Windows for administrator rights once (its manifest); the core and the window it opens later get them from here, so
nothing asks a second time. No Qt is loaded for this. It returns False - and Lmonitor runs as one program, as 1.44 did - when the core is not
there, does not start, or crashed twice within a day. --one: one program on purpose."""
import os
import subprocess
import sys
import time

CRASHES, DAY = 2, 86400


def core_path():
    """LmonitorCore.exe beside the installed Lmonitor.exe, or None (a run from the source starts it by hand: native/core/start_test.bat)."""
    if not getattr(sys, "frozen", False):
        return None
    p = os.path.join(os.path.dirname(sys.executable), "LmonitorCore.exe")
    return p if os.path.isfile(p) else None


def crashed(folder, now=None):
    """Did the core crash often lately? It writes one line (seconds since 1970, version) each time."""
    from lmonitor.engine.appinfo import AppInfo
    now = time.time() if now is None else now
    n = 0
    try:
        with open(os.path.join(folder, "core_crashes.txt"), encoding="ascii", errors="replace") as f:
            for ln in f.read().splitlines()[-20:]:
                t, _, ver = ln.partition(" ")
                if t.isdigit() and 0 <= now - int(t) < DAY and ver.strip() == AppInfo.VERSION:
                    n += 1
    except OSError:
        pass
    return n >= CRASHES


KEEP = ("settings.json", "sessions.db", "cooling_tests.json", "scans.json", "netmeter.db", "cooling.json", "parts_history.json", "baseline.json")


def keep(folder):
    """A copy of everything the person has, before 1.45 touches it for the first time: "before_1.45" beside it. Made once."""
    import shutil
    to = os.path.join(folder, "before_1.45")
    if os.path.exists(to) or not os.path.exists(os.path.join(folder, "settings.json")):
        return False
    os.makedirs(to + ".tmp", exist_ok=True)
    for name in KEEP:
        p = os.path.join(folder, name)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(to + ".tmp", name))
    os.replace(to + ".tmp", to)
    return True


def prepare(folder):
    """Once for each version: settings.json as this version writes it (the core reads the file as it is, it knows no older ones)."""
    from lmonitor.engine import AppInfo, Paths, Settings, write_file
    mark = os.path.join(folder, "core_settings.txt")
    try:
        with open(mark, encoding="ascii", errors="replace") as f:
            if f.read().strip() == AppInfo.VERSION and os.path.exists(Paths.CFG_FILE):
                return False
    except OSError:
        pass
    keep(folder)
    Settings().save()
    write_file(mark, AppInfo.VERSION)
    return True


def wait_free(name="LmonitorOverlay", most=20, kill_after=12):
    """"--again": the Lmonitor that asked for this start still ends. The core started beside it would see its name, take it for a running one and
    be gone: then nothing would open. A core that hangs is ended after a while. -> free?"""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.OpenMutexW.restype, k.OpenMutexW.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    t0, killed = time.monotonic(), False
    while time.monotonic() - t0 < most:
        h = k.OpenMutexW(0x100000, False, name)
        if not h:
            return True
        k.CloseHandle(h)
        if not killed and time.monotonic() - t0 >= kill_after:
            killed = True
            subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe"), "/F", "/IM", "LmonitorCore.exe"], capture_output=True, creationflags=0x08000000)
        time.sleep(0.2)
    return False


def hand_over(argv, path=None, folder=None, start=subprocess.Popen, wait=1.5):
    """-> True: the core runs (or ran already and opens the window)."""
    if any(a in argv for a in ("--window", "--one", "--no-admin")):
        return False
    path = path or core_path()
    if not path:
        return False
    from lmonitor.engine import Logger, Paths
    folder = folder or Paths.CFG_DIR
    try:
        if "--again" in argv:
            wait_free()
        if crashed(folder):
            Logger.note("core", "it crashed %d times today - Lmonitor runs as one program" % CRASHES)
            return False
        prepare(folder)
        p = start([path] + (["--startup"] if "--startup" in argv else []), cwd=os.path.dirname(path), close_fds=True)
        try:
            code = p.wait(wait)                  # 0 at once: one was running, it was told to open the window
        except subprocess.TimeoutExpired:
            return True
        if code == 0:
            return True
        Logger.note("core", "it did not start (%s) - Lmonitor runs as one program" % code)
    except Exception:
        Logger.error("core start")
    return False
