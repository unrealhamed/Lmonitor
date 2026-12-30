"""Lmonitor engine - Windows API calls (ctypes) and the sensor library host (LibreHardwareMonitor).

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import ctypes
import functools
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from ctypes import wintypes
import psutil
from lmonitor import core
from lmonitor.engine.base import Logger, Paths, sys32


class WinApi:
    admin = False
    _mutex = None
    user32 = shell32 = kernel32 = None

    @classmethod
    def setup(cls):
        """Declare the Windows functions we call (needed for 64-bit)."""
        cls.user32 = ctypes.windll.user32
        cls.shell32 = ctypes.windll.shell32
        cls.kernel32 = ctypes.windll.kernel32
        u = cls.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetParent.argtypes = [wintypes.HWND]
        u.GetParent.restype = wintypes.HWND
        u.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        u.SetWindowPos.argtypes = [
            wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.IsZoomed.argtypes = [wintypes.HWND]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        cls.shell32.ShellExecuteW.restype = ctypes.c_void_p
        # From source the process is python.exe: give it its own taskbar identity. The built
        # Lmonitor.exe keeps Windows' default identity (its exe), so the taskbar shows the
        # exe's icon and a pinned Lmonitor keeps its icon and start command.
        if not getattr(sys, "frozen", False):
            try:
                cls.shell32.SetCurrentProcessExplicitAppUserModelID("Lmonitor.App")
            except Exception:
                pass

    # ---- access level
    @classmethod
    def is_admin(cls):
        try:
            return bool(cls.shell32.IsUserAnAdmin())
        except Exception:
            return False

    @classmethod
    def relaunch_as_admin(cls, *more):
        """Ask Windows (UAC prompt) to start this program again as admin. more: "--again" = wait until this Lmonitor has ended (launcher.wait_free)."""
        if getattr(sys, "frozen", False):
            exe, args = sys.executable, [a for a in sys.argv[1:] if a != "--window"]      # (1.45.0: the whole Lmonitor, not only its window)
        else:
            exe = sys.executable
            args = [os.path.abspath(sys.argv[0])] + sys.argv[1:]
        params = " ".join(f'"{a}"' for a in args + ["--elevated", *more])
        rc = cls.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        return (rc or 0) > 32  # <= 32: the user said no / it failed

    @classmethod
    def ensure_admin(cls):
        cls.admin = cls.is_admin()
        if (not cls.admin and "--elevated" not in sys.argv
                and cls.relaunch_as_admin()):
            sys.exit(0)  # the elevated copy takes over

    @staticmethod
    def _instance():
        dev = bool(os.environ.get("LMONITOR_DEV_CTL"))
        if "--window" in sys.argv:              # 1.45.0: the window beside the core, which holds the other name
            return "Local\\LmonitorWindow" + ("Dev" if dev else "")
        return "LmonitorDev" if dev else "LmonitorOverlay"

    @classmethod
    def single_instance(cls):
        """Exit if this program is already running."""
        k = cls.kernel32
        k.CreateMutexW.restype = wintypes.HANDLE
        k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        tries = 10 if "--elevated" in sys.argv else 1  # old copy may be closing
        for _ in range(tries):
            # a run from the source (tools/dev.py) may stand beside the installed app: it has its own settings
            cls._mutex = cls.kernel32.CreateMutexW(None, False,
                                                   cls._instance())
            if cls.kernel32.GetLastError() != 183:  # 183 = already running
                return
            if cls._mutex:                      # let go of it: held here it would live on after the old copy closed
                k.CloseHandle(cls._mutex)
                cls._mutex = None
            time.sleep(0.5)
        sys.exit(0)


    # ---- windows

    OPEN_OK = re.compile(r"ms-settings:[a-z-]+|[a-z]+\.msc|"
                         r"SystemPropertiesPerformance\.exe|control [a-z]+\.cpl")

    @classmethod
    def open_target(cls, target):
        """Open a Windows settings page / console (only a fixed kind of target)."""
        if not cls.OPEN_OK.fullmatch(target or ""):
            return False
        try:
            if target.startswith("control "):
                subprocess.Popen([sys32("control.exe"), target.split()[1]],
                                 creationflags=0x08000000)
            else:
                os.startfile(target)
            return True
        except Exception:
            Logger.error("open target")
            return False

    @staticmethod
    def show_file(path):
        """Open Explorer with this file or folder selected. -> is it there?"""
        if not path or not os.path.exists(path):
            return False
        try:
            subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe"), "/select,", os.path.normpath(path)])
        except Exception:
            Logger.error("show in explorer")
        return True

    @staticmethod
    def bin_room(path):
        """The biggest file the Recycle Bin of this drive takes, in bytes. 0 = the bin is switched off there;
        None = Windows does not say. (What is bigger, Windows deletes for good instead.)"""
        try:
            import winreg
            root = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
            buf = ctypes.create_unicode_buffer(64)
            if not ctypes.windll.kernel32.GetVolumeNameForVolumeMountPointW(root, buf, 64):
                return None
            vol = re.search(r"\{[0-9a-fA-F-]+\}", buf.value).group(0)
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume" + "\\" + vol) as k:
                if winreg.QueryValueEx(k, "NukeOnDelete")[0]:
                    return 0
                return int(winreg.QueryValueEx(k, "MaxCapacity")[0]) * 1024 ** 2
        except Exception:                       # a drive whose bin was never used has no key yet
            return None

    @staticmethod
    def to_bin(path):
        """Move one file to the Recycle Bin. If Windows could only delete it for good, Windows itself asks first. -> done?"""
        class Op(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                        ("fFlags", ctypes.c_ushort), ("aborted", wintypes.BOOL), ("maps", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]
        buf = ctypes.create_unicode_buffer(os.path.abspath(path) + "\0")        # the list ends with two zeros
        # delete; to the bin, no "are you sure" (the page asked), but a warning before anything is destroyed; one file, no error boxes
        op = Op(None, 3, ctypes.cast(buf, wintypes.LPCWSTR), None, 0x0040 | 0x0010 | 0x4000 | 0x0004 | 0x0400, False, None, None)
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        try:
            return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.aborted
        finally:
            ctypes.windll.ole32.CoUninitialize()

    @classmethod
    def key_down(cls, vk):
        """Is this key held down right now (works while a game has focus)?"""
        try:
            r = cls.user32.GetAsyncKeyState(vk)
            return isinstance(r, int) and bool(r & 0x8000)
        except Exception:
            return False

    @classmethod
    def foreground_pid(cls):
        pid = wintypes.DWORD(0)
        cls.user32.GetWindowThreadProcessId(cls.user32.GetForegroundWindow(),
                                            ctypes.byref(pid))
        return pid.value

    SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

    @classmethod
    def fullscreen_app(cls, games_only=False, over=0):
        """Is another program's window in front and covering its whole screen (a game,
        a full-screen video)? Cheap: a few window-manager calls.
        games_only: a maximized normal window (browser, editor) does not count.
        over: a window (handle); a program on another screen does not cover it."""
        try:
            u = cls.user32
            h = u.GetForegroundWindow()
            if not h or cls.foreground_pid() == os.getpid():
                return False
            name = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(h, name, 64)
            if name.value in cls.SHELL_CLASSES:          # the desktop / taskbar
                return False
            if games_only and u.IsZoomed(h):
                return False
            r = wintypes.RECT()
            if not u.GetWindowRect(h, ctypes.byref(r)):
                return False

            class MonitorInfo(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("rc", wintypes.RECT),
                            ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
            u.MonitorFromWindow.restype = wintypes.HANDLE
            u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            mon = u.MonitorFromWindow(h, 2)               # MONITOR_DEFAULTTONEAREST
            mi = MonitorInfo()
            mi.cb = ctypes.sizeof(mi)
            if over and mon != u.MonitorFromWindow(over, 2):
                return False
            if not mon or not u.GetMonitorInfoW(mon, ctypes.byref(mi)):
                return False
            m = mi.rc
            return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
        except Exception:
            return False


    # --- by window handle (HWND): used by any UI (Tk, Qt)

    class first:
        """`with WinApi.first():` this thread goes before others for a moment. The sensor library visits every CPU core; tied to a core
        a game works on, a normal thread waited there up to 4 s, each time (measured beside a game, 1.45.0)."""

        def __enter__(self):
            try:
                k = self.k = ctypes.WinDLL("kernel32")
                k.GetCurrentThread.restype = wintypes.HANDLE
                k.SetThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
                k.GetThreadPriority.argtypes = [wintypes.HANDLE]
                was = k.GetThreadPriority(k.GetCurrentThread())
                self.was = was if -15 <= was <= 15 else 0
                k.SetThreadPriority(k.GetCurrentThread(), 15)      # TIME_CRITICAL
            except Exception:
                self.k = None
            return self

        def __exit__(self, *_):
            if self.k is not None:
                self.k.SetThreadPriority(self.k.GetCurrentThread(), self.was)
            return False

    @classmethod
    def above_normal(cls, on=True):
        """Run Lmonitor at "above normal" priority. It uses about 1 % of the CPU, so this
        takes nothing away from a game; but when a benchmark or game keeps every core busy
        (FurMark's CPU burner), a normal-priority Lmonitor got almost no CPU time and its
        overlays froze for seconds. on=False: normal again (1.45.0, the window beside the core while a game is in front)."""
        try:
            k = cls.kernel32
            k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            return bool(k.SetPriorityClass(wintypes.HANDLE(-1), 0x8000 if on else 0x20))   # ABOVE_NORMAL / NORMAL
        except Exception:
            return False

    @classmethod
    def power_saver(cls):
        """Is Windows' battery saver on right now? (one cheap call)"""
        try:
            st = (ctypes.c_ubyte * 12)()            # SYSTEM_POWER_STATUS; byte 3 = SystemStatusFlag
            return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st))) and st[3] == 1
        except Exception:
            return False

    @classmethod
    def energy_saver(cls):
        """Windows 11's Energy saver: True / False, None = not known (older Windows). It can stay on with the charger in, and then holds
        the processor back (measured: 2.8 instead of 3.9 GHz in the same game); power_saver() above does not see that."""
        class Subscribe(ctypes.Structure):
            _fields_ = [("call", ctypes.c_void_p), ("context", ctypes.c_void_p)]
        found, answered = [], threading.Event()

        def said(_context, _kind, setting):         # POWERBROADCAST_SETTING: which one (16 bytes), length, value; comes at once with today's value
            if setting:
                found.append(int.from_bytes(ctypes.string_at(setting, 24)[20:24], "little"))
                answered.set()
            return 0
        try:
            pp = ctypes.WinDLL("powrprof")
            call = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p)(said)
            which = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("550e8400-e29b-41d4-a716-446655440000").bytes_le)      # GUID_ENERGY_SAVER_STATUS
            ask, handle = Subscribe(ctypes.cast(call, ctypes.c_void_p), None), ctypes.c_void_p()
            pp.PowerSettingUnregisterNotification.argtypes = [ctypes.c_void_p]
            if pp.PowerSettingRegisterNotification(ctypes.byref(which), 2, ctypes.byref(ask), ctypes.byref(handle)):
                return None
            answered.wait(0.5)
            pp.PowerSettingUnregisterNotification(handle)      # (waits for a call that still runs)
            return found[-1] > 0 if found else None            # 0 off, 1 standard, 2 high savings
        except Exception:
            return None

    @classmethod
    def memory_mb(cls):
        """Lmonitor's working set in MB (cheap to read; Task Manager shows a bit less)."""
        try:
            return psutil.Process().memory_info().rss / 2 ** 20
        except Exception:
            return None

    @classmethod
    def trim_memory(cls):
        """Give RAM that is not used right now back to Windows (window closed to the tray).
        After the main window was drawn once the graphics driver, Qt and the sensor library
        keep ~250 MB in RAM that nothing touches while only the tray / overlays run. Windows
        moves it out and brings back only the pages that are used again (overlays need about
        20-30 MB). Nothing is lost; opening the window loads the rest again."""
        try:
            import gc
            gc.collect()
            ps = ctypes.WinDLL("psapi")
            ps.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
            ps.EmptyWorkingSet.restype = wintypes.BOOL
            return bool(ps.EmptyWorkingSet(wintypes.HANDLE(-1)))
        except Exception:
            return False

    class _Region(ctypes.Structure):             # MEMORY_BASIC_INFORMATION (64-bit). Made once: ctypes never forgets a type it saw
        _fields_ = [("base", ctypes.c_uint64), ("alloc", ctypes.c_uint64), ("alloc_prot", wintypes.DWORD), ("part", wintypes.DWORD),
                    ("size", ctypes.c_uint64), ("state", wintypes.DWORD), ("prot", wintypes.DWORD), ("type", wintypes.DWORD), ("pad", wintypes.DWORD)]

    @classmethod
    def release_fonts(cls):
        """Give the pages of font files back to Windows (1.44.0). -> MB of the files looked at.
        With the first letter its own typeface does not have (every Persian one), Qt opens all fonts of Windows to look for it.
        In the installed app they stood in RAM whole: 385 of 840 MB, nearly all of it Chinese, Japanese and Korean fonts nobody
        needs. They are read-only files: VirtualUnlock on pages that are not locked only takes them out of the working set, and a
        page that is used again comes back at once. Nothing else of Lmonitor's memory is touched. Call it off the UI thread."""
        total = 0
        try:
            k, ps = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")          # own copies: the types stay here
            k.VirtualQuery.argtypes, k.VirtualQuery.restype = [ctypes.c_uint64, ctypes.POINTER(cls._Region), ctypes.c_size_t], ctypes.c_size_t
            k.VirtualUnlock.argtypes = [ctypes.c_uint64, ctypes.c_size_t]
            ps.GetMappedFileNameW.argtypes = [wintypes.HANDLE, ctypes.c_uint64, wintypes.LPWSTR, wintypes.DWORD]
            me, r, at, name = wintypes.HANDLE(-1), cls._Region(), 0, ctypes.create_unicode_buffer(520)
            while k.VirtualQuery(at, ctypes.byref(r), ctypes.sizeof(r)):
                if (r.state == 0x1000 and r.type == 0x40000 and r.prot == 0x02 and r.size >= 0x10000          # committed, a mapped file, read-only
                        and ps.GetMappedFileNameW(me, r.base, name, 520) and name.value.lower().endswith((".ttf", ".ttc", ".otf"))):
                    k.VirtualUnlock(r.base, r.size)
                    total += r.size
                at = r.base + r.size
        except Exception:
            pass
        return total / 2 ** 20

    @classmethod
    def click_through_hwnd(cls, h, on):
        """Mouse clicks pass through this window (on) or reach it (off)."""
        u = cls.user32
        ex = u.GetWindowLongW(h, -20)                 # GWL_EXSTYLE
        new = (ex | 0x20) if on else (ex & ~0x20)     # WS_EX_TRANSPARENT
        if new != ex:
            u.SetWindowLongW(h, -20, new)

    @classmethod
    def keep_on_top_hwnd(cls, h):
        cls.user32.SetWindowPos(h, -1, 0, 0, 0, 0, 0x13)

    @classmethod
    def front_hides(cls, h):
        """Is the program in front "always on top" too, and does it lie over the whole window h? (full-screen benchmarks such as
        FurMark put themselves above every overlay when they start). Cheap: two windows are looked at."""
        try:
            u = cls.user32
            u.GetForegroundWindow.restype = wintypes.HWND
            u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            f = u.GetForegroundWindow()
            if not f or f == h or not u.GetWindowLongW(f, -20) & 0x8:          # GWL_EXSTYLE, WS_EX_TOPMOST
                return False
            a, b = wintypes.RECT(), wintypes.RECT()
            return bool(u.GetWindowRect(f, ctypes.byref(a)) and u.GetWindowRect(h, ctypes.byref(b))
                        and a.left <= b.left and a.top <= b.top and a.right >= b.right and a.bottom >= b.bottom)
        except Exception:
            return False

    @classmethod
    def covered(cls, h):
        """Is a visible window of another program above this one and over it? Then (and only
        then) the overlay is put on top again - changing the order of windows every 5 s
        while a game runs made Windows re-arrange the screen for nothing."""
        try:
            u = cls.user32
            u.GetWindow.restype = wintypes.HWND
            u.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
            mine = wintypes.RECT()
            if not u.GetWindowRect(h, ctypes.byref(mine)):
                return True
            me = os.getpid()
            w, n = u.GetWindow(h, 3), 0                       # GW_HWNDPREV: the window above
            while w and n < 400:
                n += 1
                if u.IsWindowVisible(w):
                    pid = wintypes.DWORD()
                    u.GetWindowThreadProcessId(w, ctypes.byref(pid))
                    r = wintypes.RECT()
                    if pid.value != me and u.GetWindowRect(w, ctypes.byref(r)) and \
                            r.left < mine.right and r.right > mine.left and r.top < mine.bottom and r.bottom > mine.top:
                        return True
                w = u.GetWindow(w, 3)
            return False
        except Exception:
            return True




