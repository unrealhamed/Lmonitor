"""The window beside LmonitorCore (1.45.0).

The part that is always on - the icon beside the clock, the overlay bar, FPS, the recording of games, the warnings - is a small
program of its own (native/core). It starts this window with "--window"; the window then leaves those jobs to it and ends
completely when it is closed. Both talk through the files in %APPDATA%\\Lmonitor and named events (the overlay's key, the key
of the next look, an overlay was dragged, come to the front, "Why is my PC slow?", the core ends; back: "Changed", "Forget", "Small"). Without "--window" Lmonitor works as it always did, everything in one program."""
import ctypes
import json
import os
import sys
import threading
import time
from ctypes import wintypes

WINDOW = "--window" in sys.argv


def _name(what):
    # (a run from the source beside the installed app: names of its own, like WinApi.single_instance)
    return "Local\\Lmonitor" + what + ("Dev" if os.environ.get("LMONITOR_DEV_CTL") else "")


def start_page():
    """The page the core asked for ("--page X"), or ""."""
    a = sys.argv
    return a[a.index("--page") + 1] if "--page" in a[:-1] else ""


BACK = "--back" in sys.argv       # opened again from the taskbar button of a window that was made small


def keep_place(path, d):
    """The window was made small and ends: where the person was, for the window that comes back. -> written?"""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        return True
    except (OSError, ValueError, TypeError):
        return False


def kept_place(path):
    """What keep_place() wrote, once; {} when this start is not such a return or the file cannot be used."""
    if not BACK:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        os.remove(path)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def alive():
    """Does the core run? (the mutex it holds; Lmonitor as one program holds the same one itself, so there it says nothing)"""
    if not WINDOW:
        return False
    k = ctypes.WinDLL("kernel32")
    k.OpenMutexW.restype = wintypes.HANDLE
    k.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.OpenMutexW(0x100000, False, "LmonitorCoreDev" if os.environ.get("LMONITOR_DEV_CTL") else "LmonitorOverlay")
    if h:
        k.CloseHandle(h)
    return bool(h)


_told = {}                      # an event nobody holds is gone before the core looks: they stay open


def tell(what):
    """An event for the core ("Changed": new settings are in the file; "Forget": my history was deleted; "Small": I was made small and end now)."""
    if WINDOW:
        k = ctypes.WinDLL("kernel32")
        k.CreateEventW.restype = wintypes.HANDLE
        k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        k.SetEvent.argtypes = [wintypes.HANDLE]
        h = _told[what] = _told.get(what) or k.CreateEventW(None, False, False, _name(what))
        if h:
            k.SetEvent(h)


_read = [None, None]              # what processor() keeps open


def processor(fresh=6.0):
    """The processor's readings the core took last: (°C, W, MHz), each None when it has none; None = no core, or nothing new for so many seconds."""
    if not WINDOW:
        return None
    try:
        if _read[1] is None:
            k = ctypes.WinDLL("kernel32")
            k.OpenFileMappingW.restype = wintypes.HANDLE
            k.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
            k.MapViewOfFile.restype = ctypes.c_void_p
            k.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
            _read[0] = _read[0] or k.OpenFileMappingW(4, False, _name("Read"))
            at = k.MapViewOfFile(_read[0], 4, 0, 0, 32) if _read[0] else None
            if not at:
                return None
            _read[1] = (ctypes.c_double * 4).from_address(at)
        t, *v = _read[1]
        return tuple(x if x > 0 else None for x in v) if 0 <= time.time() - t + 1 <= fresh + 1 else None      # (not a number: x > 0 is False)
    except OSError:
        return None


class Watching:
    """While the window watches a program for the person, the core must not record it as a game too: a mutex with its number."""
    def __init__(self):
        self._h = None

    def set(self, pid):
        if not WINDOW:
            return
        k = ctypes.WinDLL("kernel32")
        k.CreateMutexW.restype = wintypes.HANDLE
        k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        if self._h:
            k.CloseHandle(self._h)
        self._h = k.CreateMutexW(None, False, "Local\\LmonitorWatch%d" % pid) if pid else None


class Calls:
    """Waits for the core's events on a thread of its own and calls back: said("Key" / "Look" / "Place" / "Show" / "Slow" / "Last" / "Pair" / "Quit" / "Wish")."""
    NAMES = ("Key", "Look", "Place", "Show", "Slow", "Last", "Pair", "Quit", "Wish")

    def __init__(self, said):
        self.said, self._stop = said, False
        self._thread = threading.Thread(target=self._run, name="core calls", daemon=True)

    def start(self):
        self._thread.start()

    def _run(self):
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateEventW.restype = wintypes.HANDLE
        k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        k.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE), wintypes.BOOL, wintypes.DWORD]
        hs = (wintypes.HANDLE * len(self.NAMES))(*[k.CreateEventW(None, False, False, _name(n)) for n in self.NAMES])
        if not all(hs):
            return
        while not self._stop:
            i = k.WaitForMultipleObjects(len(hs), hs, False, 1000)
            if i < len(hs) and not self._stop:
                self.said(self.NAMES[i])

    def stop(self):
        self._stop = True


PLACE = {"%s%s" % (p, k): t for p in ("", "hud_") for k, t in (("pos", str), ("x", int), ("y", int), ("monitor", str))}
PLACE["ov_side"] = str


def dropped(path):
    """Where the mouse left an overlay: the settings to write (core_place.json), or {}."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if k in PLACE and type(v) is PLACE[k]}
    except (OSError, ValueError, AttributeError):
        return {}


def warnings(path):
    """What the core warned about lately, newest first: [(key, time)]."""
    try:
        with open(path, encoding="utf-8") as f:
            return [(str(k), float(t)) for k, t in json.load(f)]
    except (OSError, ValueError, TypeError):
        return []
