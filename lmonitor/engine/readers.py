"""Lmonitor engine - CPU / GPU / memory readers, RivaTuner, autostart, processes, safe mode, child jobs.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import atexit
import ctypes
import os
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes
import psutil
try:
    import pynvml
except Exception:
    pynvml = None
from lmonitor import core
from lmonitor.engine.base import Hud, Logger, OEM, Paths, sys32
from lmonitor.engine.winapi import HW_LOCK, WinApi


class BackgroundReader:
    """Runs a slow reading on its own thread and lets everyone else use the last result.

    Why: some readings take a few milliseconds on an idle PC but up to a second when
    every CPU core is busy (a game starting, a benchmark) - measured on the author's
    laptop: network adapter state 6 -> 700 ms, CPU sensors 2 -> 450 ms, network counters
    5 -> 145 ms. Done inline they held up the overlay and every chart ("everything
    freezes"). Now the thread that feeds the overlay never waits for them: it asks
    (poke) and takes the newest values there are.

    The thread runs only while somebody keeps asking; IDLE seconds after the last poke
    it ends. SYNC = True (tests) reads inline instead, at most once per period."""
    IDLE = 30.0                 # seconds without a poke before the thread ends
    SYNC = False
    stopped = False             # set once at exit: no reader starts or runs again
    resting = False             # the screen is off and nothing needs a reading (qt/screenpower.py): the threads end, a later poke starts them again

    def __init__(self, fn, period=1.0, name="reader"):
        self.fn, self.period, self.name = fn, float(period), name
        self.runs = 0
        self._asked = self._last = self._fast_until = 0.0
        self.ok_at = 0.0            # last run that did not fail
        self._started = 0.0         # when the thread (re)started
        self._fast = None
        self._thread = None
        self._lock = threading.Lock()

    def _run_once(self):
        if BackgroundReader.stopped:
            return
        try:
            self.fn()
            self.ok_at = time.monotonic()
        except Exception:
            if not BackgroundReader.stopped:     # the sensor library is being closed: expected
                Logger.error(self.name)
        self.runs += 1
        self._last = time.monotonic()

    STALE = 10.0                # s without a good reading while it should have run

    def stale(self, now=None):
        """The reading stopped working: the thread runs (or was asked) but nothing good
        came for STALE seconds. The values it left behind must not be shown as live."""
        if self.SYNC or not self.runs:
            return False
        now = time.monotonic() if now is None else now
        limit = max(self.STALE, self.period * 4)
        return now - self.ok_at > limit and now - self._started > limit

    def _period(self, now):
        return self._fast if (self._fast and now < self._fast_until) else self.period

    def poke(self, fast=None):
        """Somebody needs this reading. fast: wanted this often (seconds) for a moment."""
        now = time.monotonic()
        self._asked = now
        if fast:
            self._fast, self._fast_until = float(fast), now + 2.0
        if self.SYNC or self.runs == 0:              # the very first values: right away
            with self._lock:
                if self.runs == 0 or (self.SYNC and now - self._last >= self._period(now) * 0.8):
                    self._run_once()
            if self.SYNC:
                return
        t = self._thread
        if BackgroundReader.stopped:
            return
        if t is None or not t.is_alive():
            with self._lock:
                t = self._thread
                if t is None or not t.is_alive():
                    self._started = time.monotonic()
                    self._thread = threading.Thread(target=self._loop, name=self.name, daemon=True)
                    self._thread.start()

    def _loop(self):
        while not BackgroundReader.stopped:
            now = time.monotonic()
            if BackgroundReader.resting or now - self._asked > self.IDLE:
                with self._lock:                     # nobody asks any more: end (poke starts it again)
                    if BackgroundReader.resting or time.monotonic() - self._asked > self.IDLE:
                        self._thread = None
                        return
            wait = self._period(now) - (now - self._last)
            if wait > 0:
                time.sleep(min(wait, 0.25))
                continue
            self._run_once()


# =============================================================== CPU
class CpuReader:
    GAME_PERIOD = 2.0               # seconds between updates while a game runs (see Backend.sample)
    stale = False                   # the sensor thread stopped answering (see BackgroundReader)

    def __init__(self, host):
        self.host = host
        self.seen = False  # True once a CPU temperature/power was read
        self._load = None
        # the sensor library visits every CPU core in turn, which gets very slow when
        # all cores are busy: done on its own thread
        self._bg = BackgroundReader(self._update, 1.0, "cpu sensors")

    @property
    def name(self):
        return self.host.cpu_name

    @property
    def available(self):
        return self.host.cpu_hw is not None

    def usage(self):
        """CPU usage in % since the last call (its own counters)."""
        if self._load is None:
            from lmonitor.engine.telemetry import CpuLoad  # a later part: imported when used
            self._load = CpuLoad()
        return self._load.read()

    def _update(self):
        with HW_LOCK:
            hw = self.host.cpu_hw
            if hw is not None:
                with WinApi.first():
                    hw.Update()

    def read(self, want_t, want_p, want_c):
        """-> (temp C, power W, clock MHz, clock_is_approximate). Never waits for the
        sensor library: the values are the ones of its last update (about 1 s old)."""
        h = self.host
        t = p = c = None
        approx = False
        self.stale = False
        if h.cpu_hw is not None:
            self._bg.poke()
            self.stale = self._bg.stale()
        if h.cpu_hw is not None and not self.stale:
            try:
                if want_t:
                    t = h.positive(h.value(h.cpu_temp))
                if want_p:
                    p = h.positive(h.value(h.cpu_power))
                if want_c:
                    vals = [v for v in map(h.value, list(h.cpu_clocks)) if v]
                    c = sum(vals) / len(vals) if vals else None
            except Exception:                        # the library was just closed (safe mode)
                t = p = c = None
        if h.cpu_hw is None and getattr(h, "loading", False):      # the library is not open yet: the core beside the window knows them
            ct, cp, cc = core.processor() or (None, None, None)
            t, p, c = ct if want_t else None, cp if want_p else None, cc if want_c else None
        if t is not None or p is not None:
            self.seen = True
        if want_c and c is None:  # no sensor: use what Windows reports
            try:
                f = psutil.cpu_freq()
                if f and f.current:
                    c, approx = float(f.current), True
            except Exception:
                pass
        return t, p, c, approx


# =============================================================== GPU
class GpuReader:
    def __init__(self, host):
        self.host = host
        self.handle = None
        self.available = False  # NVIDIA + NVML working
        self.name = ""
        self.errors = {}        # NVML function -> last error (for the report)
        if pynvml is not None:
            try:
                pynvml.nvmlInit()
                self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                n = pynvml.nvmlDeviceGetName(self.handle)
                self.name = (n.decode() if isinstance(n, bytes) else str(n)).lower()
                self.available = True
                atexit.register(lambda: pynvml.nvmlShutdown())
            except Exception as e:
                # no NVIDIA card or driver: normal on an AMD / Intel PC, no fault to report (1.45.0; before, everybody there was offered an error report)
                if type(e).__name__ in ("NVMLError_LibraryNotFound", "NVMLError_DriverNotLoaded", "NVMLError_GpuNotFound", "NVMLError_NotFound"):
                    Logger.note("graphics card", "no NVIDIA driver here")
                else:
                    Logger.error("init NVML")
        if hasattr(host, "gpu_known"):
            host.gpu_wanted = not self.available
            if not self.available:
                host.needed.set()           # this card is read through the sensor library: at once
            host.gpu_known.set()

    def _q(self, fn, *args):
        try:
            return fn(self.handle, *args)
        except Exception as e:
            self.errors[fn.__name__] = repr(e)[:90]
            return None

    hot_c = None            # NVIDIA: the hot spot read with the NVML reading (nvhot)

    def hot(self):
        """GPU hot spot temperature in °C, or None (the card / driver does not report it). NVIDIA:
        from the driver (NVAPI); AMD and others: the sensor library's "GPU Hot Spot"."""
        if self.available:
            self._reader().poke()
            return None if self._bg.stale() else self.hot_c
        h = self.host
        try:
            return h.positive(h.value(h.gpu.get("hot"))) if h.gpu_hw is not None else None
        except Exception:
            return None

    def fan(self):
        """GPU fan speed in % (NVIDIA only), else None. From the last background reading."""
        if not self.available:
            return None
        self._reader().poke()
        return None if self._bg.stale() else self._cache[5]

    def heat_limit(self):
        """The temperature the card holds itself at (°C), as its driver tells it (NVIDIA); None = not told. Never guessed."""
        k = getattr(pynvml, "NVML_TEMPERATURE_THRESHOLD_GPS_CURR", None) if self.available else None
        v = self._q(pynvml.nvmlDeviceGetTemperatureThreshold, k) if k is not None else None
        return int(v) if v and 60 <= v <= 110 else None

    def vendor(self):
        """"nvidia", "amd" or "other" (drives the window's accent color)."""
        if self.available:
            return "nvidia"
        t = self.host.gpu_type
        if t.endswith("Nvidia"):
            return "nvidia"
        if t.endswith("Amd"):
            return "amd"
        return "other"

    def display_name(self):
        if self.name:
            return self.name
        hw = self.host.gpu_hw
        try:
            return str(hw.Name).lower() if hw is not None else ""
        except Exception:
            return ""

    # ---- readings: taken on a background thread (see BackgroundReader); read() and
    # fan() return the newest ones without waiting for the driver
    _bg = None
    _cache = (None, None, None, None, None, None)     # use, temp, power, clock, mem, fan
    stale = False                                     # see BackgroundReader.stale
    thermal = None          # NVIDIA: the clock is held down because of heat (None = unknown)
    THERMAL_BITS = 0x20 | 0x40                        # SW / HW thermal slowdown (NVML)
    power_limit = None      # NVIDIA: the clock is held down by the power limit (None = unknown)
    POWER_BITS = 0x04 | 0x80                          # SW power cap / HW power brake (NVML)
    _gaps = 0
    _lhm = False                                      # the sensor library is needed too
    fan_rpms = ()                                     # NVIDIA: each fan's RPM (NVML), () = none reported

    def _nvml_fan_rpms(self):
        """Each fan's speed in RPM straight from the driver (one cheap call per fan), or ()."""
        nv = pynvml
        fn = getattr(nv, "nvmlDeviceGetNumFans", None)
        n = self._q(fn) if fn is not None else None
        if not n:
            return ()
        out = []
        try:
            get = nv._nvmlGetFunctionPointer("nvmlDeviceGetFanSpeedRPM")
            for i in range(int(n)):
                info = nv.c_nvmlFanSpeedInfo_t()
                info.version, info.fan = nv.nvmlFanSpeedInfo_v1, i
                if get(self.handle, ctypes.byref(info)) == 0:
                    out.append(int(info.speed))
        except Exception as e:
            self.errors["fan rpm"] = repr(e)[:90]
        return tuple(out)

    def _reader(self):
        if self._bg is None:
            self._bg = BackgroundReader(self._poll, 1.0, "gpu sensors")
        return self._bg

    REINIT_AFTER, REINIT_EVERY = 5, 30.0        # readings in a row with nothing; s between two tries
    _empty, _reinit_t = 0, -1e9

    def _recover(self):
        """Not one value came several times in a row: the graphics driver was updated or restarted, and
        the old connection never works again. Connect anew (before: N/A until Lmonitor was restarted)."""
        now = time.monotonic()
        if self._empty < self.REINIT_AFTER or now - self._reinit_t < self.REINIT_EVERY:
            return
        self._reinit_t = now
        try:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
            pynvml.nvmlInit()
            self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            from lmonitor.hardware import nvhot
            getattr(nvhot, "reset", lambda: None)()
            Logger.note("gpu", "connected to the graphics driver again")
        except Exception as e:
            self.errors["reconnect"] = repr(e)[:90]

    def _poll(self):
        use = temp = pw = clk = mem = fan = None
        if self.available:  # NVIDIA: NVML
            nv = pynvml
            u = self._q(nv.nvmlDeviceGetUtilizationRates)
            use = u.gpu if u is not None else None
            temp = self._q(nv.nvmlDeviceGetTemperature, nv.NVML_TEMPERATURE_GPU)
            w = self._q(nv.nvmlDeviceGetPowerUsage)
            pw = w / 1000 if w is not None else None
            clk = self._q(nv.nvmlDeviceGetClockInfo, nv.NVML_CLOCK_GRAPHICS)
            # v2 leaves out the memory the driver reserves for itself (about 240 MB
            # on an 8 GB card), which is what nvidia-smi and Task Manager report
            v2 = getattr(nv, "nvmlMemory_v2", None)
            m = self._q(nv.nvmlDeviceGetMemoryInfo, v2) if v2 is not None else None
            if m is None:
                m = self._q(nv.nvmlDeviceGetMemoryInfo)
            if m is not None and m.total:
                mem = (m.used / 1024**3, m.total / 1024**3)
            fn = getattr(nv, "nvmlDeviceGetFanSpeed", None)
            fan = self._q(fn) if fn is not None else None
            self.fan_rpms = self._nvml_fan_rpms()
            # 1.30.0: the hot spot - NVML has none; NVAPI gives it in one cheap call (~0.3 ms)
            try:
                from lmonitor.hardware import nvhot
                self.hot_c = nvhot.hot_spot()
            except Exception:
                self.hot_c = None
            # the driver's own answer to "is the clock held down because of heat?"
            # (software or hardware thermal slowdown); None when the driver does not say
            fn = (getattr(nv, "nvmlDeviceGetCurrentClocksEventReasons", None)
                  or getattr(nv, "nvmlDeviceGetCurrentClocksThrottleReasons", None))
            r = self._q(fn) if fn is not None else None
            self.thermal = None if r is None else bool(int(r) & self.THERMAL_BITS)
            self.power_limit = None if r is None else bool(int(r) & self.POWER_BITS)
            self._empty = self._empty + 1 if use is None and temp is None and mem is None else 0
            if self._empty:
                self._recover()
        self._cache = (use, temp, pw, clk, mem, fan)
        if self._lhm:       # AMD / Intel, or what NVML could not read: the sensor library
            with HW_LOCK:
                hw = self.host.gpu_hw
                if hw is not None:
                    hw.Update()

    def read(self, want, nvml_only=False):
        """(usage %, temp C, power W, clock MHz, (used GB, total GB)).

        `want` is the {key: visible} dict; None means unknown. nvml_only: never use the
        (slower) sensor library, and read 4 times a second for a moment (real-time charts).
        The values are at most one reading old; this call never waits for the driver."""
        use = temp = pw = clk = mem = None
        self._reader().poke(Hud.REALTIME_PERIOD if nvml_only else None)
        # the driver stopped answering: what is left in the cache is old - not shown as live
        self.stale = self._bg.stale()
        if self.available and not self.stale:
            u, t, p, c, m, _fan = self._cache
            use = u if want["g_use"] else None
            temp = t if want["g_temp"] else None
            pw = p if want["g_pow"] else None
            clk = c if want["g_clk"] else None
            mem = m if want["g_mem"] else None
        h = self.host
        if self.available and h.gpu_hw is None and not getattr(h, "gpu_wanted", True):       # what the driver leaves out for a while: the library may know it
            lost = not self.stale and self._bg.runs > 3 and (use is None and want["g_use"] or temp is None and want["g_temp"] or pw is None and want["g_pow"]
                                                             or clk is None and want["g_clk"] or mem is None and want["g_mem"])
            self._gaps = self._gaps + 1 if lost else 0
            if self._gaps > 5:
                h.add_gpu()
        if h.gpu_hw is not None and not (nvml_only and self.available):
            gaps = ((want["g_use"] and use is None)
                    or (want["g_temp"] and temp is None)
                    or (want["g_pow"] and pw is None)
                    or (want["g_clk"] and clk is None)
                    or (want["g_mem"] and mem is None))
            if gaps:
                if not self._lhm:                 # first time: the library is read from now on
                    self._lhm = True
                    try:
                        with HW_LOCK:
                            h.gpu_hw.Update()
                    except Exception:
                        Logger.error("gpu sensor library")
                try:
                    g, val, pos = h.gpu, h.value, h.positive
                    if want["g_use"] and use is None:
                        use = val(g.get("use"))
                    if want["g_temp"] and temp is None:
                        temp = pos(val(g.get("temp")))
                    if want["g_pow"] and pw is None:
                        pw = pos(val(g.get("pw")))
                    if want["g_clk"] and clk is None:
                        clk = pos(val(g.get("clk")))
                    if want["g_mem"] and mem is None:
                        used, total = val(g.get("mem_used")), val(g.get("mem_total"))
                        free = val(g.get("mem_free"))
                        if total is None and used is not None and free is not None:
                            total = used + free
                        if used is not None and total:
                            k = 1 / 1024 if total < 1e5 else 1 / 1024**3  # MB / bytes
                            mem = (used * k, total * k)
                except Exception:                 # the library was just closed (safe mode)
                    pass
        return use, temp, pw, clk, mem


# =============================================================== Memory
class MemoryReader:
    @staticmethod
    def ram():
        return psutil.virtual_memory()

    @staticmethod
    def swap():
        return psutil.swap_memory()


# =============================================================== RivaTuner (MSI Afterburner)
class RivaTuner:
    """MSI Afterburner's in-game overlay is drawn by RivaTuner Statistics Server (RTSS).
    RTSS hooks every program that draws with DirectX - Lmonitor's own windows too (the
    window and its overlays are drawn with Direct3D 11). Then RTSS tries to put its
    overlay into Lmonitor's windows as well, and Afterburner's overlay in the game
    misbehaves while Lmonitor is open.

    RTSS itself ships "do not hook this program" profiles for other monitoring tools
    (HWiNFO, FPS Monitor, Discord, Afterburner): a file Profiles/<program>.cfg with
    [Hooking] EnableHooking = 0. This writes the same one-line profile for Lmonitor.exe.
    Nothing else in RTSS is changed; the uninstaller removes the file again."""
    KEYS = (r"SOFTWARE\WOW6432Node\Unwinder\RTSS", r"SOFTWARE\Unwinder\RTSS")
    PROFILE = "[Hooking]\nEnableHooking\t\t= 0\n"

    @classmethod
    def folder(cls):
        """RTSS's install folder, or "" when it is not installed."""
        try:
            import winreg
        except ImportError:
            return ""
        for key in cls.KEYS:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                    d = winreg.QueryValueEx(k, "InstallDir")[0]
                    if d and os.path.isdir(d):
                        return d
            except OSError:
                continue
        return ""

    @classmethod
    def exclude(cls, exe="Lmonitor.exe", folder=None):
        """Make sure RTSS leaves this program alone. -> "excluded" / "already" /
        "no rtss" / an error text."""
        d = cls.folder() if folder is None else folder
        if not d:
            return "no rtss"
        path = os.path.join(d, "Profiles", exe + ".cfg")
        try:
            if os.path.exists(path):
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                if re.search(r"EnableHooking\s*=\s*0", text):
                    return "already"
                # a profile the user made: keep it, only switch hooking off
                if re.search(r"EnableHooking\s*=\s*\d", text):
                    text = re.sub(r"EnableHooking\s*=\s*\d", "EnableHooking\t\t= 0", text)
                elif "[Hooking]" in text:
                    text = text.replace("[Hooking]", "[Hooking]\nEnableHooking\t\t= 0", 1)
                else:
                    text = text.rstrip() + "\n" + cls.PROFILE
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                text = cls.PROFILE
            with open(path, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(text)
            return "excluded"
        except OSError as e:
            return str(e)[:120] or type(e).__name__


# =============================================================== Start with Windows
class Autostart:
    """Start Lmonitor when the user signs in to Windows.

    Lmonitor needs administrator rights, and Windows does not start such programs from
    the usual "Run" list. So this makes a task in Windows' own Task Scheduler ("at log
    on", highest rights, also on battery). Nothing else is changed; switching the option
    off deletes the task. Lmonitor then starts hidden in the tray (--startup)."""
    TASK = "Lmonitor"

    @staticmethod
    def command():
        """(program, arguments) that starts this Lmonitor."""
        if getattr(sys, "frozen", False):
            return sys.executable, "--startup"
        return sys.executable, '-m lmonitor.qt --startup'

    @classmethod
    def xml(cls, user=None, exe=None, args=None, cwd=None):
        from xml.sax.saxutils import escape
        e, a = cls.command()
        exe, args = exe or e, a if args is None else args
        cwd = cwd or (os.path.dirname(exe) if getattr(sys, "frozen", False) else Paths.HERE)
        user = user or (os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")).strip("\\")
        return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Starts Lmonitor when you sign in (made by Lmonitor's "Start with Windows" option).</Description></RegistrationInfo>
  <Triggers><LogonTrigger><Enabled>true</Enabled><UserId>{escape(user)}</UserId><Delay>PT8S</Delay></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>{escape(user)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author"><Exec><Command>{escape(exe)}</Command><Arguments>{escape(args)}</Arguments><WorkingDirectory>{escape(cwd)}</WorkingDirectory></Exec></Actions>
</Task>
"""

    @staticmethod
    def _schtasks(*args):
        r = subprocess.run([sys32("schtasks.exe")] + list(args), capture_output=True, text=True,
                           encoding=OEM, errors="replace", creationflags=0x08000000, timeout=20)
        return r.returncode, (r.stdout + r.stderr).strip()

    @classmethod
    def is_on(cls):
        try:
            return cls._schtasks("/Query", "/TN", cls.TASK)[0] == 0
        except Exception:
            return False

    @classmethod
    def points_here(cls):
        """Does the task start THIS Lmonitor.exe? (False if it is missing or points elsewhere,
        e.g. after the program was installed in another folder.)"""
        try:
            code, out = cls._schtasks("/Query", "/TN", cls.TASK, "/XML")
        except Exception:
            return False
        if code != 0:
            return False
        exe = cls.command()[0]
        return os.path.normcase(exe) in os.path.normcase(out) or exe.lower() in out.lower()

    @classmethod
    def repair(cls, wanted):
        """At every start of the installed program: the user wants Start with Windows but
        the task is gone or points to another program -> make it again (needs admin, which
        the installed Lmonitor has). Never from a source copy (it would take the task away
        from the installed one). -> (on, error)"""
        on = cls.is_on()
        if not wanted or not getattr(sys, "frozen", False) or not WinApi.is_admin():
            return on, ""
        if on and cls.points_here():
            return True, ""
        Logger.note("autostart", "the Windows task was %s - made again" % ("pointing elsewhere" if on else "missing"))
        err = cls.set(True)
        return cls.is_on(), err

    @classmethod
    def set(cls, on):
        """-> "" when done, else a short reason."""
        try:
            if not on:
                if not cls.is_on():
                    return ""
                code, out = cls._schtasks("/Delete", "/TN", cls.TASK, "/F")
                return "" if code == 0 else (out or "Windows refused")[-200:]
            import tempfile
            path = os.path.join(tempfile.gettempdir(), "lmonitor_task.xml")
            with open(path, "w", encoding="utf-16") as f:
                f.write(cls.xml())
            try:
                code, out = cls._schtasks("/Create", "/TN", cls.TASK, "/XML", path, "/F")
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
            if code == 0:
                return ""
            if not WinApi.is_admin():
                return "Administrator rights are needed. Open Lmonitor the usual way and try again."
            return (out or "Windows refused")[-200:]
        except Exception as e:
            Logger.error("autostart")
            if isinstance(e, subprocess.TimeoutExpired):
                return "Windows did not answer in time"
            return str(e)[:200] or type(e).__name__


# =============================================================== Program list
class _ProcEntry(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("parent", wintypes.DWORD), ("prio", ctypes.c_long), ("flags", wintypes.DWORD),
                ("exe", ctypes.c_wchar * 260)]


def process_names():
    """Names of the running programs (Toolhelp snapshot through ctypes: other threads
    keep running while Windows answers, unlike psutil.process_iter)."""
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k.CreateToolhelp32Snapshot(0x2, 0)            # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    names = []
    try:
        e = _ProcEntry()
        e.size = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            names.append(e.exe)
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return names


def process_usage(private=False):
    """Every running program in ONE Windows call (NtQuerySystemInformation): {pid: (name,
    CPU time in 100 ns, working set bytes)}. A few milliseconds - asking each program on its
    own (psutil) took ~700 ms of CPU for 270 programs, every 10 s during a game, and held up
    Lmonitor's other threads (a felt stutter). Empty dict when Windows says no.
    private: one more value, the memory that is only its own (what Task Manager shows)."""
    nt = ctypes.WinDLL("ntdll")
    nt.NtQuerySystemInformation.argtypes = [wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG,
                                            ctypes.POINTER(wintypes.ULONG)]
    nt.NtQuerySystemInformation.restype = ctypes.c_long
    size = 1 << 19
    for _ in range(6):
        buf = ctypes.create_string_buffer(size)
        need = wintypes.ULONG(0)
        st = nt.NtQuerySystemInformation(5, buf, size, ctypes.byref(need))     # SystemProcessInformation
        if st == 0:
            break
        if (st & 0xFFFFFFFF) != 0xC0000004:                                    # not "buffer too small"
            return {}
        size = max(size * 2, need.value + 65536)
    else:
        return {}
    base = ctypes.addressof(buf)
    out, off = {}, 0
    u64 = lambda o: ctypes.c_uint64.from_buffer(buf, o).value
    while True:
        nxt = ctypes.c_uint32.from_buffer(buf, off).value
        user, kern = u64(off + 40), u64(off + 48)
        ln = ctypes.c_uint16.from_buffer(buf, off + 56).value
        ptr = u64(off + 64)
        pid = u64(off + 80)
        ws = u64(off + 144)
        io = u64(off + 232) + u64(off + 240)              # bytes read + written (all devices)
        name = ""
        if ptr and ln and base <= ptr < base + size:
            name = ctypes.wstring_at(ptr, ln // 2)
        out[pid] = (name, user + kern, ws, io, u64(off + 8)) if private else (name, user + kern, ws, io)
        if not nxt:
            break
        off += nxt
        if off >= size:
            break
    return out


# =============================================================== Anti-cheat safe mode
class SafeMode:
    """Games with kernel anti-cheat (Call of Duty / Warzone, Valorant, Fortnite...) look at
    what else runs on the PC. Lmonitor never touches a game (no injection, no reading of
    game memory), but its CPU sensors go through a kernel driver (PawnIO), and anti-cheat
    systems are known to dislike hardware-access drivers. While such a game runs, safe mode
    closes the sensor library - so the driver is not used at all - and stops looking at
    other programs. Nothing is hidden or disguised: Lmonitor just does less."""
    GAMES = {"cod.exe", "codhq.exe", "modernwarfare.exe", "blackopscoldwar.exe", "vanguard.exe",
             "valorant.exe", "valorant-win64-shipping.exe", "fortniteclient-win64-shipping.exe",
             "r5apex.exe", "r5apex_dx12.exe", "tslgame.exe", "rainbowsix.exe",
             "rainbowsix_vulkan.exe", "escapefromtarkov.exe", "destiny2.exe", "bf2042.exe",
             "bf6.exe", "thefinals.exe", "discovery.exe", "rustclient.exe", "dayz_x64.exe",
             "deltaforceclient-win64-shipping.exe", "marvel-win64-shipping.exe", "cs2.exe"}
    HELPERS = {"easyanticheat.exe", "easyanticheat_eos.exe", "beservice.exe", "beservice_x64.exe",
               "faceit.exe", "esportalclient.exe"}

    @classmethod
    def is_protected(cls, name):
        n = (name or "").lower()
        return n in cls.GAMES or n in cls.HELPERS or n.endswith("-cod.exe")

    @classmethod
    def running(cls):
        """Name of a protected game / anti-cheat program that runs now, "" (none), or None (the list could not be read)."""
        try:
            for name in process_names():
                if cls.is_protected(name):
                    return name
        except Exception:
            Logger.error("safe mode scan")
            return None
        return ""


# =============================================================== FPS (PresentMon)
class ChildJob:
    """A Windows job object: the helper programs put in it are closed by Windows when Lmonitor ends,
    however it ends (a crash, "End task"). The handle is kept for the whole run on purpose."""
    _job = None

    @classmethod
    def add(cls, proc):
        try:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateJobObjectW.restype = wintypes.HANDLE
            k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            if cls._job is None:
                job = k.CreateJobObjectW(None, None)
                info = ctypes.create_string_buffer(144)         # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (64-bit)
                ctypes.c_uint32.from_buffer(info, 16).value = 0x2000        # KILL_ON_JOB_CLOSE
                if not job or not k.SetInformationJobObject(job, 9, info, 144):
                    return False
                cls._job = job
            return bool(k.AssignProcessToJobObject(cls._job, int(proc._handle)))
        except Exception:
            return False                        # not possible here: as before


