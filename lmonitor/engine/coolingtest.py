"""Lmonitor engine - the cooling test (1.41.0; adaptive since 1.41.1).

Part of lmonitor.engine. No window code lives here.

The processor, the graphics card or both are kept fully busy until their temperature stands still (1.41.1: 2.5 to
10 minutes; it was five minutes), then two minutes of cooling down are recorded, while the readings Lmonitor already takes once a second are recorded (temperatures, clocks, power, usage, fans, the graphics driver's
"slowed by heat"). At the end: how hot each part got, whether its clock held, a simple score and a verdict
in plain words. Named results ("before cleaning", "after cleaning") are kept and can be compared.

Only reads: no fan, clock, voltage or power-limit change, ever. The load is bounded: it stops after
DURATION, when the processor reaches CPU_STOP °C or the graphics card GPU_STOP °C, on any error, when the
user stops it, and when Lmonitor closes (daemon threads; the graphics window watches Lmonitor and its own
time limit).

The processor load: one thread per logical processor. Where the processor has AVX2 + FMA (every desktop
and laptop processor since 2013-2015), each thread runs a small loop of 256-bit multiply-add
instructions - the same kind of work processor stress tools and heavy games / renderers use, which is
what makes a processor draw its full power (the first 1.41.0 build summed a CRC instead: every core at
100 % but only 30-40 W on an i7 laptop, measured by a user). The loop is 160 bytes of machine code in one
read-only executable page of Lmonitor's own memory; it only touches its own registers and reads 96 bytes
it is given. Without AVX2 the CRC load stays. ctypes lets go of Python's lock during each call, so every
core really works. No extra process, no new dependency.

The graphics card load: a small window of Lmonitor itself (lmonitor/qt/gpuload.py, started as its own
process) draws a moving picture with a heavy shader on the graphics card with the most own memory (the
game's card, not the one Lmonitor's window uses), and makes the picture heavier until the card is fully
busy."""
import ctypes
import functools
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from lmonitor.engine.base import Logger, Paths, write_file
from lmonitor.engine.coolingmarks import CoolingMarks
from lmonitor.engine.coolingsmart import CoolingSmart
from lmonitor.engine.coolingview import CoolingView