# =============================================================== LibreHardwareMonitor
HW_LOCK = threading.RLock()   # one thread at a time talks to the sensor library


def hw_locked(fn):
    """Sensor reads run on a worker thread too: never two at once."""
    @functools.wraps(fn)
    def run(*a, **k):
        with HW_LOCK:
            return fn(*a, **k)
    return run


class LibreHardwareHost:
    """Loads the DLL once and finds the CPU / GPU sensors we need."""

    def __init__(self):
        self.computer = None  # keep a reference so it is not garbage collected
        self.cpu_hw = None
        self.cpu_name = ""
        self.cpu_name_raw = ""
        self.extra_hw = []   # motherboard, drives, battery... (loaded on demand)
        self.board_name = ""
        self._extras_on = False
        self.cpu_temp = self.cpu_power = None
        self.cpu_clocks = []
        self.gpu_hw = None   # AMD / Intel GPU, or NVIDIA when NVML has gaps
        self.gpu_type = ""
        self.gpu = {}        # role -> sensor
        # 1.29.0: opened on its own thread. Opening it (.NET, the driver, every CPU / GPU sensor)
        # took ~0.55 s on the window's thread before the window could appear; until it is open
        # every reader sees "not loaded yet" - the same state as anti-cheat safe mode.
        self.loading = True
        self.needed = threading.Event()
        # 1.45.0: a card that NVIDIA's driver reads itself is left out of the library (23 MB, and never asked): GpuReader says so, or calls add_gpu() later
        self.gpu_wanted, self.gpu_known = True, threading.Event()
        if getattr(LibreHardwareHost, "SYNC", False):
            self._open_now()
        else:
            threading.Thread(target=self._open_now, name="sensor library open", daemon=True).start()

    SYNC = False            # tests: open on the calling thread

    loading, gpu_wanted, gpu_known, needed = False, True, None, threading.Event()
    LATER = 5.0             # s
    spare = staticmethod(lambda: False)

    def _open_now(self):
        # 1.45.0, the window beside the core: opening the library takes 0.7 s of processor time, just while the window is being made. The core has the
        # processor's readings (CpuReader.read takes them), so the library comes when the page stands, or as soon as somebody needs it - and where it
        # has nothing for Home that is not read without it (spare), only then: it takes 30 MB.
        began = time.monotonic()
        while core.WINDOW and core.processor() and not self.needed.wait(.5):
            if time.monotonic() - began > self.LATER and not (core.processor() or (None,))[0]:
                break                       # (no temperature from the core either: the library may say why)
            if time.monotonic() - began > self.LATER and not self.spare():
                break
        try:
            with HW_LOCK:
                if not self.suspended:
                    with WinApi.first():
                        self._open()
        except Exception:
            Logger.error("init LibreHardwareMonitor")
        finally:
            self.loading = False

    # ---- small helpers
    @staticmethod
    def find_sensor(hw, kind, prefer=(), avoid=()):
        """First sensor of a type; preferred names win, avoided names lose."""
        ok = [x for x in hw.Sensors if x.SensorType.ToString() == kind]
        good = [x for x in ok if not any(a in x.Name for a in avoid)]
        for x in good:
            if any(w in x.Name for w in prefer):
                return x
        return (good or ok or [None])[0]

    @staticmethod
    def named(hw, names):
        for n in names:
            for x in hw.Sensors:
                if x.Name == n:
                    return x
        return None

    @staticmethod
    def value(sensor):
        """Sensor value as float, or None."""
        if sensor is None:
            return None
        try:
            v = sensor.Value
        except Exception:
            return None
        return None if v is None else float(v)

    @staticmethod
    def positive(v):
        return v if v is not None and v > 0 else None  # 0 = not readable

    # ---- start-up
    def _open(self):
        import clr          # .NET (~0.2 s to load): only here, on the sensor library's own thread
        clr.AddReference(Paths.LHM_DLL)
        from LibreHardwareMonitor.Hardware import Computer
        self.computer = Computer()
        # The library looks for Intel graphics only when the processor is on already. Beside an AMD / NVIDIA card nobody reads
        # those, and their driver takes 28 MB: so the graphics card first, then the processor (1.44.0).
        if self.gpu_known is not None and not self.SYNC:
            self.gpu_known.wait(3)
        self.computer.IsGpuEnabled = self.gpu_wanted
        self.computer.Open()
        self.computer.IsCpuEnabled = True
        if self.gpu_wanted and not any(hw.HardwareType.ToString().startswith("Gpu") for hw in self.computer.Hardware):
            self.computer.IsGpuEnabled = False           # only Intel graphics, or none: look again, now with the processor on
            self.computer.IsGpuEnabled = True
        for hw in self.computer.Hardware:
            kind = hw.HardwareType.ToString()
            if kind == "Cpu" and self.cpu_hw is None:
                self._map_cpu(hw)
        self._find_gpu()

    def _find_gpu(self):
        for hw in self.computer.Hardware:
            kind = hw.HardwareType.ToString()
            if kind.startswith("Gpu"):  # prefer a discrete GPU over Intel iGPU
                if self.gpu_hw is None or (self.gpu_type.endswith("Intel")
                                           and not kind.endswith("Intel")):
                    self.gpu_hw, self.gpu_type = hw, kind
        if self.gpu_hw is not None:
            self._map_gpu(self.gpu_hw)

    def add_gpu(self):
        """NVIDIA's driver does not give everything: the library reads the card too, from now on (on a thread of its own)."""
        if self.gpu_wanted:
            return
        self.gpu_wanted = True

        def work():
            try:
                with HW_LOCK:
                    if self.computer is not None:
                        self.computer.IsGpuEnabled = True
                        self._find_gpu()
            except Exception:
                Logger.error("gpu sensor library")
        self.needed.set()
        threading.Thread(target=work, name="sensor library card", daemon=True).start()

    ROOM = " Distance to TjMax"
    cpu_room = None

    def heat_limit(self):
        """The temperature at which the processor holds itself back (°C), as it tells it; None = it does not say. Never guessed."""
        try:
            a, b = (self.value(x) for x in self.cpu_room or (None, None))
        except Exception:
            return None
        v = None if a is None or b is None else a + b
        return round(v) if v is not None and 60 <= v <= 125 else None

    def _map_cpu(self, hw):
        self.cpu_hw = hw
        self.cpu_name_raw = str(hw.Name)
        self.cpu_name = self.cpu_name_raw.lower()
        hw.Update()
        pkg = other = None
        core_clocks, any_clocks = [], []
        for x in hw.Sensors:
            st, nm = x.SensorType.ToString(), x.Name
            if st == "Temperature":
                if "Package" in nm or "Tctl" in nm:
                    if pkg is None:
                        pkg = x
                elif other is None:
                    other = x
            elif st == "Power" and "Package" in nm:
                if self.cpu_power is None:
                    self.cpu_power = x
            elif st == "Clock" and "Core" in nm:
                any_clocks.append(x)
                if not any(w in nm for w in ("Effective", "Average", "Max")):
                    core_clocks.append(x)
        self.cpu_temp = pkg if pkg is not None else other
        # a core's temperature and how far it is from the processor's own limit (Intel tells it): together they are that limit
        by = {x.Name: x for x in hw.Sensors if x.SensorType.ToString() == "Temperature"}
        self.cpu_room = next(((by[n[:-len(self.ROOM)]], x) for n, x in by.items() if n.endswith(self.ROOM) and n[:-len(self.ROOM)] in by), None)
        self.cpu_clocks = core_clocks or any_clocks

    def _map_gpu(self, hw):
        hw.Update()
        f = self.find_sensor
        self.gpu["use"] = f(hw, "Load", ("GPU Core", "Core"),
                            ("Memory", "Video", "Bus"))
        self.gpu["temp"] = f(hw, "Temperature", ("GPU Core", "Core"),
                             ("Hot Spot", "Memory", "VR", "Junction"))
        # 1.30.0: the hot spot (the hottest point of the chip), when the card reports one
        self.gpu["hot"] = self.named(hw, ("GPU Hot Spot", "Hot Spot", "GPU Hotspot"))
        self.gpu["pw"] = f(hw, "Power", ("Package", "Core"))
        self.gpu["clk"] = f(hw, "Clock", ("Core",), ("Memory",))
        self.gpu["mem_used"] = self.named(
            hw, ("GPU Memory Used", "D3D Dedicated Memory Used"))
        self.gpu["mem_total"] = self.named(
            hw, ("GPU Memory Total", "D3D Dedicated Memory Total"))
        self.gpu["mem_free"] = self.named(hw, ("GPU Memory Free",))

    suspended = False

    @hw_locked
    def suspend(self):
        """Close the sensor library (and with it the PawnIO driver handle). CPU temperature,
        power and clock then read as "not available" until resume()."""
        if self.suspended:
            return
        self.suspended = True
        c, self.computer = self.computer, None
        self.cpu_hw = self.cpu_temp = self.cpu_power = self.gpu_hw = self.cpu_room = None
        self.cpu_clocks, self.gpu, self.extra_hw, self._extras_on = [], {}, [], False
        try:
            if c is not None:
                c.Close()
        except Exception:
            Logger.error("sensor library close")

    @hw_locked
    def resume(self):
        if not self.suspended:
            return
        self.suspended = False
        if self.loading:                    # it was never open: _open_now does that
            return
        try:
            with WinApi.first():
                self._open()
        except Exception:
            Logger.error("sensor library reopen")

    def enable_extras(self, soon=True):
        """Load motherboard / drive / battery sensors (first time only).

        Done on demand, so start-up stays as fast as before and nothing
        extra runs unless the Hardware page asks for it. The Hardware page calls this on
        the window's thread every second: after the first time it returns at once, without
        waiting for the sensor lock (a CPU sensor update holds it ~0.5 s under full load).
        soon: a page that shows them is open; False: they may come when the library is there.
        """
        if soon:
            self.needed.set()
        if self._extras_on or self.computer is None or self.suspended:
            return
        with HW_LOCK:
            self._enable_extras()

    def _enable_extras(self):
        if self._extras_on or self.computer is None or self.suspended:
            return
        self._extras_on = True
        c = self.computer
        # IsPsuEnabled: power supplies that report themselves over USB (Corsair HXi / RMi / AXi,
        # MSI MEG Ai): their model and readings. Others cannot be read by any program.
        for flag in ("IsMotherboardEnabled", "IsStorageEnabled",
                     "IsControllerEnabled", "IsBatteryEnabled", "IsPsuEnabled"):
            try:
                setattr(c, flag, True)
            except Exception:
                pass  # this LibreHardwareMonitor build does not know it
        try:
            flat = []

            def walk(hw):
                flat.append(hw)
                for sub in hw.SubHardware:
                    walk(sub)
            for hw in c.Hardware:
                kind = hw.HardwareType.ToString()
                if kind != "Cpu" and not kind.startswith("Gpu"):
                    walk(hw)
            self.extra_hw = flat
            for hw in flat:
                if hw.HardwareType.ToString() == "Motherboard":
                    self.board_name = str(hw.Name)
                    break
        except Exception:
            Logger.error("enable extra sensors")

# =============================================================== Slow readings