class FmaKernel:
    """The heavy loop: f(loops, data) runs `loops` rounds of 112 256-bit multiply-adds in 14 chains, each reading
    changing numbers from `data` (4 KB) and every fourth one writing back (2 KB at +4160): arithmetic and first-level
    cache are busy together, like in a stress program. 1.41.1: the first loop had 2 chains on constants and no memory;
    measured with Windows' energy meter on an i7-12700H, the same ~70 W are now reached at 122 % instead of 167 % of
    the base clock (more work per clock). Windows x64 calling convention: loops in rcx, data in rdx; xmm6-15 are
    saved and restored. Made once per process; None when the processor lacks AVX2."""
    PF_AVX2 = 40                    # IsProcessorFeaturePresent: AVX2 (every AVX2 processor also has FMA3)
    CHAINS, ROWS = 14, 8
    MUL, OUT, SIZE = 4096, 4160, 8192            # in `data`: the multiplier, where the loop writes, its size in bytes
    _fn = None
    _tried = False

    @staticmethod
    def _op(reg, src, table, wide, pp, op, base, disp):
        """One VEX instruction reg, src, [base + disp32] (base: 2 = rdx, 4 = rsp)."""
        b1 = (0 if reg >= 8 else 0x80) | 0x60 | table
        b2 = ((~src & 15) << 3) | (wide << 2) | pp
        return (bytes([0xC4, b1, b2, op, 0x80 | ((reg & 7) << 3) | base]) + (b"\x24" if base == 4 else b"")
                + struct.pack("<i", disp))

    @classmethod
    def code(cls):
        op, room = cls._op, struct.pack("<i", 0xA8)
        c = b"\x48\x81\xEC" + room                                               # sub rsp, 0xA8
        c += b"".join(op(6 + i, 0, 1, 0, 0, 0x11, 4, 16 * i) for i in range(10))       # save xmm6-15
        c += b"".join(op(i, 0, 1, 1, 0, 0x10, 2, 32 * i) for i in range(cls.CHAINS))   # vmovups ymm0-13, [data]
        c += op(15, 0, 1, 1, 0, 0x10, 2, cls.MUL)
        top = len(c)
        for k in range(cls.ROWS * cls.CHAINS):
            i = k % cls.CHAINS
            c += op(i, 15, 2, 1, 1, 0xA8, 2, 32 * (k % 128))                         # vfmadd213ps ymm_i, ymm15, [data]
            if k % 4 == 3:
                c += op(i, 0, 1, 1, 0, 0x11, 2, cls.OUT + 32 * ((k // 4) % 64))      # vmovups [data + OUT], ymm_i
        c += b"\x48\xFF\xC9"                                                      # dec rcx
        c += b"\x0F\x85" + struct.pack("<i", top - (len(c) + 6))                    # jnz
        c += b"".join(op(6 + i, 0, 1, 0, 0, 0x10, 4, 16 * i) for i in range(10))
        return c + b"\x48\x81\xC4" + room + b"\xC5\xF8\x77\xC3"                # add rsp; vzeroupper; ret

    @classmethod
    def data(cls):
        """-> (keep alive, address): one thread's numbers, 64-byte aligned; they stay small (|x * 0.97| + 2)."""
        raw = ctypes.create_string_buffer(cls.SIZE + 64)
        at = (ctypes.addressof(raw) + 63) & ~63
        f = (ctypes.c_float * (cls.SIZE // 4)).from_address(at)
        rnd = random.Random(1)
        for i in range(cls.MUL // 4):
            f[i] = rnd.uniform(-2, 2)
        for i in range(8):
            f[cls.MUL // 4 + i] = -0.97
        return raw, at

    @classmethod
    def get(cls):
        if cls._tried:
            return cls._fn
        cls._tried = True
        try:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.IsProcessorFeaturePresent.argtypes = [wintypes.DWORD]
            if not k32.IsProcessorFeaturePresent(cls.PF_AVX2):
                return None
            k32.VirtualAlloc.restype = ctypes.c_void_p
            k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
            k32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
            k32.FlushInstructionCache.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
            code = cls.code()
            mem = k32.VirtualAlloc(None, 4096, 0x3000, 0x04)                 # commit + reserve, read / write
            if not mem:
                return None
            ctypes.memmove(mem, code, len(code))
            old = wintypes.DWORD()
            if not k32.VirtualProtect(mem, 4096, 0x20, ctypes.byref(old)):    # then execute / read only
                return None
            k32.FlushInstructionCache(k32.GetCurrentProcess(), mem, len(code))
            cls._fn = ctypes.CFUNCTYPE(None, ctypes.c_uint64, ctypes.c_void_p)(mem)
        except Exception:
            Logger.error("cooling test kernel")
            cls._fn = None
        return cls._fn


class CpuLoad5:
    """The processor load: start() / stop(); never runs longer than `limit` seconds."""
    BUF = 1 << 24
    LOOPS = 800_000                 # one call of the heavy loop: about 40 ms
    ease = 1.0                      # the part of the time it works; the test fits it to the heat (CoolingTest._ease)
    LEAST = 0.05

    def __init__(self):
        self._stop = threading.Event()
        self._threads = []
        self.heavy = None           # True: the AVX2 multiply-add loop, False: the CRC load (set by start)

    @property
    def running(self):
        return any(t.is_alive() for t in self._threads)

    @staticmethod
    def _yield_to_all():
        """The load only takes processor time nobody else wants (THREAD_PRIORITY_IDLE). Lmonitor itself runs above
        normal, and the threads inherited that: the test starved the PC - internet, VPN and the graphics test's own
        window stopped (1.41.1). An otherwise idle processor is loaded just as fully."""
        k = ctypes.windll.kernel32
        k.GetCurrentThread.restype = wintypes.HANDLE
        k.SetThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
        # ... but at full speed: Windows 11 may run quiet threads in its efficiency mode (ThreadPowerThrottling off)
        k.SetThreadInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.SetThreadInformation(k.GetCurrentThread(), 3, ctypes.byref((wintypes.ULONG * 3)(1, 1, 0)), 12)
        return bool(k.SetThreadPriority(k.GetCurrentThread(), -15))

    def start(self, limit):
        self.stop()
        self._stop = threading.Event()
        end = time.monotonic() + limit
        stop = self._stop
        fn = FmaKernel.get()
        self.heavy = fn is not None

        def rest(t):                # ease 0.5: as long a rest as the work since t took
            if self.ease < 1:
                # sleep, not stop.wait: that one wakes on Windows' 16 ms beat, so all cores worked and rested together
                # (measured 2026-12-25 at 0.3: 88 °C with only 56 W). At most 0.1 s, so a stop is still quick
                time.sleep(min(0.1, (time.perf_counter() - t) * (1 / max(self.LEAST, self.ease) - 1) * random.uniform(0.6, 1.4)))
        if fn is not None:

            def work():
                self._yield_to_all()
                keep, addr = FmaKernel.data()        # each thread its own numbers (it writes to them)
                while not stop.is_set() and time.monotonic() < end:
                    t = time.perf_counter()
                    fn(self.LOOPS if self.ease >= 1 else self.LOOPS // 40, addr)      # pieces of 1 ms: an even warmth
                    rest(t)
                del keep
        else:
            crc = ctypes.WinDLL("ntdll").RtlComputeCrc32
            crc.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
            crc.restype = ctypes.c_uint32
            buf = ctypes.create_string_buffer(self.BUF)

            def work():
                self._yield_to_all()
                while not stop.is_set() and time.monotonic() < end:
                    t = time.perf_counter()
                    crc(0, buf, self.BUF if self.ease >= 1 else self.BUF // 40)
                    rest(t)
        self._threads = [threading.Thread(target=work, name="cooling test load", daemon=True)
                         for _ in range(os.cpu_count() or 4)]
        for t in self._threads:
            t.start()

    def stop(self):
        self._stop.set()
        end = time.monotonic() + 2.0            # all together: on a busy PC the quiet threads may need a moment
        for t in self._threads:
            t.join(timeout=max(0.0, end - time.monotonic()))
        self._threads = []


class GpuLoad:
    """The graphics card load: Lmonitor's own small window (lmonitor/qt/gpuload.py) in its own process.
    It ends itself after `limit` seconds or when Lmonitor is gone; stop() ends it at once."""

    def __init__(self):
        self.proc = None

    @property
    def running(self):
        return self.proc is not None and self.proc.poll() is None

    @staticmethod
    def command(limit):
        args = ["--gpu-load", str(int(limit)), str(os.getpid())]
        if getattr(sys, "frozen", False):
            return [sys.executable] + args, None
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return [sys.executable, "-m", "lmonitor.qt.gpuload"] + args, root

    def start(self, limit):
        self.stop()
        cmd, cwd = self.command(limit)
        env = dict(os.environ)
        env.pop("QT_D3D_ADAPTER_INDEX", None)        # the load window picks the game's card itself
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=0x08000000 | 0x8000,     # no console window; above normal
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:
                Logger.error("cooling test graphics stop")


def on_battery():
    """True when a laptop runs on its battery (Windows limits the power then), None when unknown."""
    class _Status(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                    ("saver", ctypes.c_ubyte), ("life", wintypes.DWORD), ("full", wintypes.DWORD)]
    try:
        s = _Status()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return None
        if s.flag == 128:               # no battery: a desktop
            return False
        return {0: True, 1: False}.get(s.ac)
    except Exception:
        return None


def _one_at_a_time(f):
    """The saved tests are read, changed and written back: two threads at once would lose one of the changes."""
    @functools.wraps(f)
    def run(self, *a, **k):
        with self.file_lock:
            return f(self, *a, **k)
    return run


class CoolingTest:
    """One test at a time. tick() is called with every reading (the worker thread, once a second).
    kind: "cpu" (the processor), "gpu" (the graphics card) or "both"."""
    file_lock = threading.RLock()       # a test that ends is saved on the worker thread while the window may tag or delete one
    DURATION = 300                  # s
    ENDLESS = 24 * 3600             # s: "no time limit" (1.41.1) still ends after a day, should it be forgotten
    CPU_STOP, GPU_STOP = 95, 90     # °C: stop at once
    # A laptop in its fastest mode takes 115 W at once and was at 96 °C after 3 s; with the fans up it still held itself at 95 °C
    # with 80 - 90 W (measured 2026-12-25). So the load grows bit by bit and is held at TARGET: how many watts the cooling carries there is the result
    TARGET, START = 89, 0.1         # °C on average, the first part of the full load
    HELD_SCORE = 45                 # at most, when it had to be held: with its full load it would have been hotter
    HOT_FOR, CPU_MAX = 3, 100       # s at CPU_STOP although the load gave way: it ends; at CPU_MAX with the second reading in a row
    BURST = 30                      # s: 95 °C before this says little about the cooling: no score
    SPOT_STOP = 105                 # °C: the graphics card's hottest point
    SPOT_GAP = 20                   # ° above the card's temperature: more of it lowers the score (weak contact / old paste)
    LOST = 10                       # s without the temperature of a part under load: stop, the heat limits above see nothing then
    GPU_START, GPU_MIN = 30, 40     # after 30 s the graphics card must be at 40 %+: else its load did not start
    KEEP = 30                       # results kept (the first test of each kind and mode stays longer: the scores count from it)
    LINE = 80                       # points of a saved test's small chart
    FILE = "cooling_tests.json"
    KINDS = ("cpu", "gpu", "both")

    def __init__(self, path=None, load=None, gpu_load=None):
        self.path = path or os.path.join(Paths.CFG_DIR, self.FILE)
        self.load = load or CpuLoad5()
        self.gpu_load = gpu_load or GpuLoad()
        self.lock = threading.Lock()
        self.state = "idle"         # idle / running / done / stopped
        self.kind = "cpu"
        self.name = ""
        self.t0 = 0.0
        self.smart = False          # 1.41.1: ends by itself when the temperature stands still (CoolingSmart)
        self.cooldown = False       # ... then two minutes of cooling down are recorded
        self._ending = False        # one thread ends the test; the others leave it alone meanwhile
        self.phase = ""             # "warm" / "steady" / "cool" while it runs
        self.cond = None            # what it ran under (Precheck.state)
        self.tags = []
        self._seen = {}             # part -> when its temperature was last read (s)
        self.cool = []              # the cool-down's readings, like rows
        self._hot_at = None         # since when the processor is at CPU_STOP (s)
        self._steady = None         # when the temperature came to a stand
        self.endless = False        # runs until the person stops it; from five minutes on that is a full result
        # [secs, c_temp, c_clk, c_pow, c_use, g_temp, fan, g_heat, g_clk, g_pow, g_use, g_hot (hot spot), the part of the processor's full load,
        #  the processor's fan, the graphics card's fan]
        self.rows = []
        self.marks = []             # 1.44.0: [{at, auto, name}]: a moment something changed (CoolingMarks)
        self.limits = {}            # {cpu / gpu: °C}: the parts' own heat limits, when the hardware tells them
        self.reason = ""            # why it stopped early
        self.result = None

    def _loads(self):
        # the graphics window first: it needs a moment of the processor to open
        return [ld for k, ld in (("gpu", self.gpu_load), ("cpu", self.load)) if self.kind in (k, "both")]

    # ---- control
    def start(self, name, kind="cpu", now=None, endless=False, smart=False, cond=None, tags=()):
        """smart: adaptive length; smart and endless tests end with the cool-down when `cond` was given."""
        with self.lock:
            if self.state == "running":
                return False
            self.kind = kind if kind in self.KINDS else "cpu"
            self.endless = bool(endless)
            self.smart = bool(smart) and not self.endless
            self.cond, self.cooldown = cond, self.smart or (self.endless and cond is not None)
            self.tags = [t for t in tags if t in CoolingSmart.TAGS]
            self.phase, self.cool, self._steady = "warm", [], None
            self._ending = True             # until every load is on: a reading in between must not end the test and leave a load behind
            self._seen = {}
            self.name = (name or "").strip()[:40]          # "" = the page shows its date
            self.t0 = time.monotonic() if now is None else now
            self.rows, self.marks, self.reason, self.result = [], [], "", None
            self._hot_at, self.load.ease = None, self.START
            self.state = "running"
        try:
            for ld in self._loads():
                ld.start(self.ENDLESS if self.endless else self.limit + 5)
        except Exception:
            Logger.error("cooling test load")
            self._ending = False
            self._end("error")
            return False
        self._ending = False
        return True

    @property
    def limit(self):
        """The longest the load may run (s)."""
        return self.ENDLESS if self.endless else CoolingSmart.MAX if self.smart else self.DURATION

    def left(self):
        """-> (seconds still to go, True when that is the most it can take). None while it has no end."""
        s = self.rows[-1][0] if self.rows else 0
        if self.phase == "cool":
            return max(0, CoolingSmart.COOL - (self.cool[-1][0] - s if self.cool else 0)), False
        after = CoolingSmart.COOL if self.cooldown else 0
        if self.endless:
            return None, False
        if self.smart and self.phase == "steady":
            return max(0, min(self.limit, max(CoolingSmart.MIN, self._steady + CoolingSmart.HOLD, self._after_mark())) - s) + after, False
        return max(0, self.limit - s) + after, self.smart

    def _after_mark(self):
        """The second up to which the test goes on because of a mark by hand: what it did needs time to show."""
        return max((m["at"] + CoolingMarks.AFTER for m in self.marks if not m.get("auto")), default=0)

    # ---- marks (1.44.0)
    def mark(self, name="", at=None):
        """A moment of the running test, marked by hand (at: s; None = now) -> its "at"; None when there is no test (or too many marks)."""
        rows = self.rows + self.cool
        if self.state != "running" or not rows or sum(1 for m in self.marks if not m.get("auto")) >= CoolingMarks.MOST:
            return None
        at = rows[-1][0] if at is None else min(rows, key=lambda r: abs(r[0] - at))[0]
        if any(m["at"] == at for m in self.marks):          # pressed twice within one reading: the same moment
            return at
        with self.lock:
            self.marks = sorted(self.marks + [{"at": at, "auto": False, "name": str(name).strip()[:CoolingMarks.NAME]}], key=lambda m: m["at"])
        return at

    def mark_add(self, when, at, name=""):
        """A mark on a test that is over (when: 0 = the one that just ended): what it did comes from its kept chart."""
        if not when and self.state == "running":
            self.mark(name, at)
            return
        def add(x):
            marks = x.get("marks") or []
            if sum(1 for m in marks if not m.get("auto")) >= CoolingMarks.MOST or any(abs(m["at"] - at) < 1 for m in marks):
                return
            new = CoolingMarks.later(x, CoolingView.rows_of(x.get("line") or {}), round(at, 1), str(name).strip()[:CoolingMarks.NAME], marks)
            x["marks"] = sorted(marks + [new], key=lambda m: m["at"])
        self._marks_of(when, add)

    @_one_at_a_time
    def _marks_of(self, when, change):
        """Changes the marks of a saved test, in the file and in the result on the page."""
        when = when or (self.result or {}).get("when")
        try:
            items = self._read()
        except (OSError, ValueError):
            return Logger.error("cooling test mark")
        for x in items + ([self.result] if self.result else []):
            if x.get("when") == when:
                change(x)
                if x.get("rel") and x.get("score") is not None:       # it may be like the others now, or no longer
                    x["rel"] = self._rel(x)
        try:
            write_file(self.path, json.dumps(items))
        except Exception:
            Logger.error("cooling test mark")

    def mark_edit(self, when, at, name=None):
        """Names a mark (name "": without one) or takes it away (None). when: the saved test; 0: the running or just finished one."""
        def edit(marks):
            if name is None:
                return [m for m in marks if m["at"] != at]
            return [dict(m, name=str(name).strip()[:CoolingMarks.NAME]) if m["at"] == at else m for m in marks]
        if not when and self.state == "running":
            with self.lock:
                self.marks = edit(self.marks)
            return
        self._marks_of(when, lambda x: x.update(marks=edit(x.get("marks") or [])))

    def stop(self, reason="user"):
        if self.state == "running" and self.phase == "cool":        # the load is over: the result counts, the cool-down does not
            self._finish("")
        elif self.state == "running":
            full = self.endless and reason == "user" and self.rows and self.rows[-1][0] >= self.DURATION
            self._end("" if full else reason)

    def secs(self, now=None):
        now = time.monotonic() if now is None else now
        return max(0.0, now - self.t0) if self.state == "running" else 0.0

    GAP = 30.0              # s without a reading: the test can not be trusted any more

    @staticmethod
    def _fans(fans):
        """fans: speeds, or (name, speed) pairs -> (the fastest, the processor's fan, the graphics card's fan); None = not told."""
        named = [f if isinstance(f, (tuple, list)) else ("", f) for f in fans]
        top = lambda v: max(v) if v else None
        return top([r for _, r in named]), top([r for n, r in named if n.startswith("CPU")]), top([r for n, r in named if n.startswith("GPU")])

    def tick(self, snap, fans=(), g_heat=None, now=None):
        """One reading while the test runs. snap: the telemetry reading (c_temp, c_clk, c_pow, c_use,
        g_temp, g_clk, g_pow, g_use)."""
        if self.state != "running" or self._ending:
            return
        now = time.monotonic() if now is None else now
        try:
            s = now - self.t0
            last = (self.cool or self.rows or [None])[-1]
            if last is not None and s - last[0] > self.GAP:     # the PC slept: the minutes in between were never measured
                if self.phase == "cool":
                    self.cool = []
                    self._finish("")
                else:
                    self._end("error")
                return
            ct, gt = snap.get("c_temp"), snap.get("g_temp")
            fan, cfan, gfan = self._fans(fans)
            if self.phase == "cool":
                self.cool.append([round(s, 1), ct, snap.get("c_clk"), snap.get("c_pow"), snap.get("c_use"), gt, fan, g_heat,
                                  snap.get("g_clk"), snap.get("g_pow"), snap.get("g_use"), snap.get("g_hot"), 0.0, cfan, gfan])
                if s - self.rows[-1][0] >= CoolingSmart.COOL:
                    self._finish("")
                return
            self.rows.append([round(s, 1), ct, snap.get("c_clk"), snap.get("c_pow"), snap.get("c_use"), gt, fan, g_heat,
                              snap.get("g_clk"), snap.get("g_pow"), snap.get("g_use"), snap.get("g_hot"),
                              1.0 if self.kind == "gpu" else getattr(self.load, "ease", 1.0), cfan, gfan])
            for k, t in (("cpu", ct), ("gpu", gt)):
                if t is not None:
                    self._seen[k] = s
            lost = any(self.kind in (k, "both") and s - self._seen.get(k, 0.0) >= self.LOST for k in ("cpu", "gpu"))
            if self.kind != "gpu":
                self._ease(ct)
            if len(self.rows) % 5 == 0:
                with self.lock:
                    CoolingMarks.add_auto(self.marks, self.rows[-150:], self.kind)
            hot = ct is not None and ct >= self.CPU_STOP
            self._hot_at = None if not hot else s if self._hot_at is None else self._hot_at
            if hot and (self.kind == "gpu" or (ct >= self.CPU_MAX and s > self._hot_at) or s - self._hot_at >= self.HOT_FOR):
                self._end("cpu_hot")
            elif gt is not None and gt >= self.GPU_STOP:
                self._end("gpu_hot")
            elif self.kind != "cpu" and snap.get("g_hot") is not None and snap["g_hot"] >= self.SPOT_STOP:
                self._end("spot_hot")
            elif lost:
                self._end("no_sensor")
            elif s >= self.limit or self._settled(s):
                self._end("")
            elif not all(ld.running for ld in self._loads()):
                self._end("error")
            elif self.kind != "cpu" and s >= self.GPU_START:
                use = [r[10] for r in self.rows if r[0] >= s - 10 and r[10] is not None]
                if len(use) >= 5 and max(use) < self.GPU_MIN:
                    self._end("gpu_idle")       # never a score for a card that was not loaded
        except Exception:
            Logger.error("cooling test tick")
            self._end("error")

    def _ease(self, ct):
        """Fits the processor's load to its heat, the whole test long: a little more every second while the last readings
        are under TARGET on average, less over it. In small steps: with big ones the temperature swung between 75 and 100 °C
        around 60 W on a real laptop, while a load that stands still moved it by 4 °C only (measured 2026-12-25)."""
        last = [r[1] for r in self.rows[-4:] if r[1] is not None]
        e = getattr(self.load, "ease", 1.0)
        e += max(-0.06, min(0.03, (self.TARGET - sum(last) / len(last)) * 0.002)) if last else 0.03
        if ct is None:                      # not read: less is fine, never more without knowing the heat (the test soon ends by itself)
            e = min(e, getattr(self.load, "ease", 1.0))
        elif ct >= self.CPU_STOP:
            e = e * 0.8 if self._hot_at is None else CpuLoad5.LEAST         # still there a second later: nearly nothing, at once
        self.load.ease = round(max(CpuLoad5.LEAST, min(1.0, e)), 3)

    @staticmethod
    def full_from(rows):
        """The second from which the processor had its full load for good (0: from the start)."""
        return next((r[0] + 1 for r in reversed(rows) if len(r) > 12 and r[12] < CoolingSmart.FULL), 0)

    def _settled(self, s):
        """Follows the phase; True when a smart test's temperature stood still for a minute."""
        cols = [i for k, i in (("cpu", 1), ("gpu", 5)) if self.kind in (k, "both")]
        near = [CoolingSmart.slope(self.rows, c, s, 30) for c in cols]
        near = [abs(x) - CoolingSmart.noise(self.rows, c, s, 30) for x, c in zip(near, cols) if x is not None]
        if s >= 45 and near and max(near) < 3 * CoolingSmart.SLOPE:
            if self._steady is None:
                self._steady = s
        elif self._steady is not None and near and max(near) > 8 * CoolingSmart.SLOPE:
            self._steady = None                 # it moves again (a clock or a fan changed)
        self.phase = "steady" if self._steady is not None else "warm"
        return (self.smart and s >= max(CoolingSmart.MIN, self._after_mark()) and self._steady is not None and s - self._steady >= CoolingSmart.HOLD
                and CoolingSmart.plateau(self.rows, cols))

    def _end(self, reason):
        """The load ends. A full test then cools down (phase "cool"); every other end is the end."""
        with self.lock:                         # the Stop button and a reading may both want to end it: the first one does
            if self._ending or self.state != "running":
                return
            self._ending = True
        for ld in (self.load, self.gpu_load):
            try:
                ld.stop()
            except Exception:
                Logger.error("cooling test stop")
        if reason == "" and self.cooldown and self.rows:
            self.phase, self._ending = "cool", False
            return
        self._finish(reason)

    def _finish(self, reason):
        with self.lock:
            if self.state != "running":
                return
            self.reason = reason
            self.state = "done" if reason == "" else "stopped"
            self.result = dict(self.summarize(self.name, self.rows, reason, self.kind, full=self.smart), endless=self.endless)
            if self.kind != "cpu":
                self.result["gload"] = CoolingSmart.GPU_LOAD
            if self.cond is not None:
                self._more(self.result)
        if self.result and self.result.get("score") is not None:
            self.save(self.result)

    def _more(self, r):
        """What the smart test adds to a result: conditions, tags, limits, fans, recovery, a small chart, its score."""
        i, key = (5, "g") if CoolingSmart.main(r)[2] == "gpu" else (1, "c")
        idle = ((self.cond or {}).get("idle") or {}).get(key)
        r.update(smart=self.smart, cond=self.cond, tags=list(self.tags), fan=CoolingSmart.fans(self.rows),
                 limits=CoolingSmart.limits(self.rows, self.kind) if r["reason"] == "" else [],
                 recovery=CoolingSmart.recovery(self.rows, self.cool, idle, i))
        if r["limits"]:
            r["throttled"] = any(x["cause"] in ("heat", "held") for x in r["limits"])
        r["marks"] = CoolingMarks.done(self.marks, self.rows, self.kind)
        full = self.rows + self.cool
        r["chart"] = CoolingView.facts(self.rows, self.kind, self._steady, True, self.limits)      # the numbers around its chart
        step = max(1, -(-len(full) // self.LINE))
        kept = full[::step] + (full[-1:] if (len(full) - 1) % step else [])         # the last reading too: the line reaches the end
        cut = lambda k: [None if x[k] is None else round(x[k], 1) for x in kept]
        r["line"] = {"c": cut(1) if self.kind != "gpu" else [], "g": cut(5) if self.kind != "cpu" else [],
                     # 1.42.0: a saved test opens again with its whole chart
                     "t": cut(0), "clk": cut(2), "pow": cut(3), "gclk": cut(8), "gpow": cut(9), "fan": cut(6), "cfan": cut(13), "gfan": cut(14), "hot": cut(11) if self.kind != "cpu" else [], "steady": self._steady,
                     "span": full[-1][0] if full else 0, "load": self.rows[-1][0] if self.rows else 0}
        if r["reason"] == "" and r["score"] is not None:
            r["rel"] = self._rel(r)

    def _rel(self, r):
        """How it stands to this PC's first test like it. One in which the cooling was changed on the way is like no other."""
        if CoolingMarks.changed(r):
            return {"score": 100, "first": False, "changed": True, "kind": r.get("kind") or "cpu", "base_when": None, "parts": []}
        rel = CoolingSmart.relative(r, self.first(r))
        if rel.get("first") and any(x.get("kind") == r.get("kind") and not x.get("reason") and not CoolingSmart.same_load(x, r) for x in self.load_all()):
            rel["renewed"] = True               # not this PC's first one: the older ones ran with another load
        return rel

    def first(self, r):
        """This PC's first saved test under the same conditions as `r` (None: `r` is the first)."""
        old = [x for x in self.load_all() if (x.get("when") or 0) < (r.get("when") or 0) and x.get("score") is not None and not x.get("reason") and CoolingSmart.similar(x, r)]
        return min(old, key=lambda x: x["when"]) if old else None

    # ---- the result
    @staticmethod
    def _avg(v):
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else None

    @classmethod
    def _part(cls, rows, secs, ti, ci, pi, cool, at=0):
        """One part's numbers: hottest, last minute, clock at the start / end and its fall, power,
        and its score (None without a temperature). at: from when it had its full load."""
        col = lambda i, a=0, b=1e9: [r[i] for r in rows if a <= r[0] < b and len(r) > i]
        temps = [x for x in col(ti) if x is not None]
        p = {"max": max(temps) if temps else None, "end": cls._avg(col(ti, secs - 60)),
             "clk_start": cls._avg(col(ci, at + 5, at + 35)), "clk_end": cls._avg(col(ci, secs - 60)),
             "pow": cls._avg(col(pi, secs - 60)), "pow_max": max([x for x in col(pi) if x is not None], default=None),
             "drop": None, "score": None}
        if p["clk_start"] and p["clk_end"]:
            p["drop"] = max(0.0, (p["clk_start"] - p["clk_end"]) / p["clk_start"] * 100)
        if temps:
            hot = p["end"] if p["end"] is not None else p["max"]
            # a simple scale from what was measured: the temperature under full load at the end, and how
            # much the clock fell from the start (a part that holds its clock and stays under `cool` = 100)
            # a clock that falls while the part is cool is the maker's power limit, not the cooling (1.41.1)
            heat_drop = (p["drop"] or 0.0) if hot >= cool + 10 else 0.0
            score = 100 - max(0.0, hot - cool) * 2.5 - heat_drop * 1.5
            p["score"] = int(round(max(0, min(100, score))))
        return p

    @staticmethod
    def _words(score):
        return "good" if score >= 80 else "ok" if score >= 60 else "hot" if score >= 40 else "attention"

    @classmethod
    def summarize(cls, name, rows, reason="", kind="cpu", full=False):
        """full: it ended by itself (a smart test), whatever its length. -> {name, kind, when, secs, reason, cpu_* (processor), gpu_* (graphics card), fan_max, gpu_heat,
        throttled, score, cpu_score, gpu_score, verdict}. Scores only for a full test with the temperature
        of the loaded part; `score` is the lower of the loaded parts' scores, `verdict` the words for it
        (graphics card ones start with "g_")."""
        secs = rows[-1][0] if rows else 0
        c = cls._part(rows, secs, 1, 2, 3, 70, cls.full_from(rows))
        g = cls._part(rows, secs, 5, 8, 9, 75)
        fans = [r[6] for r in rows if r[6] is not None]
        spots = [(r[0], r[11], r[5]) for r in rows if len(r) > 11 and r[11] is not None]
        gap = cls._avg([h - t for s, h, t in spots if s >= secs - 60 and t is not None])
        if g["score"] is not None and gap is not None and gap > cls.SPOT_GAP:
            g["score"] = int(round(max(0, g["score"] - (gap - cls.SPOT_GAP) * 2)))
        out = {"name": name, "kind": kind, "when": time.time(), "secs": round(secs), "reason": reason,
               "cpu_max": c["max"], "cpu_end": c["end"], "clk_start": c["clk_start"], "clk_end": c["clk_end"],
               "clk_drop": c["drop"], "pow_avg": c["pow"], "pow_max": c["pow_max"],
               "gpu_max": g["max"], "gpu_end": g["end"], "gclk_start": g["clk_start"], "gclk_end": g["clk_end"],
               "gclk_drop": g["drop"], "gpow_avg": g["pow"], "gpow_max": g["pow_max"],
               "spot_max": max([h for _, h, _t in spots], default=None), "spot_gap": gap,
               "fan_max": max(fans) if fans else None, "gpu_heat": any(r[7] for r in rows),
               "throttled": None, "score": None, "cpu_score": None, "gpu_score": None, "verdict": ""}
        cpu, gpu = kind in ("cpu", "both"), kind in ("gpu", "both")
        out["held"] = cpu and CoolingSmart.held(rows)
        if out["held"] and c["score"] is not None:      # it would have been hotter with its full load: never a better score than at TARGET
            c["score"] = min(c["score"], cls.HELD_SCORE)
        if not rows or reason in ("user", "closed", "error"):          # ended before it could say anything
            out["verdict"] = "error" if reason == "error" else "stopped"
            return out
        if reason == "no_sensor":               # the temperature of a part under load was not read (any more)
            mine = cpu and rows[-1][1] is None
            out["verdict"] = ("" if mine else "g_") + ("no_temp" if (c if mine else g)["max"] is None else "temp_lost")
            return out
        if (cpu and c["max"] is None) and (not gpu or g["max"] is None):
            out["verdict"] = "no_temp"
            return out
        if gpu and not cpu and g["max"] is None:
            out["verdict"] = "g_no_temp"
            return out
        if reason == "cpu_hot" and secs < cls.BURST:
            out["verdict"] = "burst"
            return out
        if reason == "cpu_hot":
            out["score"], out["cpu_score"], out["verdict"], out["throttled"] = 0, 0, "too_hot", True
            return out
        if reason == "spot_hot":
            out["score"], out["gpu_score"], out["verdict"], out["throttled"] = 0, 0, "g_spot_hot", True
            return out
        if reason == "gpu_hot":
            out["score"], out["gpu_score"], out["verdict"], out["throttled"] = 0, 0, "g_too_hot", True
            return out
        if reason == "gpu_idle":
            out["verdict"] = "g_idle"
            return out
        if reason or (not full and secs < cls.DURATION - 5):
            out["verdict"] = "stopped"
            return out
        parts = []
        if cpu and c["score"] is not None:
            out["cpu_score"] = c["score"]
            parts.append((c["score"], ""))
        if gpu and g["score"] is not None:
            out["gpu_score"] = g["score"]
            parts.append((g["score"], "g_"))
        score, pre = min(parts)
        hot_c = c["end"] if c["end"] is not None else c["max"]
        out["throttled"] = bool(out["held"] or (cpu and hot_c is not None and (c["drop"] or 0) >= 10 and hot_c >= 85)
                                or (gpu and out["gpu_heat"]))
        out["score"] = score
        out["verdict"] = pre + cls._words(score)
        return out

    VERDICTS = {
        "good": ("Your PC cools very well.", "The processor stayed cool and kept its clock, even when fully busy."),
        "ok": ("Your PC cools well enough.", "It gets warm when fully busy. That is common in laptops. Keep the air vents free."),
        "hot": ("Your PC gets hot when it is fully busy.", "Clean the fans and air vents. Put a laptop on a hard surface or a cooling pad."),
        "attention": ("The cooling needs attention.", "The processor got very hot or slowed itself down. Cleaning the fans and new thermal paste usually help. If you are not sure, ask a service shop."),
        "too_hot": ("Stopped: the processor reached 95 °C.", "That is too hot. Clean the fans and air vents before a long game. A service shop can also renew the thermal paste."),
        "burst": ("Stopped: the processor reached 95 °C in the first seconds.", "The fans had no time to speed up, so there is no result yet. Let the PC cool down for a few minutes and try again. If it happens again, clean the fans and air vents."),
        "stopped": ("The test was stopped before the end.", "There is no result. A test gives one when it ends by itself, or after five minutes without a time limit."),
        "error": ("The test could not go on.", "Something stopped the work it was doing. Close other heavy programs and try again."),
        "no_temp": ("The processor's temperature cannot be read.", "This test needs the processor's temperature. Open Lmonitor as administrator, with PawnIO installed."),
        "temp_lost": ("Stopped: the processor's temperature could no longer be read.", "Without it, Lmonitor cannot see if the PC gets too hot. So it ended the test, and there is no result. You can try again. If it happens again, close Lmonitor and open it again."),
        "g_temp_lost": ("Stopped: the graphics card's temperature could no longer be read.", "Without it, Lmonitor cannot see if the PC gets too hot. So it ended the test, and there is no result. You can try again. If it happens again, close Lmonitor and open it again."),
        "g_good": ("The graphics card cools very well.", "It stayed cool and kept its clock, even when fully busy."),
        "g_ok": ("The graphics card cools well enough.", "It gets warm when fully busy. That is common in gaming laptops. Keep the air vents free."),
        "g_hot": ("The graphics card gets hot when it is fully busy.", "Clean the fans and air vents. Put a laptop on a hard surface or a cooling pad."),
        "g_attention": ("The graphics card's cooling needs attention.", "It got very hot or slowed itself down. Cleaning the fans and new thermal paste usually help. If you are not sure, ask a service shop."),
        "g_too_hot": ("Stopped: the graphics card reached 90 °C.", "That is too hot. Clean the fans and air vents before a long game. A service shop can also renew the thermal paste."),
        "g_spot_hot": ("Stopped: the Hotspot of the graphics card reached 105 °C.", "That is too hot. Clean the fans and air vents. If it stays this way, a service shop can renew the thermal paste."),
        "g_idle": ("The graphics card's test did not start.", "The card had almost nothing to do, so there is no result. Close other full-screen programs and try again."),
        "g_no_temp": ("The graphics card's temperature cannot be read.", "This graphics card does not tell its temperature."),
    }

    # ---- named results
    def _read(self):
        """The saved tests. Raises when the file is there but cannot be read: a list that was not read is never
        written back (1.42.0: a failed read counted as "no tests", and the next save would have wiped them)."""
        if not os.path.exists(self.path):
            return []
        with open(self.path, encoding="utf-8") as f:
            v = json.load(f)
        if not isinstance(v, list):
            raise ValueError("cooling_tests.json is not a list")
        v = [x for x in v if isinstance(x, dict) and "name" in x]
        for x in v:                     # 1.43.0: a stop in the first seconds had the score 0, and the PC check blamed the cooling for it
            if x.get("reason") == "cpu_hot" and (x.get("secs") or 0) < self.BURST:
                x.update(score=None, cpu_score=None, throttled=None, verdict="burst")
        return v

    def load_all(self):
        try:
            return self._read()
        except (OSError, ValueError):
            return []

    def _keep_copy(self, name):
        """The file as it is now, next to it under another name."""
        try:
            if os.path.exists(self.path):
                shutil.copyfile(self.path, os.path.join(os.path.dirname(self.path), name))
        except OSError:
            Logger.error("cooling test copy")

    @_one_at_a_time
    def save(self, result):
        try:
            try:
                items = self._read()
            except ValueError:                  # damaged: put aside, the new test starts a new list
                self._keep_copy("cooling_tests.damaged.json")
                items = []
            items.append(result)
            old = [x for x in items[:-self.KEEP] if (x.get("rel") or {}).get("first")]       # the baselines
            write_file(self.path, json.dumps(old[-self.KEEP:] + items[-self.KEEP:]))
        except Exception:
            Logger.error("cooling test save")

    @_one_at_a_time
    def delete(self, when):
        """One saved test (its "when") or several (a list: the page's Select mode, 1.41.0)."""
        gone = set(when) if isinstance(when, (list, tuple, set)) else {when}
        try:
            items = [x for x in self._read() if x.get("when") not in gone]
            self._keep_copy("cooling_tests.bak.json")       # the list before the last delete
            write_file(self.path, json.dumps(items))
        except Exception:
            Logger.error("cooling test delete")

    @_one_at_a_time
    def tag(self, when, tag):
        """Put a tag on a saved test, or take it off again (CoolingSmart.TAGS)."""
        if tag not in CoolingSmart.TAGS:
            return
        try:
            items = self._read()
        except (OSError, ValueError):
            return Logger.error("cooling test tag")
        for x in items + ([self.result] if self.result else []):
            if x.get("when") == when:
                t = [y for y in (x.get("tags") or []) if y != tag]
                x["tags"] = t if tag in (x.get("tags") or []) else t + [tag]
        try:
            write_file(self.path, json.dumps(items))
        except Exception:
            Logger.error("cooling test tag")

    @staticmethod
    def overlay(*tests, points=180):
        """Two to four saved tests over each other, all from their start: {secs, parts, charts: [{kind: temp / clk / pow / fan,
        part: cpu / gpu / any, lines: [a, b, ...], none: the first one that did not save it (-1: all did)}]}. Between two readings of a test the line is straight; where it has none (or had ended) there is None."""
        lines = [x.get("line") if isinstance(x.get("line"), dict) else {} for x in tests]
        ends = [(l.get("t") or [0])[-1] or l.get("span") or x.get("secs") or 0 for l, x in zip(lines, tests)]
        secs = max(ends)
        if min(ends) <= 0:
            return None

        def even(i, key):
            v = lines[i].get(key) or []
            if len(v) < 2 or all(y is None for y in v):
                return None
            t = lines[i].get("t") or []
            if len(t) != len(v):                                # saved before 1.42.0: without the times
                t = [ends[i] * k / (len(v) - 1) for k in range(len(v))]
            out, k = [], 0
            for n in range(points):
                at = secs * n / (points - 1)
                while k < len(t) - 2 and t[k + 1] < at:
                    k += 1
                p, q, gap = v[k], v[k + 1], t[k + 1] - t[k]
                out.append(None if at > t[-1] + 1e-6 or p is None or q is None or gap <= 0 else round(p + (q - p) * max(0.0, min(1.0, (at - t[k]) / gap)), 1))
            return out

        both = [p for p in ("cpu", "gpu") if all((x.get("kind") or "cpu") in (p, "both") for x in tests)]    # under load in all of them
        keys = {"temp": ("c", "g"), "clk": ("clk", "gclk"), "pow": ("pow", "gpow"), "fan": ("cfan", "gfan")}
        charts = []

        def add(kind, part, key):
            lines_ = [even(i, key) for i in range(len(tests))]
            if any(lines_):
                charts.append({"kind": kind, "part": part, "lines": [x or [] for x in lines_], "none": next((i for i, x in enumerate(lines_) if not x), -1)})

        for i, part in ((0, "cpu"), (1, "gpu")):
            if part in both:
                for kind in ("temp", "clk", "pow"):
                    add(kind, part, keys[kind][i])
        by_name = all(any(v is not None for v in l.get(k) or []) for l in lines for k in keys["fan"])
        if both and by_name:
            for i, part in ((0, "cpu"), (1, "gpu")):
                if part in both:
                    add("fan", part, keys["fan"][i])
        elif both:
            add("fan", "any", "fan")                    # the fastest one: all an older test (or this PC) tells
        return {"spot": [even(i, "hot") or [] for i in range(len(tests))] if "gpu" in both else [], "secs": secs, "parts": both, "charts": charts} if charts else None

    def previous(self, result):
        """The saved test before `result` of the same kind (old results without a kind are processor
        tests), for "against your last test"; None if there is none."""
        if result.get("cond"):          # 1.41.1: only like with like (same parts, power, mode)
            same = [x for x in self.load_all() if (x.get("when") or 0) < (result.get("when") or 0) and x.get("score") is not None
                    and not x.get("reason") and CoolingSmart.similar(x, result)]
            return max(same, key=lambda x: x["when"]) if same else None
        kind = result.get("kind", "cpu")
        # (a test without a time limit only against another one: a longer load gets warmer)
        same = [x for x in self.load_all() if not x.get("reason") and x.get("kind", "cpu") == kind and bool(x.get("endless")) == bool(result.get("endless")) and CoolingSmart.same_load(x, result) and x.get("when") != result.get("when")
                and (x.get("when") or 0) < (result.get("when") or 0)]
        return same[-1] if same else None
